"""team1_data.retrieval.priors: ưu tiên corpus chính và văn bản/Điều/Khoản được nêu trong câu hỏi."""

import json
import unittest
from pathlib import Path

from team1_data.retrieval.hybrid import HybridRetriever
from team1_data.retrieval.priors import CONFIG, RetrievalPriors, number_key

ROOT = Path(__file__).resolve().parents[1]
NUMBERS = {"luat-59": "59/2020/QH14", "vbhn-67": "67/VBHN-VPQH", "nd-64": "64/2026/NĐ-CP",
           "tt-152": "152/2025/TT-BTС"}  # chữ С cuối là Kirin, như trong nguồn crawl


def row(chunk_id, score):
    doc, article = chunk_id.split("__")[:2]
    return {"chunk_id": chunk_id, "document_id": doc, "article_id": article, "score": score, "rank": 0}


def priors(**kw):
    return RetrievalPriors(NUMBERS, ["nd-64", "tt-152"], **kw)


class PriorsTest(unittest.TestCase):
    def test_number_key_normalizes_spaces_case_and_cyrillic(self):
        self.assertEqual(number_key(" 158/2013/ tt-BTC."), "158/2013/TT-BTC")
        self.assertEqual(number_key("152/2025/TT-BTС"), "152/2025/TT-BTC")

    def test_references_pair_articles_with_mentioned_documents(self):
        docs, refs = priors().references("So sánh khoản 1 Điều 217 Luật 59/2020/QH14 với 67/VBHN-VPQH")
        self.assertEqual(docs, {"luat-59", "vbhn-67"})
        self.assertIn(("luat-59", "dieu-217", "1"), refs)
        self.assertEqual(priors().references("Thông tư 152/2025/TT-BTC quy định gì?")[0], {"tt-152"})
        self.assertEqual(priors().references("Điều 5 quy định gì?"), (set(), []))

    def test_expanded_documents_are_down_weighted(self):
        out = priors().rescore("Doanh nghiệp phải làm gì?", [row("nd-64__dieu-1__k0__0", 1.0),
                                                              row("luat-59__dieu-2__k1__0", 0.9)])
        self.assertEqual([r["chunk_id"] for r in out], ["luat-59__dieu-2__k1__0", "nd-64__dieu-1__k0__0"])
        self.assertEqual([r["rank"] for r in out], [1, 2])
        self.assertAlmostEqual(out[1]["score"], 0.8)

    def test_named_document_article_and_clause_move_up(self):
        rows = [row("luat-59__dieu-217__k2__0", 0.5), row("luat-59__dieu-5__k1__0", 0.9),
                row("luat-59__dieu-217__k1__0", 0.3)]
        out = priors().rescore("khoản 1 Điều 217 Luật 59/2020/QH14 quy định gì?", rows)
        self.assertEqual(out[0]["chunk_id"], "luat-59__dieu-217__k1__0")  # 0,3 × 2 × 2 × 2 = 2,4 > 0,5 × 2 × 2 = 2,0 > 0,9 × 2

    def test_invalid_weight_is_rejected(self):
        with self.assertRaises(ValueError):
            priors(expanded_weight=0)

    def test_hybrid_applies_priors_before_cutting_top_k(self):
        class Branch:
            def __init__(self, ids):
                self.ids = ids

            def _search(self, question, limit):
                return [dict(row(c, 1.0), rank=i + 1) for i, c in enumerate(self.ids)]

        ids = [f"nd-64__dieu-{i}__k0__0" for i in range(2, 7)] + ["luat-59__dieu-9__k1__0"]
        h = HybridRetriever(Branch(ids), Branch(ids), priors=priors())
        top = h.retrieve("Câu hỏi chung về doanh nghiệp", top_k=1)["results"]
        self.assertEqual(top[0]["chunk_id"], "luat-59__dieu-9__k1__0")
        self.assertEqual(top[0]["retrieval_method"], "hybrid_rrf")

    def test_config_points_to_expanded_registry(self):
        cfg = json.loads(CONFIG.read_text(encoding="utf-8"))["priors"]
        self.assertTrue(cfg["enabled"])
        registry = json.loads((ROOT / cfg["expanded_registry"]).read_text(encoding="utf-8"))
        self.assertEqual(len(registry), 1000)


if __name__ == "__main__":
    unittest.main()
