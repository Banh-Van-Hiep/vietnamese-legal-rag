"""VLRA-38: compose Team 1 retrieval and existing Team 2 modules.

No model or provider is loaded at import time. Dependencies are injected so
tests can exercise the complete flow without pretending to run real models.
"""
from __future__ import annotations

import logging
import re
from collections.abc import Mapping, Sequence
from concurrent.futures import ThreadPoolExecutor, TimeoutError as FutureTimeout
from typing import Callable, Protocol

from .answer import NO_CONTEXT_ANSWER, generate_answer_detailed
from .llm.service import LLMService
from .llm.errors import CitationInvalidError, LLMBadOutputError
from .llm.output_parser import parse_llm_output
from .reranker import PairScorer, RerankModelError, keep_retrieval_order, rerank_with_details
from .prompts.context import BuiltContext
from .verification import LLMOutputV2, VerificationResult

log = logging.getLogger(__name__)
_REFERENCE = re.compile(
    r"\b(vừa nêu|vừa nói|nói trên|trường hợp (đó|trên)|công ty (đó|này)|"
    r"doanh nghiệp (đó|này)|như vậy|làm vậy|việc đó|điều đó|nêu trên|như trên|ở trên|ban nãy|lúc nãy)\b", re.IGNORECASE,
)
_REFERENCE_ANSWER = ("Mình chưa rõ câu hỏi đang nhắc đến doanh nghiệp hay tình huống nào, vì hệ thống chỉ tra cứu theo "
                     "nội dung của câu hỏi hiện tại. Bạn vui lòng nêu lại đầy đủ tình huống (ví dụ loại hình doanh "
                     "nghiệp và việc cần làm) để mình tra cứu đúng quy định.")
# Câu chỉ có từ hỏi/từ đệm và tối đa vài chủ đề chung chung ("Thủ tục thế nào?", "Phạt bao nhiêu?"): chưa có đối
# tượng để tra cứu, nên hỏi lại trước retrieval thay vì để LLM đoán. So theo âm tiết; chỉ cần một âm tiết khác hai
# tập dưới (ví dụ "cổ tức", "điều lệ", "47") là câu hỏi đi tiếp như bình thường.
_FILLER = frozenset(
    "thế nào như ra sao bao nhiêu lâu là gì không chưa có được phải cần ai đâu khi thì và của cho để tôi mình em "
    "anh chị bị làm vậy mất những các ạ nhé ơi hỏi xin giúp gồm nộp đóng".split())
# "mở/thành lập công ty/doanh nghiệp" chưa đủ làm đối tượng khi đi cùng chủ đề chung ("Cần bao nhiêu vốn để mở công ty?").
_GENERIC_SUBJECT = frozenset("mở thành lập công ty doanh nghiệp".split())
_VAGUE_TOPICS = (  # (âm tiết chủ đề, điều cần bổ sung, ví dụ câu hỏi đầy đủ)
    (frozenset("thủ tục hồ sơ giấy tờ điều kiện".split()),
     "đó là thủ tục gì (ví dụ đăng ký thành lập, thay đổi người đại diện theo pháp luật, giải thể) và áp dụng cho "
     "loại hình doanh nghiệp nào (công ty TNHH, công ty cổ phần, doanh nghiệp tư nhân…)",
     "Hồ sơ đăng ký thành lập công ty cổ phần gồm những gì?"),
    (frozenset("phạt mức xử".split()),
     "hành vi vi phạm cụ thể mà bạn muốn biết mức xử phạt",
     "Không thông báo thay đổi nội dung đăng ký doanh nghiệp thì bị phạt bao nhiêu?"),
    (frozenset("vốn tiền phí lệ chi thời hạn gian".split()),
     "bạn đang hỏi về việc gì, cho loại hình doanh nghiệp nào và ngành nghề kinh doanh dự định (nếu có)",
     "Thành lập công ty cổ phần cần bao nhiêu vốn?"),
)


def clarification_for(question: str) -> str | None:
    """Lời hỏi lại lịch sự nếu câu hỏi chưa nêu đối tượng cụ thể; None nếu đủ để tra cứu."""
    content = set(re.findall(r"\w+", question.lower())) - _FILLER
    vague = frozenset().union(*(topic[0] for topic in _VAGUE_TOPICS))
    if content & _GENERIC_SUBJECT and content & vague:
        content -= _GENERIC_SUBJECT
    if not content <= vague:
        return None
    _, hint, example = next((t for t in _VAGUE_TOPICS if content & t[0]), _VAGUE_TOPICS[0])
    return (f"Câu hỏi của bạn còn khá chung nên mình chưa tra cứu chính xác được. Bạn vui lòng cho biết thêm {hint}. "
            f"Ví dụ: “{example}”")


def validate_generated_response(response, *, response_model=None):
    """Check the final boundary and optionally use Person 2's shared model.

    The legacy parser only recognizes positive markers, so explicitly reject
    malformed C-markers rather than overlooking [C0]/[C01] next to [C1].
    This guard supplements, and does not impersonate, the pending RAGResponse.
    """
    import json
    if response_model is not None:
        checked = response_model.model_validate(response)
        response = checked.model_dump(mode="json")
    if not isinstance(response, Mapping):
        raise LLMBadOutputError("RAG output must be an object")
    parsed = parse_llm_output(json.dumps(response, ensure_ascii=False))
    markers = re.findall(r"\[\s*[Cc][^\[\]\r\n]*\]", parsed.answer)
    if any(not re.fullmatch(r"\[C[1-9][0-9]*\]", marker) for marker in markers):
        raise LLMBadOutputError("Invalid citation marker")
    without_markers = re.sub(r"\[C[1-9][0-9]*\]", "", parsed.answer)
    if re.search(r"\[\s*[Cc](?:\d|\s|$)", without_markers):
        raise LLMBadOutputError("Unclosed citation marker")
    order = list(dict.fromkeys(re.findall(r"\[C([1-9][0-9]*)\]", parsed.answer)))
    expected = [str(i) for i in range(1, len(parsed.citations) + 1)]
    if order != expected or [c.citation_id for c in parsed.citations] != [f"C{i}" for i in expected]:
        raise LLMBadOutputError("Citation markers must be exact, consecutive and in appearance order")
    if len({c.chunk_id for c in parsed.citations}) != len(parsed.citations):
        raise LLMBadOutputError("Duplicate cited chunk")
    return dict(response)


class Retriever(Protocol):
    def retrieve(self, question: str, top_k: int = 20) -> dict: ...


def validate_input(question, history=None):
    if not isinstance(question, str) or not 1 <= len(question.strip()) <= 2000:
        raise ValueError("question must contain 1..2000 characters after trimming")
    history = [] if history is None else history
    if not isinstance(history, (list, tuple)) or len(history) > 10 or len(history) % 2:
        raise ValueError("history must contain at most five complete user/assistant pairs")
    turns = []
    for i, turn in enumerate(history):
        if not isinstance(turn, Mapping) or set(turn) != {"role", "content"}:
            raise ValueError("history items must contain exactly role and content")
        if turn["role"] != ("user" if i % 2 == 0 else "assistant"):
            raise ValueError("history must alternate user then assistant")
        if not isinstance(turn["content"], str) or not turn["content"].strip():
            raise ValueError("history content must be a nonempty string")
        turns.append(dict(turn))
    if sum(len(t["content"]) for t in turns) > 20000:
        raise ValueError("history content exceeds 20000 characters")
    return question.strip(), turns


class RAGPipeline:
    def __init__(self, retriever: Retriever, llm_service: LLMService, *,
                 scorer: PairScorer | None = None, top_k: int = 20,
                 settings=None, token_budget=None, response_model=None,
                 strict_rerank: bool = True, rerank_enabled: bool = True,
                 rerank_timeout: float | None = 4.0, pipeline_timeout: float = 45.0,
                 verifier: Callable[[LLMOutputV2, BuiltContext], VerificationResult] | None = None):
        if type(top_k) is not int or not 1 <= top_k <= 50:
            raise ValueError("top_k must be an integer from 1 to 50")
        if rerank_timeout is not None and (isinstance(rerank_timeout, bool) or not 0 < rerank_timeout <= 45):
            raise ValueError("rerank_timeout must be None or in (0, 45] seconds")
        self.retriever, self.llm_service = retriever, llm_service
        self.scorer, self.top_k = scorer, top_k
        self.settings, self.token_budget = settings, token_budget
        self.response_model = response_model
        self.strict_rerank = strict_rerank
        self.rerank_enabled, self.rerank_timeout, self.verifier = rerank_enabled, rerank_timeout, verifier
        # shortcut: chỉ kiểm tra giữa các bước (và sau khi xong), không ngắt được bước đang chạy; trần thật = timeout từng bước (retrieval 10s + rerank 4s + LLM 30s)
        self.pipeline_timeout = pipeline_timeout
        # Một worker: thread rerank không dừng cưỡng bức được, nên không để các lượt sau xếp hàng chồng lên nó.
        self._rerank_pool = ThreadPoolExecutor(max_workers=1, thread_name_prefix="rerank")
        self._rerank_job = None

    def _rerank(self, retrieved):
        """Rerank trong hạn `rerank_timeout`; quá hạn hoặc tắt thì lùi về thứ hạng Hybrid (trừ khi strict)."""
        if not self.rerank_enabled:
            return keep_retrieval_order(retrieved, "rerank_disabled")
        run = lambda: rerank_with_details(retrieved, scorer=self.scorer, strict=self.strict_rerank)
        if self.rerank_timeout is None:
            return run()
        if self._rerank_job is not None and not self._rerank_job.done():
            reason = "RerankBusy"  # lượt trước vẫn đang chiếm model
        else:
            self._rerank_job = self._rerank_pool.submit(run)
            try:
                return self._rerank_job.result(timeout=self.rerank_timeout)
            except FutureTimeout:
                reason = "RerankTimeout"
        if self.strict_rerank:
            raise RerankModelError(f"Reranking failed ({reason}).")
        return keep_retrieval_order(retrieved, reason)

    def _verify(self, generated, request_id):
        r = generated.response
        output = LLMOutputV2(status=r["status"], answer=r["answer"], citations=r["citations"],
                             claims=[c.to_dict() for c in generated.claims])
        result = self.verifier(output, generated.context)  # ví dụ verification.verify_response
        if not result.passed:
            # Chỉ log id, không log nội dung claim.
            failed = [c.claim_id for c in result.claim_results if not c.supported]
            failed += [c.citation_id for c in result.citation_results
                       if not (c.exists_in_context and c.chunk_id_valid and c.metadata_valid)]
            log.warning("verification_failed request_id=%s failed=%s", request_id, failed)
            raise CitationInvalidError("Verification không qua.")  # -> HTTP 502 UPSTREAM_INVALID_RESPONSE

    def query(self, question: str, history: Sequence[Mapping] | None = None, *, request_id=None, deadline=None):
        """`deadline` (time.monotonic) comes from the API when the request waited in line: the wait is
        already spent, so the pipeline must not grant itself a fresh `pipeline_timeout`."""
        import time
        start_time = time.monotonic()
        deadline = min(start_time + self.pipeline_timeout, deadline if deadline is not None else float("inf"))

        question, history = validate_input(question, history)
        # No query rewriter has been agreed yet. Ask instead of inventing a
        # referent or treating a previous assistant answer as legal evidence.
        if _REFERENCE.search(question):
            log.info("rag_refused request_id=%s reason=ambiguous_reference", request_id)
            return {"status": "insufficient_context", "citations": [], "answer": _REFERENCE_ANSWER}
        clarification = clarification_for(question)
        if clarification is not None:
            log.info("rag_refused request_id=%s reason=underspecified_question", request_id)
            return {"status": "insufficient_context", "citations": [], "answer": clarification}

        # 1. Retrieval
        retrieved = self.retriever.retrieve(question, top_k=self.top_k)
        if not isinstance(retrieved, Mapping) or retrieved.get("question") != question:
            raise ValueError("retrieval must echo the actual query")

        remaining = deadline - time.monotonic()
        if remaining <= 0:
            from .llm.errors import LLMTimeoutError
            raise LLMTimeoutError(f"Toàn pipeline vượt ngân sách thời gian {self.pipeline_timeout}s sau retrieval.")

        # 2. Rerank
        # Graceful degradation (VLRA-T2-16): falls back to retrieval order when strict_rerank=False
        details = self._rerank(retrieved)
        if details.fallback_reason:
            log.warning("reranker_degraded_fallback reason=%s request_id=%s degraded=true",
                        details.fallback_reason, request_id)
        if not details.output["results"]:
            log.info("rag_refused request_id=%s reason=no_candidates", request_id)
            return {"status": "insufficient_context", "answer": NO_CONTEXT_ANSWER, "citations": []}

        remaining = deadline - time.monotonic()
        if remaining <= 1.0:
            from .llm.errors import LLMTimeoutError
            raise LLMTimeoutError(f"Toàn pipeline không đủ thời gian còn lại ({remaining:.2f}s < 1s) trong ngân sách {self.pipeline_timeout}s.")

        # 3. Generation & Verification
        generated = generate_answer_detailed(details.output, history, llm_service=self.llm_service,
                                             settings=self.settings, token_budget=self.token_budget,
                                             request_id=request_id, llm_timeout_seconds=max(0.1, remaining - 0.5))
        response = validate_generated_response(generated.response, response_model=self.response_model)
        if response["status"] != "answered":
            log.info("rag_refused request_id=%s reason=%s", request_id,
                     "empty_context" if generated.context.is_empty else "llm_insufficient")
        elif self.verifier is not None:
            self._verify(generated, request_id)

        elapsed = time.monotonic() - start_time
        if time.monotonic() > deadline:
            from .llm.errors import LLMTimeoutError
            raise LLMTimeoutError(f"Toàn pipeline vượt trần thời gian {self.pipeline_timeout}s (thực tế {elapsed:.2f}s).")

        log.info("rag_completed request_id=%s candidates=%d citations=%d status=%s elapsed_s=%.2f",
                 request_id, len(details.output["results"]), len(response["citations"]), response["status"], elapsed)
        return response


class BM25SearchAdapter:
    """Normalize the current Team 1 BM25 _search envelope for Hybrid RRF.

    BM25._search currently returns {question, results}, while Hybrid expects
    a list. Keep this compatibility at the integration boundary, not in
    Team 1's ranking implementation. Accept a future corrected list as well.
    """
    def __init__(self, retriever):
        self.retriever = retriever

    def _search(self, question, limit=100):
        found = self.retriever._search(question, limit)
        if isinstance(found, Mapping):
            if found.get("question") != question:
                raise ValueError("BM25 returned a different query")
            found = found.get("results")
        if not isinstance(found, list):
            raise ValueError("BM25 search must return a candidate list or envelope")
        return found
