"""source_url của corpus chính phải trỏ đúng trang văn bản, không dùng link kiểu cũ của vbpl.vn.

vbpl.vn đã đổi cấu trúc link: kiểu cũ `/<site>/Pages/vbpq-toanvan.aspx?ItemID=N` nay mở ra trang chủ,
kiểu mới là `/van-ban/chi-tiet/<slug>--N`.
"""

import json
import unittest
from pathlib import Path
from urllib.parse import urlsplit

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data" / "doanh-nghiep"


def _jsonl(path: Path) -> list[dict]:
    with path.open(encoding="utf-8") as fh:
        return [json.loads(line) for line in fh if line.strip()]


class SourceUrlTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.registry = json.loads((DATA / "registry" / "documents.json").read_text(encoding="utf-8"))
        cls.urls = {d["document_id"]: d["source_url"] for d in cls.registry}

    def test_registry_has_no_legacy_vbpl_links(self) -> None:
        for doc_id, url in self.urls.items():
            parts = urlsplit(url)
            self.assertEqual(parts.scheme, "https", doc_id)
            if parts.hostname == "vbpl.vn":
                self.assertNotIn("vbpq-toanvan.aspx", parts.path.lower(), doc_id)
                self.assertTrue(parts.path.startswith("/van-ban/chi-tiet/"), f"{doc_id}: {url}")

    def test_processed_files_follow_registry(self) -> None:
        for name in ("chunks.jsonl", "articles.jsonl"):
            for row in _jsonl(DATA / "processed" / name):
                self.assertEqual(row["source_url"], self.urls[row["document_id"]], f"{name}: {row['document_id']}")


if __name__ == "__main__":
    unittest.main()
