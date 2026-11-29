"""scripts/index_snapshot_manifest.py: ghi manifest snapshot rồi phát hiện file thiếu hoặc bị đổi."""

import importlib.util
import json
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("index_snapshot_manifest", ROOT / "scripts/index_snapshot_manifest.py")
snap = importlib.util.module_from_spec(spec)
spec.loader.exec_module(snap)


def index_manifest(version, ids):
    return {"index_version": version, "chunk_count": len(ids), "chunk_ids": ids, "chunk_ids_sha256": "x",
            "embedding_model": "m", "embedding_revision": "r", "collection": f"legal_chunks_{version}"}


class SnapshotManifestTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        self.old_root, snap.ROOT = snap.ROOT, self.root
        (self.root / "data/doanh-nghiep/processed").mkdir(parents=True)
        (self.root / snap.CHUNKS).write_text('{"chunk_id": "a"}\n', encoding="utf-8")
        for kind in ("bm25", "dense"):
            d = self.root / "data/index" / kind / "v1"
            d.mkdir(parents=True)
            (d / "index_manifest.json").write_text(json.dumps(index_manifest("v1", ["a"])), encoding="utf-8")
        q = self.root / "data/qdrant_storage/v1"
        q.mkdir(parents=True)
        (q / "storage.sqlite").write_bytes(b"vectors")
        (q / ".lock").write_text("tmp", encoding="utf-8")

    def tearDown(self):
        snap.ROOT = self.old_root
        self.tmp.cleanup()

    def test_write_then_check_passes_and_skips_lock_files(self):
        out = self.root / "snapshot.json"
        manifest = snap.write("v1", out)
        self.assertEqual(manifest["env"]["RAG_QDRANT_PATH"], "data/qdrant_storage/v1")
        self.assertNotIn("data/qdrant_storage/v1/.lock", manifest["files"])
        self.assertEqual(snap.check(out), [])

    def test_check_reports_changed_and_missing_files(self):
        out = self.root / "snapshot.json"
        snap.write("v1", out)
        (self.root / "data/qdrant_storage/v1/storage.sqlite").write_bytes(b"changed")
        (self.root / "data/index/bm25/v1/index_manifest.json").unlink()
        problems = snap.check(out)
        self.assertIn("sha256 mismatch: data/qdrant_storage/v1/storage.sqlite", problems)
        self.assertIn("missing: data/index/bm25/v1/index_manifest.json", problems)

    def test_write_rejects_mismatched_versions(self):
        d = self.root / "data/index/dense/v1/index_manifest.json"
        d.write_text(json.dumps(index_manifest("v2", ["a"])), encoding="utf-8")
        with self.assertRaises(ValueError):
            snap.write("v1", self.root / "snapshot.json")


if __name__ == "__main__":
    unittest.main()
