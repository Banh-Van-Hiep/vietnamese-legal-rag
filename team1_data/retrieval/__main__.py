"""CLI: build hoặc truy vấn index BM25 / Dense (python -m team1_data.retrieval)."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from .common import DEFAULT_CHUNKS, DEFAULT_QDRANT_URL


def _print(output: dict) -> None:
    for r in output["results"]:
        print(f'{r["rank"]:>2}  {r["score"]:6.3f}  {r["chunk_id"]}')


def _embedder(args):
    from .embedding import SentenceTransformerEmbedder

    return SentenceTransformerEmbedder(args.model, revision=args.revision, query_prefix=args.query_prefix,
                                       passage_prefix=args.passage_prefix,
                                       passage_precision=getattr(args, "passage_precision", "float32"),
                                       batch_size=getattr(args, "batch_size", 32))


def _main(argv: list[str] | None = None) -> None:
    sys.stdout.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description="Build or query the BM25 / dense index.")
    sub = parser.add_subparsers(dest="cmd", required=True)
    b = sub.add_parser("build", help="build the BM25 index from chunks.jsonl")
    b.add_argument("--chunks", type=Path, default=DEFAULT_CHUNKS)
    b.add_argument("--out", type=Path, required=True, help="e.g. data/index/bm25/2026-10-17-01")
    q = sub.add_parser("query", help="query a saved BM25 index")
    q.add_argument("question")
    q.add_argument("--index", type=Path, required=True)
    q.add_argument("--chunks", type=Path, default=DEFAULT_CHUNKS)
    q.add_argument("--top-k", type=int, default=5)

    from .embedding import DEFAULT_MODEL

    dense_args = argparse.ArgumentParser(add_help=False)
    dense_args.add_argument("--qdrant-url", default=DEFAULT_QDRANT_URL)
    dense_args.add_argument("--qdrant-path", type=Path, default=None,
                            help="local Qdrant storage folder (no server); same as RAG_QDRANT_PATH in team2_rag")
    dense_args.add_argument("--model", default=DEFAULT_MODEL)
    dense_args.add_argument("--revision", default=None, help="Hugging Face commit hash; pin it for a real index")
    dense_args.add_argument("--query-prefix", default="")
    dense_args.add_argument("--passage-prefix", default="")
    dense_args.add_argument("--passage-precision", choices=("float32", "bfloat16"), default="float32",
                            help="bfloat16 encodes chunks ~3.4x faster on CPUs with AMX/AVX512-BF16")
    db = sub.add_parser("dense-build", parents=[dense_args], help="embed chunks and upsert them into Qdrant")
    db.add_argument("--chunks", type=Path, default=DEFAULT_CHUNKS)
    db.add_argument("--out", type=Path, required=True, help="e.g. data/index/dense/2026-10-17-01")
    db.add_argument("--cache", type=Path, default=None, help="embedding cache from dense-encode (must be complete)")
    de = sub.add_parser("dense-encode", parents=[dense_args],
                        help="encode chunks into a resumable shard cache (no Qdrant)")
    de.add_argument("--chunks", type=Path, default=DEFAULT_CHUNKS)
    de.add_argument("--cache", type=Path, required=True, help="e.g. data/index/cache/2026-12-06-01")
    de.add_argument("--reuse", type=Path, default=None, help="dense index dir whose embeddings can be reused")
    de.add_argument("--shard-size", type=int, default=512)
    de.add_argument("--batch-size", type=int, default=32, help="lower it if RAM runs out on very long chunks")
    de.add_argument("--max-minutes", type=float, default=None, help="stop cleanly after this many minutes")
    dq = sub.add_parser("dense-query", parents=[dense_args], help="query a built dense index")
    dq.add_argument("question")
    dq.add_argument("--index", type=Path, required=True)
    dq.add_argument("--top-k", type=int, default=5)
    args = parser.parse_args(argv)

    if args.cmd in ("build", "query"):
        from .bm25 import BM25Retriever

        if args.cmd == "build":
            retriever = BM25Retriever.from_jsonl(args.chunks)
            retriever.save(args.out)
            print(f"[OK] {len(retriever.chunks)} chunks -> {args.out}")
        else:
            _print(BM25Retriever.load(args.index, args.chunks).retrieve(args.question, args.top_k))
        return

    if args.cmd == "dense-encode":
        import time

        from .common import DEFAULT_LEGAL_STATUS, filter_chunks, load_chunks
        from .embedding_cache import encode_cached

        chunks = filter_chunks(load_chunks(args.chunks), DEFAULT_LEGAL_STATUS)
        deadline = time.monotonic() + args.max_minutes * 60 if args.max_minutes else None
        vectors = encode_cached(chunks, _embedder(args), args.cache, shard_size=args.shard_size,
                                reuse_dir=args.reuse, deadline=deadline, log=lambda m: print(m, flush=True))
        print("[OK] cache complete" if vectors is not None else "[PARTIAL] run again to continue")
        sys.exit(0 if vectors is not None else 3)

    from qdrant_client import QdrantClient

    from .dense import DenseRetriever

    client = QdrantClient(path=str(args.qdrant_path)) if args.qdrant_path else QdrantClient(url=args.qdrant_url)
    if args.cmd == "dense-build":
        embeddings = None
        embedder = _embedder(args)
        if args.cache is not None:
            from .common import DEFAULT_LEGAL_STATUS, filter_chunks, load_chunks
            from .embedding_cache import encode_cached

            chunks = filter_chunks(load_chunks(args.chunks), DEFAULT_LEGAL_STATUS)
            embeddings = encode_cached(chunks, embedder, args.cache, deadline=0.0)
            if embeddings is None:
                raise SystemExit(f"cache {args.cache} is incomplete; finish dense-encode first")
        retriever = DenseRetriever.from_jsonl(args.chunks, embedder=embedder, client=client,
                                              index_version=args.out.name, embeddings=embeddings)
        retriever.save(args.out)
        print(f"[OK] {len(retriever.chunks)} chunks -> {retriever.collection} + {args.out}")
    else:
        retriever = DenseRetriever.connect(args.index, _embedder(args), client=client)
        _print(retriever.retrieve(args.question, args.top_k))


if __name__ == "__main__":
    _main()
