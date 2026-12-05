"""Kiểm source_url trong registry: link phải mở đúng trang văn bản, không về trang chủ.

    python scripts/check_source_urls.py                 # in bảng, exit 1 nếu có link hỏng
    python scripts/check_source_urls.py --json out.json # thêm báo cáo JSON

Mỗi link nhận một trong các kết quả:
- ok: HTTP 200 và trang có số hiệu văn bản (bỏ qua hoa/thường, khoảng trắng).
- broken: lỗi HTTP 4xx/5xx khác 403/429, chuyển hướng về trang chủ, hoặc trang không có số hiệu.
- unverified: không kiểm được (403/429 do trang chặn truy cập tự động, timeout, lỗi mạng).
  Link unverified phải mở tay; không coi là ok.
"""

from __future__ import annotations

import argparse
import gzip
import json
import re
import sys
import unicodedata
import urllib.error
import urllib.request
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Callable
from urllib.parse import urlsplit

ROOT = Path(__file__).resolve().parents[1]
REGISTRY = ROOT / "data" / "doanh-nghiep" / "registry" / "documents.json"
USER_AGENT = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/120 Safari/537.36"
BLOCKED = {403, 429}

# fetch(url) -> (status, final_url, text); raise OSError khi lỗi mạng.
Fetch = Callable[[str], "tuple[int, str, str]"]


@dataclass
class UrlCheck:
    document_id: str
    document_number: str
    url: str
    result: str
    detail: str


def _norm(text: str) -> str:
    text = unicodedata.normalize("NFC", text).lower()
    return re.sub(r"\s+", "", text)


def is_home_page(url: str) -> bool:
    parts = urlsplit(url)
    return parts.path in ("", "/") and not parts.query


def fetch(url: str, timeout: float = 60.0) -> tuple[int, str, str]:
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT, "Accept-Encoding": "gzip"})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            body = resp.read()
            if resp.headers.get("Content-Encoding") == "gzip":
                body = gzip.decompress(body)
            return resp.status, resp.geturl(), body.decode("utf-8", errors="ignore")
    except urllib.error.HTTPError as exc:
        return exc.code, exc.geturl() or url, ""


def check_one(doc: dict, fetcher: Fetch) -> UrlCheck:
    url, number = doc["source_url"], doc["document_number"]
    base = UrlCheck(doc["document_id"], number, url, "", "")
    try:
        status, final_url, text = fetcher(url)
    except (OSError, TimeoutError) as exc:
        base.result, base.detail = "unverified", f"network error: {exc}"
        return base
    if status in BLOCKED:
        base.result, base.detail = "unverified", f"HTTP {status} (trang chặn truy cập tự động, mở tay để kiểm)"
    elif status != 200:
        base.result, base.detail = "broken", f"HTTP {status}"
    elif is_home_page(final_url):
        base.result, base.detail = "broken", f"chuyển hướng về trang chủ: {final_url}"
    elif _norm(number) not in _norm(text):
        base.result, base.detail = "broken", f"trang không có số hiệu {number}"
    else:
        base.result, base.detail = "ok", "HTTP 200, có số hiệu"
    return base


def check_registry(registry: list[dict], fetcher: Fetch = fetch) -> list[UrlCheck]:
    return [check_one(doc, fetcher) for doc in registry]


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--registry", type=Path, default=REGISTRY)
    ap.add_argument("--json", type=Path, default=None, help="ghi báo cáo JSON")
    args = ap.parse_args(argv)
    registry = json.loads(args.registry.read_text(encoding="utf-8"))
    results = check_registry(registry)
    for r in results:
        print(f"{r.result:<10} {r.document_id:<26} {r.detail}")
    counts = {k: sum(r.result == k for r in results) for k in ("ok", "broken", "unverified")}
    print(f"ok={counts['ok']} broken={counts['broken']} unverified={counts['unverified']}")
    if args.json:
        args.json.write_text(json.dumps([asdict(r) for r in results], ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    return 1 if counts["broken"] else 0


if __name__ == "__main__":
    sys.exit(main())
