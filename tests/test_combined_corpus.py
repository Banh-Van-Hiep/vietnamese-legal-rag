"""Corpus chạy thật = 8 văn bản chính + 1.000 văn bản mở rộng (scripts/build_combined_corpus.py)."""

import gzip
import importlib.util
import json
import re
import unittest
from pathlib import Path

from team1_data.retrieval.common import DEFAULT_CHUNKS, load_chunks
from team2_rag.articles import ARTICLES_PATH, _load_article_cache

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("build_combined_corpus", ROOT / "scripts/build_combined_corpus.py")
build = importlib.util.module_from_spec(spec)
spec.loader.exec_module(build)
MARK = re.compile(r"\s*\[(\d{1,2})\]")


class CombinedCorpusTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.manifest = json.loads(build.MANIFEST.read_text(encoding="utf-8"))
        cls.chunks = load_chunks(ROOT / DEFAULT_CHUNKS)

    def test_runtime_defaults_use_combined_corpus(self):
        self.assertEqual((ROOT / DEFAULT_CHUNKS).resolve(), build.CHUNKS_OUT.resolve())
        self.assertEqual(ARTICLES_PATH.resolve(), build.ARTICLES_OUT.resolve())
        for rel in ("team2_rag/runtime.py", "configs/team2-api.env.example", "scripts/index_snapshot_manifest.py",
                    "team2_rag/Dockerfile"):
            self.assertIn("data/corpus/processed", (ROOT / rel).read_text(encoding="utf-8"), rel)

    def test_contains_main_and_expanded_corpus(self):
        main = load_chunks(build.MAIN / "processed/chunks.jsonl")
        expanded = load_chunks(build.EXPANDED_CHUNKS)
        self.assertEqual(self.chunks, main + expanded)
        self.assertEqual(len({c["document_id"] for c in expanded}), 1000)
        self.assertEqual(self.manifest["chunk_count"], len(self.chunks))
        self.assertEqual(self.manifest["document_count"], len({c["document_id"] for c in self.chunks}))

    def test_outputs_match_manifest(self):
        for key, path in (("chunks", build.CHUNKS_OUT), ("articles", build.ARTICLES_OUT)):
            self.assertEqual(build.sha256_text(gzip.decompress(path.read_bytes())),
                             self.manifest[key]["sha256_uncompressed"], key)

    def test_every_chunk_opens_its_article(self):
        cache = _load_article_cache()
        self.assertEqual(sum(len(v) for v in cache.values()), self.manifest["article_count"])
        missing, not_inside = [], []
        for c in self.chunks:
            art = cache.get(c["document_id"], {}).get(c["article_id"])
            if art is None:
                missing.append(c["chunk_id"])
                continue
            plain = MARK.sub("", art["content"])
            if any(line.strip() not in plain for line in c["content"].split("\n") if line.strip()):
                not_inside.append(c["chunk_id"])
        self.assertEqual(missing, [])
        self.assertEqual(not_inside, [])

    def test_expanded_chunks_follow_registry(self):
        registry = {m["document_id"]: m for m in json.loads(
            (build.EXPANDED / "registry/documents.json").read_text(encoding="utf-8"))}
        for c in self.chunks[self.manifest["chunk_count_main"]:]:
            meta = registry[c["document_id"]]
            self.assertEqual((c["effective_date"], c["legal_status"], c["expiry_date"], c["source_url"]),
                             (meta["effective_date"], meta["legal_status"], meta.get("expiry_date"), meta["source_url"]),
                             c["chunk_id"])


if __name__ == "__main__":
    unittest.main()
