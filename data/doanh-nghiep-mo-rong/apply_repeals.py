"""Ghi tình trạng hết hiệu lực toàn bộ vào registry mở rộng, theo điều khoản bãi bỏ trong chính corpus.

Bộ dữ liệu HF (bản 08/2026) còn ghi nhiều văn bản là "còn hiệu lực"/"hết hiệu lực một phần" dù một văn bản
mới hơn trong corpus đã bãi bỏ toàn bộ (vd NĐ 05/2015/NĐ-CP bị NĐ 145/2020/NĐ-CP Điều 114 khoản 2 bãi bỏ
từ 01/02/2021). Script dò bằng team1_data.repeals.find_full_repeals trên corpus gộp rồi ghi cho mỗi văn
bản bị bãi bỏ (ngày hết hiệu lực <= hôm nay; nhiều văn bản bãi bỏ thì lấy ngày sớm nhất):
    legal_status = "het_hieu_luc", expiry_date, repealed_by = chunk_id của điều khoản bãi bỏ.

    python data/doanh-nghiep-mo-rong/apply_repeals.py --write   # sửa registry
    python scripts/build_combined_corpus.py --write              # dựng lại chunk mở rộng + corpus gộp
    python data/doanh-nghiep-mo-rong/apply_repeals.py --check    # registry khớp kết quả dò

Chạy lại sau mỗi lần build_from_hf.py (script đó dựng registry từ đầu theo tình trạng của nguồn).
"""

from __future__ import annotations

import argparse
import json
import sys
from datetime import date
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(ROOT))
from team1_data.repeals import find_full_repeals  # noqa: E402
from team1_data.retrieval.common import DEFAULT_CHUNKS, load_chunks  # noqa: E402

REGISTRY = HERE / "registry" / "documents.json"


def expected(chunks, today: str) -> dict[str, dict]:
    """{document_id: {expiry_date, repealed_by}}: lần bãi bỏ sớm nhất đã có hiệu lực tới `today`."""
    out: dict[str, dict] = {}
    for r in sorted(find_full_repeals(chunks), key=lambda r: (r["expiry_date"], r["chunk_id"])):
        if r["expiry_date"] <= today and r["document_id"] not in out:
            out[r["document_id"]] = {"expiry_date": r["expiry_date"], "repealed_by": r["chunk_id"]}
    return out


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    g = ap.add_mutually_exclusive_group(required=True)
    g.add_argument("--write", action="store_true")
    g.add_argument("--check", action="store_true")
    args = ap.parse_args()

    repeals = expected(load_chunks(ROOT / DEFAULT_CHUNKS), date.today().isoformat())
    registry = json.loads(REGISTRY.read_text(encoding="utf-8"))
    by_id = {m["document_id"]: m for m in registry}
    outside = sorted(set(repeals) - set(by_id))
    if outside:
        raise SystemExit(f"văn bản ngoài registry mở rộng bị bãi bỏ toàn bộ, sửa registry chính: {outside}")

    wrong = [d for d, r in repeals.items()
             if (by_id[d]["legal_status"], by_id[d].get("expiry_date"), by_id[d].get("repealed_by"))
             != ("het_hieu_luc", r["expiry_date"], r["repealed_by"])]
    if args.check:
        if wrong:
            print(f"[FAIL] {len(wrong)} văn bản bị bãi bỏ toàn bộ nhưng registry chưa ghi: {sorted(wrong)}")
            sys.exit(1)
        print(f"[OK] {len(repeals)} văn bản hết hiệu lực toàn bộ đã ghi trong registry")
        return
    for d in wrong:
        by_id[d].update(legal_status="het_hieu_luc", **repeals[d])
    REGISTRY.write_text(json.dumps(registry, ensure_ascii=False, indent=2) + "\n", encoding="utf-8", newline="\n")
    print(f"[OK] cập nhật {len(wrong)}/{len(repeals)} văn bản hết hiệu lực toàn bộ -> {REGISTRY.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
