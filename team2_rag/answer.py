"""Reranked candidates -> Context Builder -> Prompt -> LLMService -> verified RAGResponse.

Kết quả đúng contracts/v0.1/rag_response.schema.json (`status`, `answer`, `citations`), không thêm field.
`chunk_id` nguồn nằm trong từng citation; dùng `cited_chunk_ids()` để lấy danh sách.
"""
from __future__ import annotations

import logging
from dataclasses import dataclass, replace
from typing import Iterable, Mapping, Optional, Union

from team2_rag.config.settings import DEFAULT_MAX_CONTEXT_CHARS, DEFAULT_MAX_CONTEXT_CHUNKS, LLMSettings, load_settings
from team2_rag.llm.errors import CitationInvalidError, LLMError
from team2_rag.llm.factory import create_llm_service
from team2_rag.llm.output_parser import _MARKER_RE as _MARKER  # cùng regex marker với parser, không định nghĩa lại
from team2_rag.llm.service import LLMService
from team2_rag.llm.tokens import TokenBudget, token_budget_from_settings
from team2_rag.llm.types import STATUS_ANSWERED, STATUS_INSUFFICIENT, Claim, HistoryTurn
from team2_rag.prompts.builder import PromptBuilder
from team2_rag.prompts.context import BuiltContext, ContextBudgetError, ContextBuildError, build_context
from team2_rag.prompts.render import render_prompt
from team2_rag.types import RAGResponse

logger = logging.getLogger("team2_rag.answer")
logger.addHandler(logging.NullHandler())

NO_CONTEXT_ANSWER = ("Mình chưa tìm thấy quy định liên quan trong các văn bản đang có. Hãy cho mình biết thêm về "
                     "tình huống của bạn, ví dụ loại hình doanh nghiệp và việc định làm, để mình tra cứu lại nhé.")
MAX_QUESTION_CHARS = 4000  # câu hỏi gửi retrieval (docs/team1_data/retrieval-design.md)


@dataclass(frozen=True)
class GeneratedAnswer:
    """Kết quả sinh câu trả lời. `response` là đúng thứ gửi Team 3; `claims` chỉ dùng nội bộ, không ra API.

    Khi `answered`, `claims` và `context` dùng cùng nhãn C1..Cn với `response`, và `context.chunks` chỉ gồm các
    chunk được trích dẫn (`context.text` vẫn mang nhãn gốc của prompt, đừng dùng nó để tra nhãn). Khi từ chối,
    `claims` rỗng và `context` là context đã dựng. `claims` cũng rỗng nếu LLM không được yêu cầu khai claim.
    """
    response: RAGResponse
    claims: tuple[Claim, ...]
    context: BuiltContext
    model: str = ""


def cited_chunk_ids(response: Mapping) -> list[str]:
    """chunk_id của các nguồn được trích dẫn, theo thứ tự citation."""
    return [c["chunk_id"] for c in response.get("citations", [])]


def _insufficient(answer: str = NO_CONTEXT_ANSWER) -> RAGResponse:
    return {"status": STATUS_INSUFFICIENT, "answer": answer, "citations": []}


def answer_from_rerank_detailed(
    rerank_output: Mapping,
    llm_service: LLMService,
    history: Optional[Iterable[Union[HistoryTurn, Mapping]]] = None,
    *,
    max_chunks: int = DEFAULT_MAX_CONTEXT_CHUNKS,
    max_context_chars: Optional[int] = DEFAULT_MAX_CONTEXT_CHARS,
    token_budget: Optional[TokenBudget] = None,
    request_id: Optional[str] = None,
    llm_timeout_seconds: Optional[float] = None,
) -> GeneratedAnswer:
    """Sinh câu trả lời từ output của Reranker (candidate 12 trường của Team 1, đã xếp theo rerank).

    Lỗi: input sai contract -> ValueError/ContextBuildError; lỗi gọi LLM -> LLMError hiện có;
    JSON/form sai -> LLMBadOutputError (INVALID_LLM_OUTPUT); provenance sai -> CitationInvalidError
    (CITATION_INVALID). Không có chunk dùng được -> insufficient_context mà không gọi LLM.

    Budget: truyền `token_budget` để đếm bằng tokenizer của LLM (đúng spec context-builder.md). Không truyền thì
    dùng `max_context_chars` (xấp xỉ, KHÔNG đáp ứng spec token; chỉ dùng cho dev/test). Prompt cố định
    (system/question/history) chiếm hết budget -> ContextBudgetError, không gửi prompt vượt giới hạn.

    Trả `GeneratedAnswer`: `response` đúng contract Team 3, kèm `claims` và `context` cho Verification (cùng nhãn
    với `response`). `answer_from_rerank` chỉ trả `response`.
    """
    if not isinstance(rerank_output, Mapping):
        raise ValueError("rerank_output phải là object có question và results")
    question = rerank_output.get("question")
    if not isinstance(question, str) or not question.strip():
        raise ValueError("question must be a non-empty string")
    if len(question.strip()) > MAX_QUESTION_CHARS:
        raise ValueError(f"question must not exceed {MAX_QUESTION_CHARS} characters after trimming")
    if "results" not in rerank_output:
        raise ValueError("rerank_output thiếu results")

    if token_budget is None:
        logger.warning("answer_from_rerank chạy với budget ký tự xấp xỉ, chưa đáp ứng spec token (context-builder.md).")
        context = build_context(rerank_output["results"], max_chunks=max_chunks, max_chars=max_context_chars)
    else:
        # Token cố định = system + user (tag, history, question, output_instruction) với context giữ chỗ "-" (dư ≤ vài token).
        fixed = render_prompt(PromptBuilder(include_claims=llm_service.include_claims).build(question, "-", history))
        fixed_tokens = token_budget.counter.count(fixed.system) + token_budget.counter.count(fixed.user)
        available = token_budget.available_for_context(fixed_tokens)
        if available < 1:
            raise ContextBudgetError(
                f"Prompt cố định {fixed_tokens} token vượt giới hạn {token_budget.prompt_limit}; không còn chỗ cho nguồn.")
        context = build_context(rerank_output["results"], max_chunks=max_chunks,
                                token_counter=token_budget.counter, max_tokens=available)
        if not context.is_empty:  # chốt chặn: đếm lại toàn bộ prompt thật, vì token không cộng tính tuyệt đối
            full = render_prompt(PromptBuilder(include_claims=llm_service.include_claims).build(question, context.text, history))
            total = token_budget.counter.count(full.system) + token_budget.counter.count(full.user)
            if total > token_budget.prompt_limit:
                raise ContextBudgetError(f"Prompt {total} token vượt giới hạn {token_budget.prompt_limit}.")
    if context.is_empty:
        return GeneratedAnswer(_insufficient(), (), context, model=getattr(llm_service.provider, 'actual_model', llm_service.provider.model))

    timeout_override = None
    if llm_timeout_seconds is not None:
        default_timeout = getattr(llm_service.provider, "timeout_seconds", 30.0)
        timeout_override = min(default_timeout, llm_timeout_seconds) if llm_timeout_seconds > 0.5 else llm_timeout_seconds
    result = llm_service.ask(question, context.text, history, request_id=request_id, timeout_seconds=timeout_override)
    out = result.output
    if out.status != STATUS_ANSWERED:
        return GeneratedAnswer(_insufficient(out.answer), (), context, model=result.model)

    by_label = context.by_label()
    for cand in out.citations:
        src = by_label.get(cand.citation_id)
        got = cand.to_dict()
        got.pop("citation_id")
        if src is None or got != src.source_metadata():
            # Chỉ log nhãn và tên field lệch, không log nội dung: đủ để biết LLM sai ở đâu (VLRA-80).
            fields = [] if src is None else sorted(k for k, v in src.source_metadata().items() if got.get(k) != v)
            logger.warning("citation_invalid request_id=%s reason=%s label=%s fields=%s citations=%d context_chunks=%d",
                           request_id, "unknown_label" if src is None else "metadata_mismatch", cand.citation_id,
                           ",".join(fields), len(out.citations), len(by_label))
            raise CitationInvalidError(
                f"{cand.citation_id}: nhãn lạ hoặc metadata không khớp chunk đã gửi cho LLM.", provider=result.provider)

    # Mỗi citation phải có marker và ngược lại; đánh lại C1..Cn theo lần xuất hiện đầu tiên trong answer.
    order: list[str] = []
    for m in _MARKER.finditer(out.answer):
        label = f"C{m.group(1)}"
        if label not in order:
            order.append(label)
    if set(order) != {c.citation_id for c in out.citations}:
        cited = {c.citation_id for c in out.citations}
        logger.warning("citation_invalid request_id=%s reason=marker_mismatch citations_without_marker=%s "
                       "markers_without_citation=%s citations=%d markers=%d", request_id,
                       ",".join(sorted(cited - set(order))), ",".join(sorted(set(order) - cited)), len(cited), len(order))
        raise CitationInvalidError("citation thừa hoặc marker không có citation.", provider=result.provider)
    new_id = {old: f"C{i}" for i, old in enumerate(order, 1)}
    answer = _MARKER.sub(lambda m: f"[{new_id['C' + m.group(1)]}]", out.answer)  # một lượt, không va chạm nhãn
    citations = []
    for old in order:
        meta = by_label[old].source_metadata()
        citations.append({"citation_id": new_id[old], **meta})
    # Claim chỉ trỏ tới nhãn đã có trong citations (parser đã kiểm), nên mọi nhãn đều có trong new_id.
    claims = tuple(replace(c, citation_ids=tuple(new_id[i] for i in c.citation_ids)) for c in out.claims)
    cited = replace(context, chunks=tuple(replace(by_label[old], label=new_id[old]) for old in order))
    return GeneratedAnswer({"status": STATUS_ANSWERED, "answer": answer, "citations": citations}, claims, cited)


def answer_from_rerank(*args, **kwargs) -> RAGResponse:
    """Như `answer_from_rerank_detailed` nhưng chỉ trả RAGResponse (hành vi cũ của VLRA-29)."""
    return answer_from_rerank_detailed(*args, **kwargs).response


def generate_answer_detailed(
    rerank_output: Mapping,
    history: Optional[Iterable[Union[HistoryTurn, Mapping]]] = None,
    *,
    llm_service: Optional[LLMService] = None,
    settings: Optional[LLMSettings] = None,
    token_budget: Optional[TokenBudget] = None,
    request_id: Optional[str] = None,
    llm_timeout_seconds: Optional[float] = None,
) -> GeneratedAnswer:
    """Luồng thật của VLRA-29: output Reranker -> context -> LLM -> RAGResponse đã kiểm tra citation.

    Không truyền `llm_service` thì gọi LLM thật theo cấu hình (LLM_PROVIDER/LLM_MODEL/*_API_KEY); test truyền
    FakeLLMProvider. Có LLM_CONTEXT_WINDOW_TOKENS trong cấu hình thì dùng token budget, ngược lại dùng budget ký tự
    xấp xỉ. Giới hạn chunk/ký tự lấy từ cấu hình. Lỗi được raise nguyên dạng (xem `to_error_response`).
    `team2_rag.service.query()` vẫn là mock của Team 3 và không bị file này thay đổi.
    """
    if llm_service is None:
        settings = settings or load_settings()
        llm_service = create_llm_service(settings)
        if token_budget is None and settings.context_window_tokens is not None:
            token_budget = token_budget_from_settings(settings)
    limits = {} if settings is None else {"max_chunks": settings.max_context_chunks, "max_context_chars": settings.max_context_chars}
    return answer_from_rerank_detailed(rerank_output, llm_service, history, token_budget=token_budget, request_id=request_id, llm_timeout_seconds=llm_timeout_seconds, **limits)


def generate_answer(*args, **kwargs) -> RAGResponse:
    """Như `generate_answer_detailed` nhưng chỉ trả RAGResponse."""
    return generate_answer_detailed(*args, **kwargs).response


_ERROR_MESSAGES = {
    "LLM_TIMEOUT": ("Dịch vụ tạm thời không phản hồi.", True),
    "LLM_UNAVAILABLE": ("Dịch vụ xử lý tạm thời không khả dụng.", True),
    "INVALID_LLM_OUTPUT": ("Phản hồi từ dịch vụ xử lý không hợp lệ.", False),
    "CITATION_INVALID": ("Phản hồi từ dịch vụ xử lý không hợp lệ.", False),
}


def to_error_response(exc: BaseException) -> Optional[dict]:
    """ErrorResponse NỘI BỘ {"error": {code, message, retryable}} cho lỗi LLM; None nếu không phải LLMError.

    Dùng mã VLRA-29 cũ (LLM_TIMEOUT, ...) cho log/CLI. KHÔNG dùng cho HTTP: mã công khai của API nằm ở
    `team2_rag.errors` (`classify` + `build_error_response`).

    `retryable` theo bảng lỗi trong docs/team2_rag/rag-io-specification.md. Message an toàn: không chứa lỗi thô của
    provider, prompt hay API key. ValueError/ContextBuildError/ContextBudgetError (input nội bộ sai) trả None:
    tầng API quyết định HTTP 400/500.
    """
    if not isinstance(exc, LLMError):
        return None
    message, retryable = _ERROR_MESSAGES.get(exc.error_code, _ERROR_MESSAGES["LLM_UNAVAILABLE"])
    return {"error": {"code": exc.error_code, "message": message, "retryable": retryable}}


__all__ = ["ContextBudgetError", "ContextBuildError", "NO_CONTEXT_ANSWER", "answer_from_rerank",
           "answer_from_rerank_detailed", "cited_chunk_ids", "generate_answer", "generate_answer_detailed",
           "to_error_response"]
