Dev Set `team1_data/golden/edge_cases_v1.json` sha256 `84de18168697` · 17 câu có gold · corpus 62958 chunk được index

| Cấu hình | R@5 | R@10 | R@20 | MRR@20 | hit@5 | R@5 theo Điều | R@5 strict | p50 ms | p95 ms | build ms | chunk |
|---|---|---|---|---|---|---|---|---|---|---|---|
| bm25_k1.2_b0.75_priors | 0.882 | 0.971 | 1.000 | 0.847 | 0.941 | 1.000 | 0.824 | 1.9 | 3.1 | 255758 | 62958 |
| hybrid_k60_aiteamvn_w0.5-1_priors | 0.971 | 1.000 | 1.000 | 0.902 | 1.000 | 0.971 | 0.941 | 862.5 | 960.1 | 269227 | 62958 |

Theo nhóm câu hỏi (`review_status`):

| Cấu hình | Nhóm | Số câu | R@5 | R@20 | MRR@20 | hit@5 | R@5 theo Điều |
|---|---|---|---|---|---|---|---|
| bm25_k1.2_b0.75_priors | draft_needs_legal_review | 17 | 0.882 | 1.000 | 0.847 | 0.941 | 1.000 |
| hybrid_k60_aiteamvn_w0.5-1_priors | draft_needs_legal_review | 17 | 0.971 | 1.000 | 0.902 | 1.000 | 0.971 |
