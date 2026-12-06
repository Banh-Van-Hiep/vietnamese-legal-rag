"""Load existing indexes/models once; configuration is internal to Python.

LLM settings stay owned by config/settings.py (VLRA-46), generation and
provider errors by answer.py/llm (VLRA-39/47). No fake fallback is configured.
"""
from __future__ import annotations

import json
import logging
import os
from dataclasses import dataclass, field
from pathlib import Path

from .config.settings import ConfigError, load_settings, read_dotenv
from .llm.factory import create_llm_service
from .llm.tokens import token_budget_from_settings
from .pipeline import BM25SearchAdapter, RAGPipeline
from .reranker import BGEScorer

log = logging.getLogger(__name__)


def _flag(env, key, default):
    return env.get(key, default).strip().lower() in ("true", "1")


def _verifier(env, llm):
    """RAG_VERIFY_CLAIMS=true: LLM khai claims và pipeline chạy verify_response (benchmark).

    Mặc định tắt khi chạy online: claims cần thêm token output và thời gian sinh.
    """
    if not _flag(env, "RAG_VERIFY_CLAIMS", "false"):
        return None
    from .verification import verify_response
    llm.include_claims = True  # verifier không có claims thì không kiểm được nhận định nào
    return verify_response


@dataclass
class Runtime:
    pipeline: RAGPipeline
    client: object
    _closed: bool = field(default=False, init=False, repr=False, compare=False)

    def close(self):
        """Idempotent: the underlying client is closed at most once, however many callers close the runtime."""
        if self._closed:
            return
        self._closed = True
        self.client.close()


class _NoClient:
    def close(self):
        pass


def _priors(env, chunks):
    """Ưu tiên của Team 1 (retrieval_v2.json "priors"): corpus chính hơn mở rộng, văn bản/Điều được nêu trong câu hỏi.

    RAG_RETRIEVAL_PRIORS=false tắt để so sánh; mặc định theo cấu hình Team 1.
    """
    import json as _json
    from team1_data.retrieval.priors import CONFIG, RetrievalPriors
    default = "true" if _json.loads(CONFIG.read_text(encoding="utf-8")).get("priors", {}).get("enabled") else "false"
    if not _flag(env, "RAG_RETRIEVAL_PRIORS", default):
        return None
    return RetrievalPriors.from_chunks(chunks)


def _build_bm25_only(env) -> Runtime:
    """Bản nhẹ cho máy không có Qdrant/model BGE: BM25 + LLM thật, không rerank. Truy xuất kém Hybrid, chỉ để chạy thử."""
    from team1_data.retrieval import BM25Retriever
    settings = load_settings(env=env)
    llm = create_llm_service(settings)
    budget = token_budget_from_settings(settings) if settings.context_window_tokens else None
    bm25 = BM25Retriever.from_jsonl(env.get("RAG_CHUNKS", "data/corpus/processed/chunks.jsonl.gz"))
    bm25.priors = _priors(env, bm25.chunks)
    verifier = _verifier(env, llm)
    pipeline = RAGPipeline(bm25, llm, top_k=int(env.get("RAG_TOP_K", "10")), settings=settings, token_budget=budget,
                           strict_rerank=False, rerank_enabled=False, verifier=verifier)
    log.info("rag_config retriever=bm25_only rerank=False top_k=%d verify_claims=%s priors=%s", pipeline.top_k,
             verifier is not None, bm25.priors is not None)
    return Runtime(pipeline, _NoClient())


def build_runtime(env=None) -> Runtime:
    env = {**read_dotenv(".env"), **os.environ} if env is None else env
    if _flag(env, "RAG_BM25_ONLY", "false"):
        return _build_bm25_only(env)
    required = ("RAG_BM25_INDEX", "RAG_DENSE_INDEX")
    if any(not env.get(k, "").strip() for k in required):
        raise ConfigError("Set RAG_BM25_INDEX and RAG_DENSE_INDEX to existing Team 1 indexes")
    bm_dir, dense_dir = (Path(env[k]) for k in required)
    bm = json.loads((bm_dir / "index_manifest.json").read_text(encoding="utf-8"))
    dense = json.loads((dense_dir / "index_manifest.json").read_text(encoding="utf-8"))
    if (bm["index_version"] != dense["index_version"] or
            set(bm["chunk_ids"]) != set(dense["chunk_ids"])):
        raise ConfigError("BM25 and Dense must use the same index version and chunk IDs")
    # Validate LLM before expensive model downloads.
    settings = load_settings(env=env)
    llm = create_llm_service(settings)
    budget = token_budget_from_settings(settings) if settings.context_window_tokens else None
    from qdrant_client import QdrantClient
    from team1_data.retrieval import BM25Retriever, DenseRetriever, HybridRetriever, SentenceTransformerEmbedder
    try:
        from team1_data.retrieval.hybrid import DEFAULT_WEIGHTS
    except ImportError:
        DEFAULT_WEIGHTS = (0.5, 1.0)

    client = (QdrantClient(path=env["RAG_QDRANT_PATH"]) if env.get("RAG_QDRANT_PATH") else
              QdrantClient(url=env.get("RAG_QDRANT_URL", "http://localhost:6333"), timeout=30))
    try:
        embedder = SentenceTransformerEmbedder(
            name=dense["embedding_model"], revision=dense["embedding_revision"],
            query_prefix=dense.get("query_prefix", ""), passage_prefix=dense.get("passage_prefix", ""),
            device="cpu",
        )
        chunks = env.get("RAG_CHUNKS", "data/corpus/processed/chunks.jsonl.gz")
        sparse = BM25Retriever.load(bm_dir, chunks)
        vectors = DenseRetriever.connect(dense_dir, embedder, client=client)
        retrieval_timeout = float(env.get("RAG_RETRIEVAL_TIMEOUT", "10"))
        # Trọng số đặt tường minh (mặc định = retrieval_v2 của Team 1) để log và report ghi đúng giá trị đang chạy.
        weights = (float(env.get("RAG_BM25_WEIGHT", DEFAULT_WEIGHTS[0])), float(env.get("RAG_DENSE_WEIGHT", DEFAULT_WEIGHTS[1])))
        hybrid = HybridRetriever(BM25SearchAdapter(sparse), vectors, weights=weights, timeout=retrieval_timeout,
                                 priors=_priors(env, sparse.chunks))
        try:
            embedder.embed_query("Khởi động mô hình embedding")
        except Exception:
            pass
        truncate = _flag(env, "RAG_RERANK_TRUNCATE", "false")  # chưa đo lợi ích: mặc định giữ nguyên (xem optimal_rag_configuration.md)
        rerank_enabled = _flag(env, "RAG_RERANK", "false")
        scorer = None
        if rerank_enabled:  # rerank tắt thì không nạp BGE (~2 GB RAM, thêm thời gian khởi động)
            scorer = BGEScorer(truncate=truncate, device=env.get("RAG_RERANK_DEVICE", "cpu"))  # cuda trên Colab: CPU dễ vượt hạn 4 s
            scorer([("Khởi động mô hình", "Đây là nội dung khởi động mô hình.")])
        top_k = int(env.get("RAG_TOP_K", "10"))
        strict_rerank = _flag(env, "RAG_STRICT_RERANK", "false")
        rerank_timeout = float(env.get("RAG_RERANK_TIMEOUT_SECONDS", "4"))
        verifier = _verifier(env, llm)
        pipeline = RAGPipeline(hybrid, llm, scorer=scorer, top_k=top_k, settings=settings, token_budget=budget,
                               strict_rerank=strict_rerank, rerank_enabled=rerank_enabled, rerank_timeout=rerank_timeout,
                               verifier=verifier)
        log.info("rag_config bm25_dense_weights=%s:%s top_k=%d rerank=%s truncate=%s strict_rerank=%s rerank_timeout=%ss "
                 "verify_claims=%s", *weights, top_k, rerank_enabled, truncate, strict_rerank, rerank_timeout,
                 verifier is not None)
        return Runtime(pipeline, client)
    except BaseException:
        client.close()
        raise
