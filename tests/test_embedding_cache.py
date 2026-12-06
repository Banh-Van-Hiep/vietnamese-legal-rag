"""team1_data.retrieval.embedding_cache: encode theo shard, chạy tiếp được, dùng lại embedding cũ có kiểm."""

import json
import tempfile
import unittest
from pathlib import Path

import numpy as np

from team1_data.retrieval.embedding_cache import encode_cached


class FakeEmbedder:
    name, revision, dim = "fake", "r1", 4
    query_prefix = passage_prefix = ""
    passage_precision = "float32"

    def __init__(self):
        self.calls = 0

    def embed_passages(self, texts):
        self.calls += len(texts)
        return np.array([[len(t), t.count("a") + 1, 1.0, 2.0] for t in texts], dtype=np.float32)


def chunks(n):
    return [{"chunk_id": f"c{i}", "context_header": "h", "content": "a" * (i + 1)} for i in range(n)]


class EmbeddingCacheTest(unittest.TestCase):
    def test_resume_skips_finished_shards(self):
        with tempfile.TemporaryDirectory() as tmp:
            emb = FakeEmbedder()
            self.assertIsNone(encode_cached(chunks(10), emb, tmp, shard_size=4, deadline=-1, log=lambda m: None))
            first = encode_cached(chunks(10), emb, tmp, shard_size=4, log=lambda m: None)
            self.assertEqual(first.shape, (10, 4))
            calls = emb.calls
            again = encode_cached(chunks(10), emb, tmp, shard_size=4, log=lambda m: None)
            self.assertEqual(emb.calls, calls)  # không encode lại shard đã có
            np.testing.assert_allclose(first, again)

    def test_cache_for_other_chunks_is_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            encode_cached(chunks(3), FakeEmbedder(), tmp, shard_size=4, log=lambda m: None)
            with self.assertRaises(ValueError):
                encode_cached(chunks(4), FakeEmbedder(), tmp, shard_size=4, log=lambda m: None)

    def _reuse_dir(self, root, vectors):
        d = Path(root) / "old"
        d.mkdir()
        np.save(d / "embeddings.npy", vectors)
        (d / "chunk_ids.json").write_text(json.dumps([f"c{i}" for i in range(len(vectors))]), encoding="utf-8")
        (d / "index_manifest.json").write_text(json.dumps({
            "embedding_model": "fake", "embedding_revision": "r1", "embedding_dim": 4}), encoding="utf-8")
        return d

    def test_reuse_skips_known_chunks_after_check(self):
        with tempfile.TemporaryDirectory() as tmp:
            old = FakeEmbedder().embed_passages(["h\n" + c["content"] for c in chunks(3)])
            emb = FakeEmbedder()
            out = encode_cached(chunks(5), emb, Path(tmp) / "cache", shard_size=8,
                                reuse_dir=self._reuse_dir(tmp, old), log=lambda m: None)
            self.assertEqual(emb.calls, 3 + 2)  # 3 mẫu để kiểm + 2 chunk mới
            self.assertEqual(out.shape, (5, 4))

    def test_reuse_with_different_vectors_is_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            wrong = np.tile(np.array([[0, 0, 1.0, -5.0]], dtype=np.float32), (3, 1))
            with self.assertRaises(ValueError):
                encode_cached(chunks(3), FakeEmbedder(), Path(tmp) / "cache",
                              reuse_dir=self._reuse_dir(tmp, wrong), log=lambda m: None)


if __name__ == "__main__":
    unittest.main()
