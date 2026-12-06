"""Encode chunk theo từng shard, lưu ra đĩa và chạy tiếp được khi bị ngắt.

Corpus gộp có khoảng 63.000 chunk; encode trên CPU mất nhiều giờ. Mỗi shard ghi một file
.npy sau khi xong, nên chạy lại lệnh sẽ bỏ qua shard đã có. Có thể dùng lại embedding của
một dense index cũ (cùng model, revision, tiền tố) cho các chunk trùng chunk_id; trước khi
dùng, một mẫu chunk được encode lại và so cosine để chắc text và model không đổi.

    python -m team1_data.retrieval dense-encode --chunks data/corpus/processed/chunks.jsonl.gz \
        --cache data/index/cache/<tên> --revision <hash> [--reuse data/index/dense/2026-12-04-01]
"""

from __future__ import annotations

import json
import time
from collections.abc import Callable, Mapping, Sequence
from pathlib import Path

import numpy as np

from .common import ids_hash, search_text
from .embedding import Embedder, l2_normalize

META = "cache_meta.json"
REUSE_SAMPLE = 32
REUSE_MIN_COSINE = 0.999  # bfloat16 so với float32: thấp nhất 0,99993 trên mẫu đo


def _meta(embedder: Embedder, chunk_ids: Sequence[str], shard_size: int) -> dict:
    return {
        "embedding_model": embedder.name,
        "embedding_revision": embedder.revision,
        "embedding_dim": embedder.dim,
        "query_prefix": getattr(embedder, "query_prefix", ""),
        "passage_prefix": getattr(embedder, "passage_prefix", ""),
        "passage_precision": getattr(embedder, "passage_precision", "float32"),
        "chunk_count": len(chunk_ids),
        "chunk_ids_sha256": ids_hash(chunk_ids),
        "shard_size": shard_size,
    }


def _load_reuse(reuse_dir: Path, embedder: Embedder) -> dict[str, np.ndarray]:
    manifest = json.loads((reuse_dir / "index_manifest.json").read_text(encoding="utf-8"))
    expected = (embedder.name, embedder.revision, embedder.dim,
                getattr(embedder, "query_prefix", ""), getattr(embedder, "passage_prefix", ""))
    found = (manifest["embedding_model"], manifest["embedding_revision"], manifest["embedding_dim"],
             manifest.get("query_prefix", ""), manifest.get("passage_prefix", ""))
    if expected != found:
        raise ValueError(f"reuse index {reuse_dir} uses {found}, expected {expected}")
    vectors = np.load(reuse_dir / "embeddings.npy")
    ids = json.loads((reuse_dir / "chunk_ids.json").read_text(encoding="utf-8"))
    if len(ids) != len(vectors):
        raise ValueError(f"reuse index {reuse_dir}: {len(ids)} chunk_id but {len(vectors)} vectors")
    return dict(zip(ids, vectors))


def encode_cached(
    chunks: Sequence[Mapping],
    embedder: Embedder,
    cache_dir: str | Path,
    *,
    shard_size: int = 512,
    reuse_dir: str | Path | None = None,
    deadline: float | None = None,
    log: Callable[[str], None] = print,
) -> np.ndarray | None:
    """Trả ma trận embedding (n, dim) theo đúng thứ tự chunks; None nếu hết `deadline` trước khi xong."""
    cache_dir = Path(cache_dir)
    cache_dir.mkdir(parents=True, exist_ok=True)
    ids = [c["chunk_id"] for c in chunks]
    meta = _meta(embedder, ids, shard_size)
    meta_path = cache_dir / META
    if meta_path.is_file():
        saved = json.loads(meta_path.read_text(encoding="utf-8"))
        if saved != meta:
            raise ValueError(f"cache {cache_dir} was built for other chunks/model: {saved}")
    else:
        meta_path.write_text(json.dumps(meta, ensure_ascii=False, indent=1), encoding="utf-8")

    reused: dict[str, np.ndarray] = {}
    if reuse_dir is not None:
        reused = _load_reuse(Path(reuse_dir), embedder)
        sample = [c for c in chunks if c["chunk_id"] in reused][:REUSE_SAMPLE]
        if sample:
            fresh = l2_normalize(embedder.embed_passages([search_text(c) for c in sample]))
            old = l2_normalize(np.stack([reused[c["chunk_id"]] for c in sample]))
            worst = float(np.min(np.sum(fresh * old, axis=1)))
            if worst < REUSE_MIN_COSINE:
                raise ValueError(f"reuse check failed: min cosine {worst:.6f} < {REUSE_MIN_COSINE}")
            log(f"reuse {reuse_dir}: {sum(i in reused for i in ids)} chunk, kiểm {len(sample)} mẫu, cosine thấp nhất {worst:.6f}")

    n_shards = (len(chunks) + shard_size - 1) // shard_size
    started = time.monotonic()
    done_now = 0
    for s in range(n_shards):
        path = cache_dir / f"shard_{s:05d}.npy"
        if path.is_file():
            continue
        if deadline is not None and time.monotonic() > deadline:
            log(f"dừng theo deadline; còn {sum(not (cache_dir / f'shard_{k:05d}.npy').is_file() for k in range(n_shards))} shard")
            return None
        part = chunks[s * shard_size:(s + 1) * shard_size]
        out = np.zeros((len(part), embedder.dim), dtype=np.float32)
        todo = [k for k, c in enumerate(part) if c["chunk_id"] not in reused]
        for k, c in enumerate(part):
            if c["chunk_id"] in reused:
                out[k] = reused[c["chunk_id"]]
        if todo:
            out[todo] = l2_normalize(embedder.embed_passages([search_text(part[k]) for k in todo]))
            done_now += len(todo)
        tmp = path.with_suffix(".tmp.npy")
        np.save(tmp, out)
        tmp.replace(path)
        elapsed = time.monotonic() - started
        rate = done_now / elapsed if elapsed > 0 and done_now else 0.0
        log(f"shard {s + 1}/{n_shards} xong ({done_now} chunk mới, {rate:.2f} chunk/s)")

    vectors = np.concatenate([np.load(cache_dir / f"shard_{s:05d}.npy") for s in range(n_shards)])
    if vectors.shape != (len(chunks), embedder.dim):
        raise ValueError(f"cache shape {vectors.shape}, expected ({len(chunks)}, {embedder.dim})")
    return l2_normalize(vectors)
