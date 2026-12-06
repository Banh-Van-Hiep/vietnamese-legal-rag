Dev Set `team1_data/golden/golden_phase1.json` sha256 `b308cb5eea20` · 110 câu có gold · corpus 59516 chunk được index

| Cấu hình | R@5 | R@10 | R@20 | MRR@20 | hit@5 | R@5 theo Điều | R@5 strict | p50 ms | p95 ms | build ms | chunk |
|---|---|---|---|---|---|---|---|---|---|---|---|
| bm25_k1.2_b0.75_priors | 0.853 | 0.910 | 0.920 | 0.827 | 0.927 | 0.894 | 0.790 | 1.7 | 2.7 | 294129 | 59516 |
| hybrid_k60_aiteamvn_w0.5-1_priors | 0.915 | 0.947 | 0.971 | 0.920 | 0.973 | 0.959 | 0.898 | 901.7 | 1137.9 | 313123 | 59516 |

Theo nhóm câu hỏi (`review_status`):

| Cấu hình | Nhóm | Số câu | R@5 | R@20 | MRR@20 | hit@5 | R@5 theo Điều |
|---|---|---|---|---|---|---|---|
| bm25_k1.2_b0.75_priors | draft_needs_legal_review | 70 | 0.943 | 0.986 | 0.830 | 0.943 | 0.943 |
| bm25_k1.2_b0.75_priors | team2_reviewed | 40 | 0.696 | 0.805 | 0.821 | 0.900 | 0.808 |
| hybrid_k60_aiteamvn_w0.5-1_priors | draft_needs_legal_review | 70 | 0.986 | 1.000 | 0.927 | 0.986 | 1.000 |
| hybrid_k60_aiteamvn_w0.5-1_priors | team2_reviewed | 40 | 0.793 | 0.919 | 0.907 | 0.950 | 0.887 |
