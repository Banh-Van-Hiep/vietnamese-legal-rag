Dev Set `team1_data/golden/test_set_v1.json` sha256 `2d4b1f4db19e` · 62 câu có gold · corpus 59516 chunk được index

| Cấu hình | R@5 | R@10 | R@20 | MRR@20 | hit@5 | R@5 theo Điều | R@5 strict | p50 ms | p95 ms | build ms | chunk |
|---|---|---|---|---|---|---|---|---|---|---|---|
| bm25_k1.2_b0.75_priors | 0.944 | 0.976 | 0.992 | 0.858 | 1.000 | 1.000 | 0.887 | 1.6 | 2.1 | 282881 | 59516 |
| hybrid_k60_aiteamvn_w0.5-1_priors | 1.000 | 1.000 | 1.000 | 0.957 | 1.000 | 1.000 | 0.944 | 919.1 | 1123.9 | 299741 | 59516 |

Theo nhóm câu hỏi (`review_status`):

| Cấu hình | Nhóm | Số câu | R@5 | R@20 | MRR@20 | hit@5 | R@5 theo Điều |
|---|---|---|---|---|---|---|---|
| bm25_k1.2_b0.75_priors | draft_needs_legal_review | 62 | 0.944 | 0.992 | 0.858 | 1.000 | 1.000 |
| hybrid_k60_aiteamvn_w0.5-1_priors | draft_needs_legal_review | 62 | 1.000 | 1.000 | 0.957 | 1.000 | 1.000 |
