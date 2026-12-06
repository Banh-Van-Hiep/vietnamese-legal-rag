Dev Set `team1_data/golden/test_set_v1.json` sha256 `2d4b1f4db19e` · 62 câu có gold · corpus 62958 chunk được index

| Cấu hình | R@5 | R@10 | R@20 | MRR@20 | hit@5 | R@5 theo Điều | R@5 strict | p50 ms | p95 ms | build ms | chunk |
|---|---|---|---|---|---|---|---|---|---|---|---|
| bm25_k1.2_b0.75 | 0.911 | 0.952 | 0.960 | 0.827 | 0.968 | 0.984 | 0.855 | 1.2 | 1.7 | 236274 | 62958 |
| hybrid_k60_aiteamvn_w0.5-1 | 0.992 | 1.000 | 1.000 | 0.957 | 1.000 | 1.000 | 0.944 | 789.9 | 857.9 | 248116 | 62958 |

Theo nhóm câu hỏi (`review_status`):

| Cấu hình | Nhóm | Số câu | R@5 | R@20 | MRR@20 | hit@5 | R@5 theo Điều |
|---|---|---|---|---|---|---|---|
| bm25_k1.2_b0.75 | draft_needs_legal_review | 62 | 0.911 | 0.960 | 0.827 | 0.968 | 0.984 |
| hybrid_k60_aiteamvn_w0.5-1 | draft_needs_legal_review | 62 | 0.992 | 1.000 | 0.957 | 1.000 | 1.000 |
