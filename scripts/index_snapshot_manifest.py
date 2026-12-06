"""Ghi manifest cho một index snapshot (BM25 + Dense + Qdrant local) để bàn giao và kiểm lại sau khi tải về.

    python scripts/index_snapshot_manifest.py write --version 2026-11-27-01 --out team1_data/retrieval/index_snapshots/2026-11-27-01.json
    python scripts/index_snapshot_manifest.py check team1_data/retrieval/index_snapshots/2026-11-27-01.json
"""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
# Corpus gộp (8 văn bản chính + 1.000 văn bản mở rộng); bản nén gzip tất định nên sha256 ổn định giữa các máy.
CHUNKS = "data/corpus/processed/chunks.jsonl.gz"


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for block in iter(lambda: fh.read(1 << 20), b""):
            h.update(block)
    return h.hexdigest()


def files_of(folder: Path) -> dict[str, dict]:
    return {p.relative_to(ROOT).as_posix(): {"bytes": p.stat().st_size, "sha256": sha256(p)}
            for p in sorted(folder.rglob("*")) if p.is_file() and not p.name.endswith(".lock")}


def write(version: str, out: Path) -> dict:
    bm25, dense, qdrant = (ROOT / "data/index/bm25" / version, ROOT / "data/index/dense" / version,
                           ROOT / "data/qdrant_storage" / version)
    bm, dn = (json.loads((d / "index_manifest.json").read_text(encoding="utf-8")) for d in (bm25, dense))
    if bm["index_version"] != dn["index_version"] or set(bm["chunk_ids"]) != set(dn["chunk_ids"]):
        raise ValueError("BM25 and Dense must use the same index version and chunk IDs")
    manifest = {
        "index_version": version,
        "corpus": {"path": CHUNKS, "sha256": sha256(ROOT / CHUNKS)},
        "chunk_count": bm["chunk_count"],
        "chunk_ids_sha256": bm["chunk_ids_sha256"],
        "embedding_model": dn["embedding_model"],
        "embedding_revision": dn["embedding_revision"],
        "collection": dn["collection"],
        "env": {"RAG_BM25_INDEX": f"data/index/bm25/{version}", "RAG_DENSE_INDEX": f"data/index/dense/{version}",
                "RAG_QDRANT_PATH": f"data/qdrant_storage/{version}", "RAG_CHUNKS": CHUNKS},
        "build": [
            f"python -m team1_data.retrieval build --chunks {CHUNKS} --out data/index/bm25/{version}",
            f"python -m team1_data.retrieval dense-encode --chunks {CHUNKS} --cache data/index/cache/{version} "
            f"--revision {dn['embedding_revision']} (chạy lại đến khi in [OK] cache complete)",
            f"python -m team1_data.retrieval dense-build --chunks {CHUNKS} --cache data/index/cache/{version} "
            f"--out data/index/dense/{version} --qdrant-path data/qdrant_storage/{version} --revision {dn['embedding_revision']}",
        ],
        "files": {**files_of(bm25), **files_of(dense), **files_of(qdrant)},
    }
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(manifest, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    return manifest


def check(path: Path) -> list[str]:
    manifest = json.loads(path.read_text(encoding="utf-8"))
    problems = []
    if sha256(ROOT / manifest["corpus"]["path"]) != manifest["corpus"]["sha256"]:
        problems.append(f"corpus changed: {manifest['corpus']['path']}")
    for rel, meta in manifest["files"].items():
        p = ROOT / rel
        if not p.is_file():
            problems.append(f"missing: {rel}")
        elif sha256(p) != meta["sha256"]:
            problems.append(f"sha256 mismatch: {rel}")
    return problems


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    sub = ap.add_subparsers(dest="cmd", required=True)
    w = sub.add_parser("write")
    w.add_argument("--version", required=True)
    w.add_argument("--out", type=Path, required=True)
    c = sub.add_parser("check")
    c.add_argument("manifest", type=Path)
    args = ap.parse_args(argv)
    if args.cmd == "write":
        m = write(args.version, args.out)
        print(f"[OK] {len(m['files'])} files, {sum(f['bytes'] for f in m['files'].values())} bytes -> {args.out}")
        return 0
    problems = check(args.manifest)
    for p in problems:
        print(p)
    print("[OK] snapshot matches manifest" if not problems else f"[FAIL] {len(problems)} problem(s)")
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
