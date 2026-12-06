"""Gộp corpus chính (8 văn bản) và corpus mở rộng (1.000 văn bản) thành corpus chạy thật.

Đầu vào:
  data/doanh-nghiep/processed/chunks.jsonl, articles.jsonl        (corpus chính)
  data/doanh-nghiep-mo-rong/processed/chunks.jsonl.gz             (corpus mở rộng)
  data/doanh-nghiep-mo-rong/interim/*.txt + registry/documents.json (để dựng Article Store mở rộng)
Đầu ra (data/corpus/processed/):
  chunks.jsonl.gz    corpus chính trước, mở rộng sau; đây là RAG_CHUNKS mặc định
  articles.jsonl.gz  Article Store cho Viewer, gồm Điều của cả 1.008 văn bản
  corpus.manifest.json  sha256 của nguồn và đầu ra, số văn bản/chunk/Điều

Article Store mở rộng được dựng lại từ interim bằng đúng Parser của chunk_documents.py
(giống preprocess_legal_data.run). Registry là nguồn chuẩn: nếu chunks.jsonl.gz mở rộng đã commit
lệch registry (vd effective_date sửa sau), --write ghi lại file đó và --check báo lỗi.

    python scripts/build_combined_corpus.py --write
    python scripts/build_combined_corpus.py --check
"""

from __future__ import annotations

import argparse
import gzip
import hashlib
import io
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import preprocess_legal_data as preprocess  # noqa: E402

MAIN = ROOT / "data" / "doanh-nghiep"
EXPANDED = ROOT / "data" / "doanh-nghiep-mo-rong"
OUT = ROOT / "data" / "corpus" / "processed"
CHUNKS_OUT = OUT / "chunks.jsonl.gz"
ARTICLES_OUT = OUT / "articles.jsonl.gz"
MANIFEST = OUT / "corpus.manifest.json"
EXPANDED_CHUNKS = EXPANDED / "processed" / "chunks.jsonl.gz"


def sha256_text(data: bytes) -> str:
    return hashlib.sha256(data.replace(b"\r\n", b"\n")).hexdigest()


def read_jsonl(path: Path) -> list[dict]:
    opener = gzip.open if path.suffix == ".gz" else open
    with opener(path, "rt", encoding="utf-8") as fh:
        return [json.loads(line) for line in fh if line.strip()]


def raw_bytes(path: Path) -> bytes:
    return gzip.decompress(path.read_bytes()) if path.suffix == ".gz" else path.read_bytes()


def expanded_articles() -> tuple[list[dict], list[dict]]:
    """Dựng lại chunk + Điều của corpus mở rộng từ interim, theo preprocess_legal_data.run."""
    chunks, articles = [], []
    for meta in preprocess.load_registry(EXPANDED):
        text = (EXPANDED / "interim" / f"{meta['document_id']}.txt").read_text(encoding="utf-8")
        cleaned = preprocess.clean_text(text)
        lines = [preprocess.chunk_documents.repair_split_words(line.strip()) for line in cleaned.splitlines()]
        parser = preprocess.chunk_documents.Parser(meta, preprocess.chunk_documents.read_footnotes(cleaned))
        for line in lines:
            parser.feed(line)
        parser.flush_article()
        chunks.extend(parser.chunks)
        articles.extend(merge_duplicate_articles(parser.articles))
    return chunks, articles


DUPLICATE_SEPARATOR = "\n\n— Nội dung cùng số Điều trong phần ban hành kèm theo (phụ lục, mẫu) —\n\n"


def merge_duplicate_articles(articles: list[dict]) -> list[dict]:
    """Một số văn bản có phụ lục/mẫu đánh số Điều lại từ đầu (4 trường hợp ở corpus mở rộng).

    Chunk của phần đó vẫn mang article_id trùng, nên Viewer cần thấy cả hai phần: giữ Điều
    đầu tiên và nối phần trùng số phía sau, có dòng phân cách nói rõ nguồn gốc.
    """
    merged: dict[str, dict] = {}
    for art in articles:
        if art["article_id"] in merged:
            merged[art["article_id"]]["content"] += DUPLICATE_SEPARATOR + art["content"]
        else:
            merged[art["article_id"]] = dict(art)
    return list(merged.values())


def gz_jsonl(rows: list[dict]) -> bytes:
    """gzip tất định (mtime=0) để sha256 của file nén ổn định giữa các máy."""
    raw = "".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rows).encode("utf-8")
    buf = io.BytesIO()
    with gzip.GzipFile(fileobj=buf, mode="wb", compresslevel=9, mtime=0) as fh:
        fh.write(raw)
    return buf.getvalue()


def build() -> tuple[bytes, bytes, dict]:
    main_chunks = read_jsonl(MAIN / "processed" / "chunks.jsonl")
    main_articles = read_jsonl(MAIN / "processed" / "articles.jsonl")
    committed = read_jsonl(EXPANDED_CHUNKS)
    exp_chunks, exp_articles = expanded_articles()
    if [c["chunk_id"] for c in exp_chunks] != [c["chunk_id"] for c in committed]:
        raise SystemExit("chunk_id dựng lại từ interim khác chunks.jsonl.gz đã commit; kiểm build_from_hf/preprocess")
    stale = sum(a != b for a, b in zip(exp_chunks, committed))

    chunks = main_chunks + exp_chunks
    articles = main_articles + exp_articles
    ids = [c["chunk_id"] for c in chunks]
    if len(ids) != len(set(ids)):
        raise SystemExit("chunk_id trùng giữa corpus chính và corpus mở rộng")
    pairs = [(a["document_id"], a["article_id"]) for a in articles]
    if len(pairs) != len(set(pairs)):
        raise SystemExit("(document_id, article_id) trùng trong Article Store gộp")
    chunk_pairs = {(c["document_id"], c["article_id"]) for c in chunks}
    missing = chunk_pairs - set(pairs)
    if missing:
        raise SystemExit(f"{len(missing)} cặp (document_id, article_id) của chunk không có trong Article Store")

    chunks_gz, articles_gz, expanded_gz = gz_jsonl(chunks), gz_jsonl(articles), gz_jsonl(exp_chunks)
    manifest = {
        "description": "Corpus chạy thật: corpus chính + corpus mở rộng (scripts/build_combined_corpus.py)",
        "sources": {
            "data/doanh-nghiep/processed/chunks.jsonl": sha256_text(raw_bytes(MAIN / "processed" / "chunks.jsonl")),
            "data/doanh-nghiep/processed/articles.jsonl": sha256_text(raw_bytes(MAIN / "processed" / "articles.jsonl")),
            "data/doanh-nghiep-mo-rong/processed/chunks.jsonl.gz": sha256_text(gzip.decompress(expanded_gz)),
            "data/doanh-nghiep-mo-rong/registry/documents.json": sha256_text(raw_bytes(EXPANDED / "registry" / "documents.json")),
        },
        "document_count": len({c["document_id"] for c in chunks}),
        "document_count_main": len({c["document_id"] for c in main_chunks}),
        "document_count_expanded": len({c["document_id"] for c in exp_chunks}),
        "chunk_count": len(chunks),
        "chunk_count_main": len(main_chunks),
        "chunk_count_expanded": len(exp_chunks),
        "article_count": len(articles),
        "article_count_main": len(main_articles),
        "article_count_expanded": len(exp_articles),
        "chunks": {"file": "chunks.jsonl.gz", "sha256_uncompressed": sha256_text(gzip.decompress(chunks_gz))},
        "articles": {"file": "articles.jsonl.gz", "sha256_uncompressed": sha256_text(gzip.decompress(articles_gz))},
    }
    return chunks_gz, articles_gz, expanded_gz, stale, manifest


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    g = ap.add_mutually_exclusive_group(required=True)
    g.add_argument("--write", action="store_true")
    g.add_argument("--check", action="store_true")
    args = ap.parse_args()
    chunks_gz, articles_gz, expanded_gz, stale, manifest = build()
    if args.write:
        if stale:
            # registry là nguồn chuẩn: chunk mở rộng đã commit mà lệch registry thì ghi lại.
            EXPANDED_CHUNKS.write_bytes(expanded_gz)
            print(f"[FIX] {stale} chunk mở rộng lệch registry -> ghi lại {EXPANDED_CHUNKS.relative_to(ROOT)}")
        OUT.mkdir(parents=True, exist_ok=True)
        CHUNKS_OUT.write_bytes(chunks_gz)
        ARTICLES_OUT.write_bytes(articles_gz)
        MANIFEST.write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8", newline="\n")
        print(f"[OK] {manifest['document_count']} văn bản, {manifest['chunk_count']} chunk, "
              f"{manifest['article_count']} Điều -> {OUT.relative_to(ROOT)}")
        return
    saved = json.loads(MANIFEST.read_text(encoding="utf-8"))
    actual_chunks = sha256_text(gzip.decompress(CHUNKS_OUT.read_bytes()))
    actual_articles = sha256_text(gzip.decompress(ARTICLES_OUT.read_bytes()))
    problems = []
    if stale:
        problems.append(f"{stale} chunk trong chunks.jsonl.gz mở rộng lệch registry/interim")
    if saved != manifest:
        problems.append("manifest khác kết quả dựng lại từ nguồn (nguồn đã đổi? chạy --write)")
    if actual_chunks != manifest["chunks"]["sha256_uncompressed"]:
        problems.append("chunks.jsonl.gz khác kết quả dựng lại")
    if actual_articles != manifest["articles"]["sha256_uncompressed"]:
        problems.append("articles.jsonl.gz khác kết quả dựng lại")
    if problems:
        print("[FAIL] " + "; ".join(problems))
        sys.exit(1)
    print(f"[OK] corpus gộp khớp nguồn: {manifest['chunk_count']} chunk, {manifest['article_count']} Điều")


if __name__ == "__main__":
    main()
