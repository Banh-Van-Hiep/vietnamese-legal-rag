"""Tìm văn bản bị một văn bản khác trong corpus bãi bỏ toàn bộ (hết hiệu lực toàn bộ).

Chỉ đọc nội dung chunk, không dùng nguồn ngoài. Nhận ba dạng câu trong điều khoản thi hành:

1. "<Loại> số X ... hết hiệu lực (thi hành) kể từ ..." (một câu, có thể nhiều văn bản ngăn bằng ";").
2. Câu dẫn kết thúc bằng ":" ("Các Nghị định sau đây hết hiệu lực...:", "Nghị định này thay thế các văn bản sau:",
   "Bãi bỏ toàn bộ các văn bản ... sau đây:") rồi danh sách a), b)... hoặc 1., 2....
3. "Bãi bỏ (toàn bộ) <Loại> số X ...".

Một văn bản chỉ tính là bị bãi bỏ toàn bộ khi số hiệu của nó đứng đầu mục (ngay sau tên loại văn bản).
Mục "Điều 5 của Nghị định số X", "các quy định tại Nghị định số X" hay "Nghị định số Y sửa đổi Nghị định số X"
không tính cho X; mục có "trừ" (thay thế trừ một số Điều) cũng không tính.

Ngày hết hiệu lực: ngày ghi rõ sau động từ ("hết hiệu lực từ ngày 01/7/2025"); nếu không có thì ngày
"có hiệu lực ... từ ngày ..." ghi trong cùng Điều của văn bản bãi bỏ; nếu vẫn không có thì effective_date
của văn bản bãi bỏ.
"""

from __future__ import annotations

import re
from collections.abc import Iterable, Mapping
from datetime import date

from team1_data.retrieval.priors import number_key

_TYPE = r"(?:Bộ luật|Luật|Pháp lệnh|Nghị định|Nghị quyết|Thông tư liên tịch|Thông tư|Quyết định)"
_NUMBER = re.compile(r"\d+[a-zA-Z]?/(?:\d{4}/)?[A-ZĐa-zđ][^\s,;:?!()\"“”]*")
# Phần đứng trước số hiệu trong mục: dấu mục, động từ, tên loại, tên văn bản không chứa số
# ("Luật Doanh nghiệp số", "Nghị định này thay thế Nghị định số"), hoặc nối tiếp "số X và Luật số".
_HEAD_ONE = (r"(?:[a-zđ]\)|\d+\.|-|\+)?\s*(?:và\s+)?(?:(?:bãi bỏ|thay thế)(?:\s+toàn bộ)?\s+)?(?:các\s+)?"
             + _TYPE + r"(?:\s+[^\s\d]+){0,30}?(?:\s+số)?")
_HEAD = re.compile(r"^" + _HEAD_ONE + r"(?:\s+" + _NUMBER.pattern + r"\s+và\s+" + _TYPE + r"(?:\s+số)?)?\s*$",
                   re.IGNORECASE)
# Mục: ngăn bằng ";" hoặc hết câu.
_UNIT = re.compile(r"(?:[^;.]|\.(?!\s+[A-ZĐ]))+")
_EXPIRED = re.compile(r"hết hiệu lực(?! một phần)", re.IGNORECASE)
_REPLACE = re.compile(r"bãi bỏ|thay thế", re.IGNORECASE)
_REPEAL = re.compile(r"hết hiệu lực|bãi bỏ|thay thế", re.IGNORECASE)
# Câu dẫn chỉ về một phần văn bản thì danh sách theo sau không phải bãi bỏ toàn bộ.
_PARTIAL_LEAD = re.compile(r"nội dung|quy định|một phần|một số|Điều|khoản|điểm|cụm từ|phụ lục|mẫu", re.IGNORECASE)
# "thay thế Nghị định X, trừ các Điều 10, 61" hay "hết hiệu lực, trừ trường hợp sau đây": còn phần áp dụng.
_EXCEPT = re.compile(r"\btrừ\b")
_DATE = re.compile(r"(\d{1,2})\s*(?:tháng|/)\s*(\d{1,2})\s*(?:năm|/)\s*(\d{4})")
_FROM_DATE = re.compile(r"từ ngày\s+" + _DATE.pattern)
_CLAUSE = re.compile(r"^\d+\.\s")
_IN_FORCE_FROM = re.compile(r"có hiệu lực(?: thi hành)?(?: kể)? từ ngày\s+" + _DATE.pattern)


def _date(m: re.Match) -> str | None:
    d, mo, y = (int(x) for x in m.groups()[-3:])
    try:
        return date(y, mo, d).isoformat()
    except ValueError:
        return None


def _explicit_date(text: str) -> str | None:
    """Ngày ghi sau động từ bãi bỏ (bỏ qua ngày ban hành của văn bản bị bãi bỏ đứng trước động từ)."""
    verb = _REPEAL.search(text)
    m = _FROM_DATE.search(text, verb.end()) if verb else None
    return _date(m) if m else None


def find_full_repeals(chunks: Iterable[Mapping]) -> list[dict]:
    """[{document_id, repealed_by, chunk_id, expiry_date}] cho mỗi cặp (văn bản bị bãi bỏ, chunk bãi bỏ).

    Danh sách đầy đủ, chưa lọc theo ngày: văn bản có thể bị nhiều văn bản bãi bỏ; ngày có thể ở tương lai.
    """
    chunks = list(chunks)
    meta = {c["document_id"]: c for c in chunks}
    by_number: dict[str, set[str]] = {}
    for document_id, c in meta.items():
        by_number.setdefault(number_key(c["document_number"]), set()).add(document_id)
    in_force_from: dict[tuple[str, str], str] = {}
    for c in chunks:
        m = _IN_FORCE_FROM.search(c["content"])
        if m and _date(m):
            in_force_from.setdefault((c["document_id"], c["article_id"]), _date(m))

    found = []
    for c in chunks:
        if not _REPEAL.search(c["content"]):
            continue
        lead = None  # câu dẫn kết thúc bằng ":" đang chi phối các dòng danh sách phía sau
        for line in c["content"].split("\n"):
            line = line.strip()
            if lead is not None and _CLAUSE.match(line) and _CLAUSE.match(lead):
                lead = None  # sang khoản mới: hết danh sách của câu dẫn cấp khoản
            listed = lead is not None and _REPEAL.search(lead) and not _PARTIAL_LEAD.search(lead)
            if lead is None or listed:
                expiry = (_explicit_date(line) or (_explicit_date(lead) if lead else None)
                          or in_force_from.get((c["document_id"], c["article_id"])) or c["effective_date"])
                for unit in _UNIT.finditer(line):
                    if _EXCEPT.search(unit.group()):
                        continue
                    for m in _NUMBER.finditer(unit.group()):
                        if not _HEAD.match(unit.group()[: m.start()]):
                            continue
                        if not (listed or _EXPIRED.search(line) or _REPLACE.search(line, 0, unit.start() + m.start())):
                            continue
                        for target in sorted(by_number.get(number_key(m.group()), set()) - {c["document_id"]}):
                            if meta[target]["issued_date"] < c["issued_date"]:
                                found.append({"document_id": target, "repealed_by": c["document_id"],
                                              "chunk_id": c["chunk_id"], "expiry_date": expiry})
            if line.endswith(":"):
                lead = line
    return found
