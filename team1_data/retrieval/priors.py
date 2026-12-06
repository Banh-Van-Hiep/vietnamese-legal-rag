"""Ưu tiên khi xếp hạng lại kết quả retrieval trên corpus gộp (chính + mở rộng).

Hai quy tắc, áp sau khi BM25 hoặc Hybrid RRF đã cho danh sách ứng viên:

1. Nguồn: chunk của 1.000 văn bản mở rộng nhân điểm `expanded_weight` (mặc định 0,8). Corpus chính là
   8 văn bản lõi về doanh nghiệp; văn bản mở rộng gồm cả lao động, kế toán, thuế... dễ chen vào top-k.
2. Trích dẫn tường minh trong câu hỏi: câu hỏi nêu số hiệu văn bản (vd "Nghị định 64/2026/NĐ-CP",
   "67/VBHN-VPQH") thì chunk của văn bản đó nhân `mentioned_document`; nếu câu hỏi còn nêu "Điều Y"
   ("khoản X Điều Y") thì chunk đúng Điều đó nhân thêm `mentioned_article` (và `mentioned_clause` khi
   đúng Khoản). Dense không bắt được số hiệu nên thiếu quy tắc này Hybrid bỏ sót văn bản được hỏi đích danh.

Hệ số chọn trên Dev Set (xem team1_data/docs_1/week13/tasks.md mục 8); cấu hình ở retrieval_v2.json "priors".
"""

from __future__ import annotations

import json
import re
import unicodedata
from collections.abc import Iterable, Mapping, Sequence
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
CONFIG = Path(__file__).with_name("retrieval_v2.json")

# Ký tự Kirin trông như chữ Latin, có trong số hiệu của nguồn crawl (vd "152/2025/TT-BTС").
_LOOKALIKE = str.maketrans("АВЕКМНОРСТХаеорсх", "ABEKMHOPCTXAEOPCX")
_NUMBER = re.compile(r"\d+[a-zA-Z]?/(?:\d{4}/)?\s?[A-ZĐa-zđ][^\s,;:?!()\"“”]*")
_ARTICLE = re.compile(r"(?:kho[aả]n\s+(\d+)\s+)?Đi[eề]u\s+(\d+[a-zđ]?)\b", re.IGNORECASE)


def number_key(number: str) -> str:
    """Chuẩn hóa số hiệu để so khớp: NFC, chữ hoa, bỏ khoảng trắng và dấu câu cuối, đổi ký tự Kirin."""
    text = unicodedata.normalize("NFC", number).translate(_LOOKALIKE).upper()
    return re.sub(r"\s+", "", text).rstrip(".,;:")


def _year_key(key: str) -> str | None:
    m = re.match(r"^(\d+[A-Z]?/\d{4})/", key)
    return m.group(1) if m else None


class RetrievalPriors:
    def __init__(
        self,
        document_numbers: Mapping[str, str],
        expanded_documents: Iterable[str],
        *,
        expanded_weight: float = 0.8,
        mentioned_document: float = 2.0,
        mentioned_article: float = 2.0,
        mentioned_clause: float = 2.0,
    ) -> None:
        for name, value in (("expanded_weight", expanded_weight), ("mentioned_document", mentioned_document),
                            ("mentioned_article", mentioned_article), ("mentioned_clause", mentioned_clause)):
            if isinstance(value, bool) or not isinstance(value, (int, float)) or value <= 0:
                raise ValueError(f"{name} must be a positive number")
        self.expanded = frozenset(expanded_documents)
        self.expanded_weight = float(expanded_weight)
        self.mentioned_document = float(mentioned_document)
        self.mentioned_article = float(mentioned_article)
        self.mentioned_clause = float(mentioned_clause)
        self._by_number: dict[str, set[str]] = {}
        for document_id, number in document_numbers.items():
            key = number_key(number)
            self._by_number.setdefault(key, set()).add(document_id)
            year = _year_key(key)
            if year:  # câu hỏi hay viết "Nghị định 168/2025" không kèm ký hiệu
                self._by_number.setdefault(year, set()).add(document_id)

    @classmethod
    def from_chunks(cls, chunks: Iterable[Mapping], config: Mapping | None = None,
                    root: Path = ROOT) -> "RetrievalPriors":
        cfg = dict(json.loads(CONFIG.read_text(encoding="utf-8"))["priors"] if config is None else config)
        registry = json.loads((root / cfg.pop("expanded_registry")).read_text(encoding="utf-8"))
        cfg.pop("enabled", None)
        cfg.pop("evidence", None)
        numbers = {c["document_id"]: c["document_number"] for c in chunks}
        return cls(numbers, [m["document_id"] for m in registry], **cfg)

    def references(self, question: str) -> tuple[set[str], list[tuple[str, str, str]]]:
        """(văn bản được nêu, [(văn bản, article_id, khoản)]) suy ra từ câu hỏi."""
        documents: set[str] = set()
        for raw in _NUMBER.findall(question):
            key = number_key(raw)
            found = self._by_number.get(key) or self._by_number.get(_year_key(key + "/") or "", set())
            documents |= found
        articles = _ARTICLE.findall(question)
        refs = [(d, f"dieu-{a.lower()}", k) for d in sorted(documents) for k, a in articles]
        return documents, refs

    def rescore(self, question: str, rows: Sequence[Mapping]) -> list[dict]:
        """Nhân điểm theo hai quy tắc rồi xếp lại (giữ thứ tự cũ khi bằng điểm), đánh lại rank từ 1."""
        documents, refs = self.references(question)
        scored = []
        for order, row in enumerate(rows):
            weight = self.expanded_weight if row["document_id"] in self.expanded else 1.0
            if row["document_id"] in documents:
                weight *= self.mentioned_document
                clauses = [k for d, a, k in refs if d == row["document_id"] and a == row["article_id"]]
                if clauses:
                    weight *= self.mentioned_article
                    if any(k and f"__k{k}__" in row["chunk_id"] for k in clauses):
                        weight *= self.mentioned_clause
            scored.append((-float(row["score"]) * weight, order, row, float(row["score"]) * weight))
        scored.sort(key=lambda x: (x[0], x[1]))
        out = []
        for rank, (_, _, row, score) in enumerate(scored, start=1):
            new = dict(row)
            new.update(score=score, rank=rank)
            out.append(new)
        return out
