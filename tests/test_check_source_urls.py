import importlib.util
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("check_source_urls", ROOT / "scripts" / "check_source_urls.py")
mod = importlib.util.module_from_spec(spec)
sys.modules[spec.name] = mod
spec.loader.exec_module(mod)

DOC = {"document_id": "luat-59-2020-qh14-v1", "document_number": "59/2020/QH14",
       "source_url": "https://vbpl.vn/van-ban/chi-tiet/luat-doanh-nghiep-so-59-2020-qh14--142881"}


def fake(status, final_url, text="", exc=None):
    def fetch(url):
        if exc:
            raise exc
        return status, final_url, text
    return fetch


class CheckSourceUrlsTest(unittest.TestCase):
    def result(self, fetcher):
        return mod.check_one(DOC, fetcher).result

    def test_ok_when_page_has_document_number(self):
        self.assertEqual(self.result(fake(200, DOC["source_url"], "Luật Doanh nghiệp số 59/2020/QH14")), "ok")

    def test_redirect_to_home_page_is_broken(self):
        self.assertEqual(self.result(fake(200, "https://vbpl.vn/", "Trang chủ 59/2020/QH14")), "broken")

    def test_page_without_number_is_broken(self):
        self.assertEqual(self.result(fake(200, DOC["source_url"], "Nghị định 47/2021/NĐ-CP")), "broken")

    def test_http_error_is_broken(self):
        self.assertEqual(self.result(fake(404, DOC["source_url"])), "broken")

    def test_bot_block_and_network_error_are_unverified(self):
        self.assertEqual(self.result(fake(403, DOC["source_url"])), "unverified")
        self.assertEqual(self.result(fake(0, "", exc=TimeoutError("slow"))), "unverified")

    def test_exit_code_counts_only_broken(self):
        results = mod.check_registry([DOC, DOC], fake(403, DOC["source_url"]))
        self.assertTrue(all(r.result == "unverified" for r in results))


if __name__ == "__main__":
    unittest.main()
