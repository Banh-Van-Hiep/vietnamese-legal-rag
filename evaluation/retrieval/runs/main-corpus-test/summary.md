Dev Set `team1_data/golden/test_set_v1.json` sha256 `2d4b1f4db19e` · 62 câu có gold · corpus 2576 chunk được index

| Cấu hình | R@5 | R@10 | R@20 | MRR@20 | hit@5 | R@5 theo Điều | R@5 strict | p50 ms | p95 ms | build ms | chunk |
|---|---|---|---|---|---|---|---|---|---|---|---|
| bm25_k1.2_b0.75 | 0.960 | 0.984 | 0.984 | 0.874 | 1.000 | 1.000 | 0.919 | 0.9 | 1.2 | 6932 | 2576 |
| hybrid_k60_aiteamvn_w0.5-1 | 1.000 | 1.000 | 1.000 | 0.957 | 1.000 | 1.000 | 0.927 | 232.1 | 254.3 | 8510 | 2576 |

Theo nhóm câu hỏi (`review_status`):

| Cấu hình | Nhóm | Số câu | R@5 | R@20 | MRR@20 | hit@5 | R@5 theo Điều |
|---|---|---|---|---|---|---|---|
| bm25_k1.2_b0.75 | draft_needs_legal_review | 62 | 0.960 | 0.984 | 0.874 | 1.000 | 1.000 |
| hybrid_k60_aiteamvn_w0.5-1 | draft_needs_legal_review | 62 | 1.000 | 1.000 | 0.957 | 1.000 | 1.000 |
