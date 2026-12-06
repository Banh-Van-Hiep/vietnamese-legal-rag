Dev Set `team1_data/golden/golden_phase1.json` sha256 `b308cb5eea20` · 110 câu có gold · corpus 62958 chunk được index

| Cấu hình | R@5 | R@10 | R@20 | MRR@20 | hit@5 | R@5 theo Điều | R@5 strict | p50 ms | p95 ms | build ms | chunk |
|---|---|---|---|---|---|---|---|---|---|---|---|
| bm25_k1.2_b0.75 | 0.784 | 0.843 | 0.894 | 0.778 | 0.864 | 0.839 | 0.731 | 1.3 | 2.1 | 244974 | 62958 |
| hybrid_k60_aiteamvn_w0.5-1 | 0.906 | 0.929 | 0.959 | 0.900 | 0.973 | 0.955 | 0.857 | 808.3 | 867.0 | 256784 | 62958 |

Theo nhóm câu hỏi (`review_status`):

| Cấu hình | Nhóm | Số câu | R@5 | R@20 | MRR@20 | hit@5 | R@5 theo Điều |
|---|---|---|---|---|---|---|---|
| bm25_k1.2_b0.75 | draft_needs_legal_review | 70 | 0.871 | 0.971 | 0.782 | 0.871 | 0.900 |
| bm25_k1.2_b0.75 | team2_reviewed | 40 | 0.630 | 0.759 | 0.771 | 0.850 | 0.733 |
| hybrid_k60_aiteamvn_w0.5-1 | draft_needs_legal_review | 70 | 0.986 | 1.000 | 0.912 | 0.986 | 1.000 |
| hybrid_k60_aiteamvn_w0.5-1 | team2_reviewed | 40 | 0.767 | 0.887 | 0.878 | 0.950 | 0.875 |
