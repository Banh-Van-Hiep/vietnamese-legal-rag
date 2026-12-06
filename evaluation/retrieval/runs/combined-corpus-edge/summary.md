Dev Set `team1_data/golden/edge_cases_v1.json` sha256 `84de18168697` · 17 câu có gold · corpus 62958 chunk được index

| Cấu hình | R@5 | R@10 | R@20 | MRR@20 | hit@5 | R@5 theo Điều | R@5 strict | p50 ms | p95 ms | build ms | chunk |
|---|---|---|---|---|---|---|---|---|---|---|---|
| bm25_k1.2_b0.75 | 0.647 | 0.735 | 0.735 | 0.539 | 0.706 | 0.882 | 0.618 | 1.6 | 2.5 | 242062 | 62958 |
| hybrid_k60_aiteamvn_w0.5-1 | 0.765 | 0.765 | 0.853 | 0.646 | 0.824 | 0.853 | 0.735 | 807.5 | 862.7 | 254904 | 62958 |

Theo nhóm câu hỏi (`review_status`):

| Cấu hình | Nhóm | Số câu | R@5 | R@20 | MRR@20 | hit@5 | R@5 theo Điều |
|---|---|---|---|---|---|---|---|
| bm25_k1.2_b0.75 | draft_needs_legal_review | 17 | 0.647 | 0.735 | 0.539 | 0.706 | 0.882 |
| hybrid_k60_aiteamvn_w0.5-1 | draft_needs_legal_review | 17 | 0.765 | 0.853 | 0.646 | 0.824 | 0.853 |
