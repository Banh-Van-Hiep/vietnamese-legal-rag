Dev Set `team1_data/golden/golden_phase1.json` sha256 `b308cb5eea20` · 110 câu có gold · corpus 2576 chunk được index

| Cấu hình | R@5 | R@10 | R@20 | MRR@20 | hit@5 | R@5 theo Điều | R@5 strict | p50 ms | p95 ms | build ms | chunk |
|---|---|---|---|---|---|---|---|---|---|---|---|
| bm25_k1.2_b0.75 | 0.874 | 0.919 | 0.934 | 0.818 | 0.946 | 0.920 | 0.792 | 0.8 | 1.3 | 6902 | 2576 |
| hybrid_k60_aiteamvn_w0.5-1 | 0.921 | 0.950 | 0.971 | 0.946 | 0.982 | 0.959 | 0.901 | 233.0 | 260.1 | 8657 | 2576 |

Theo nhóm câu hỏi (`review_status`):

| Cấu hình | Nhóm | Số câu | R@5 | R@20 | MRR@20 | hit@5 | R@5 theo Điều |
|---|---|---|---|---|---|---|---|
| bm25_k1.2_b0.75 | draft_needs_legal_review | 70 | 0.986 | 1.000 | 0.827 | 0.986 | 0.986 |
| bm25_k1.2_b0.75 | team2_reviewed | 40 | 0.678 | 0.819 | 0.802 | 0.875 | 0.804 |
| hybrid_k60_aiteamvn_w0.5-1 | draft_needs_legal_review | 70 | 0.986 | 1.000 | 0.966 | 0.986 | 0.986 |
| hybrid_k60_aiteamvn_w0.5-1 | team2_reviewed | 40 | 0.808 | 0.920 | 0.911 | 0.975 | 0.912 |
