Dev Set `team1_data/golden/edge_cases_v1.json` sha256 `84de18168697` · 17 câu có gold · corpus 59516 chunk được index

| Cấu hình | R@5 | R@10 | R@20 | MRR@20 | hit@5 | R@5 theo Điều | R@5 strict | p50 ms | p95 ms | build ms | chunk |
|---|---|---|---|---|---|---|---|---|---|---|---|
| bm25_k1.2_b0.75_priors | 0.882 | 0.971 | 1.000 | 0.848 | 0.941 | 1.000 | 0.824 | 1.9 | 2.8 | 272511 | 59516 |
| hybrid_k60_aiteamvn_w0.5-1_priors | 0.971 | 1.000 | 1.000 | 0.892 | 1.000 | 0.971 | 0.941 | 984.6 | 1221.3 | 289783 | 59516 |

Theo nhóm câu hỏi (`review_status`):

| Cấu hình | Nhóm | Số câu | R@5 | R@20 | MRR@20 | hit@5 | R@5 theo Điều |
|---|---|---|---|---|---|---|---|
| bm25_k1.2_b0.75_priors | draft_needs_legal_review | 17 | 0.882 | 1.000 | 0.848 | 0.941 | 1.000 |
| hybrid_k60_aiteamvn_w0.5-1_priors | draft_needs_legal_review | 17 | 0.971 | 1.000 | 0.892 | 1.000 | 0.971 |
