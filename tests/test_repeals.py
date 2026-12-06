"""Văn bản bị một văn bản khác trong corpus bãi bỏ toàn bộ phải mang legal_status het_hieu_luc."""

import json
import unittest
from datetime import date
from pathlib import Path

from team1_data.repeals import find_full_repeals
from team1_data.retrieval.common import DEFAULT_CHUNKS, DEFAULT_LEGAL_STATUS, filter_chunks, load_chunks

ROOT = Path(__file__).resolve().parents[1]
REGISTRIES = ("data/doanh-nghiep/registry/documents.json", "data/doanh-nghiep-mo-rong/registry/documents.json")


def chunk(document_id, number, issued, content, article="dieu-9", clause=2, effective=None):
    return {"document_id": document_id, "document_number": number, "issued_date": issued,
            "effective_date": effective or issued, "article_id": article,
            "chunk_id": f"{document_id}__{article}__k{clause}__0", "content": content}


OLD = chunk("nd-05-2015-nd-cp-v1", "05/2015/NĐ-CP", "2015-01-12", "1. Quy định cũ.")
AMEND = chunk("nd-148-2018-nd-cp-v1", "148/2018/NĐ-CP", "2018-10-24", "1. Sửa đổi.")
OTHER = chunk("nd-44-2013-nd-cp-v1", "44/2013/NĐ-CP", "2013-05-09", "1. Hợp đồng lao động.")


def repealed(*contents, effective_clause=None):
    new = [chunk("nd-145-2020-nd-cp-v1", "145/2020/NĐ-CP", "2020-12-14", text, clause=i + 2, effective="2020-12-14")
           for i, text in enumerate(contents)]
    if effective_clause:
        new.append(chunk("nd-145-2020-nd-cp-v1", "145/2020/NĐ-CP", "2020-12-14", effective_clause, clause=1))
    return {(r["document_id"], r["expiry_date"]) for r in find_full_repeals([OLD, AMEND, OTHER] + new)}


class FindFullRepealsTest(unittest.TestCase):
    def test_list_under_lead_uses_effective_date_of_same_article(self):
        found = repealed(
            "2. Kể từ ngày Nghị định này có hiệu lực thi hành, các Nghị định sau đây hết hiệu lực thi hành:\n"
            "a) Nghị định số 44/2013/NĐ-CP ngày 09 tháng 5 năm 2013 của Chính phủ về hợp đồng lao động; "
            "Nghị định số 05/2015/NĐ-CP ngày 12 tháng 01 năm 2015 của Chính phủ; Nghị định số 148/2018/NĐ-CP "
            "ngày 24 tháng 10 năm 2018 sửa đổi, bổ sung một số điều của Nghị định số 05/2015/NĐ-CP;",
            effective_clause="1. Nghị định này có hiệu lực thi hành kể từ ngày 01 tháng 02 năm 2021.")
        self.assertEqual(found, {("nd-44-2013-nd-cp-v1", "2021-02-01"), ("nd-05-2015-nd-cp-v1", "2021-02-01"),
                                 ("nd-148-2018-nd-cp-v1", "2021-02-01")})

    def test_inline_forms_and_explicit_date(self):
        self.assertEqual(repealed("2. Bãi bỏ Nghị định số 05/2015/NĐ-CP ngày 12/01/2015 của Chính phủ."),
                         {("nd-05-2015-nd-cp-v1", "2020-12-14")})
        self.assertEqual(repealed("2. Nghị định số 05/2015/NĐ-CP ngày 12 tháng 01 năm 2015 hết hiệu lực "
                                  "kể từ ngày 01 tháng 7 năm 2021."), {("nd-05-2015-nd-cp-v1", "2021-07-01")})
        self.assertEqual(repealed("2. Nghị định này thay thế Nghị định số 05/2015/NĐ-CP."),
                         {("nd-05-2015-nd-cp-v1", "2020-12-14")})

    def test_amended_document_named_inside_an_item_is_not_repealed(self):
        self.assertEqual(repealed("2. Bãi bỏ Nghị định số 148/2018/NĐ-CP sửa đổi Nghị định số 05/2015/NĐ-CP."),
                         {("nd-148-2018-nd-cp-v1", "2020-12-14")})

    def test_partial_repeals_are_ignored(self):
        for text in (
            "2. Điều 5 của Nghị định số 05/2015/NĐ-CP hết hiệu lực thi hành.",
            "2. Bãi bỏ các quy định tại khoản 8 Điều 4 Nghị định số 05/2015/NĐ-CP.",
            "2. Nghị định này thay thế Nghị định số 05/2015/NĐ-CP, trừ các Điều 10, 61.",
            "2. Bãi bỏ các nội dung liên quan đến tỷ giá tại:\n- Nghị định số 05/2015/NĐ-CP ngày 12/01/2015;",
            "2. Những nội dung không hướng dẫn tại Nghị định này thực hiện theo quy định tại:\n"
            "a) Nghị định số 05/2015/NĐ-CP và các văn bản sửa đổi, bổ sung, thay thế;",
            "2. Trường hợp Nghị định số 05/2015/NĐ-CP hết hiệu lực thì áp dụng văn bản mới.",
        ):
            self.assertEqual(repealed(text), set(), text)

    def test_older_document_cannot_repeal_newer(self):
        newer = chunk("nd-148-2018-nd-cp-v1", "148/2018/NĐ-CP", "2018-10-24", "1. Sửa đổi.")
        older = chunk("nd-44-2013-nd-cp-v1", "44/2013/NĐ-CP", "2013-05-09",
                      "2. Nghị định số 148/2018/NĐ-CP hết hiệu lực.")
        self.assertEqual(find_full_repeals([newer, older]), [])


class CorpusLegalStatusTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.chunks = load_chunks(ROOT / DEFAULT_CHUNKS)
        cls.registry = {m["document_id"]: m for rel in REGISTRIES
                        for m in json.loads((ROOT / rel).read_text(encoding="utf-8"))}
        today = date.today().isoformat()
        cls.expiry: dict[str, str] = {}
        for r in find_full_repeals(cls.chunks):
            if r["expiry_date"] <= today:
                cls.expiry[r["document_id"]] = min(r["expiry_date"], cls.expiry.get(r["document_id"], "9999"))

    def test_fully_repealed_documents_are_not_marked_in_force(self):
        wrong = sorted((d, self.registry[d]["legal_status"], self.registry[d].get("expiry_date"), expiry)
                       for d, expiry in self.expiry.items()
                       if (self.registry[d]["legal_status"], self.registry[d].get("expiry_date"))
                       != ("het_hieu_luc", expiry))
        self.assertEqual(wrong, [], "chạy data/doanh-nghiep-mo-rong/apply_repeals.py --write rồi "
                                    "scripts/build_combined_corpus.py --write")
        stale = sorted({c["chunk_id"] for c in self.chunks if c["document_id"] in self.expiry
                        and (c["legal_status"], c["expiry_date"]) != ("het_hieu_luc", self.expiry[c["document_id"]])})
        self.assertEqual(stale[:5], [])

    def test_nd_05_2015_expired_from_2021_02_01_and_left_out_of_retrieval(self):
        self.assertEqual(self.expiry["nd-05-2015-nd-cp-v1"], "2021-02-01")
        meta = self.registry["nd-05-2015-nd-cp-v1"]
        self.assertEqual((meta["legal_status"], meta["expiry_date"], meta["repealed_by"]),
                         ("het_hieu_luc", "2021-02-01", "nd-145-2020-nd-cp-v1__dieu-114__k2__0"))
        docs = {c["document_id"] for c in filter_chunks(self.chunks, DEFAULT_LEGAL_STATUS)}
        self.assertNotIn("nd-05-2015-nd-cp-v1", docs)
        self.assertIn("bl-45-2019-qh14-v1", docs)


if __name__ == "__main__":
    unittest.main()
