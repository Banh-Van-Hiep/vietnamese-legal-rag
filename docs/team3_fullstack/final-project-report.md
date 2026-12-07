# Final Project Report — Vietnamese Legal RAG Assistant

**Loại:** báo cáo cuối kỳ chung, Team 3 tổng hợp (VLRA-84; phần đánh giá G5 là VLRA-81).
**Đối chiếu:** `develop` tại `b025ad5` (06/12/2026). Mọi số liệu lấy từ file đã lưu trong repo, ghi nguồn ở từng
bảng; báo cáo không đo lại. Phần Data & Retrieval và AI/RAG tóm tắt từ nội dung Team 1 và Team 2 bàn giao;
bản đầy đủ nằm ở nguồn được dẫn.

## 1. Tóm tắt

Hệ thống trả lời câu hỏi về pháp luật doanh nghiệp Việt Nam bằng Retrieval-Augmented Generation. Mỗi nhận định
trong câu trả lời phải gắn trích dẫn `[Ck]` tới đúng đoạn luật đã đưa vào prompt; người dùng bấm trích dẫn để xem
nguyên văn Điều. Khi không đủ căn cứ, hệ thống trả `insufficient_context` thay vì đoán; lỗi kỹ thuật được báo
thành lỗi, không bị biến thành "thiếu căn cứ".

Trên Test Set độc lập 77 câu, cổng G5 đạt cả ba ngưỡng định lượng: Recall@5 của Retrieval, citation correctness
và điểm chấm mù của cấu hình target so với baseline (mục 7). Kết quả là **nghiệm thu kỹ thuật có giới hạn**:
Test Set chưa được thẩm định pháp lý, hallucination chỉ được ước lượng bằng đối chiếu từ vựng, chế độ chạy demo
(BM25-only) khác cấu hình target của G5 (Hybrid + BGE Rerank), và **G5 đo trên corpus chính 8 văn bản** trong khi
hệ thống hiện chạy corpus gộp 1.008 văn bản (mục 7).

## 2. Bài toán và phạm vi

| Hạng mục | Phạm vi |
| --- | --- |
| Lĩnh vực | Luật Doanh nghiệp và văn bản liên quan; corpus chạy thật 1.008 văn bản (8 văn bản chính + 1.000 văn bản mở rộng), 62.958 đoạn cấp Khoản |
| Người dùng | Người cần tra cứu nhanh quy định doanh nghiệp, có căn cứ để tự đối chiếu |
| Chức năng | Hỏi đáp nhiều lượt, trích dẫn mở được nguyên văn, lịch sử hội thoại, từ chối khi thiếu căn cứ |
| Ngoài phạm vi | Tư vấn pháp lý thay luật sư, lĩnh vực ngoài 1.008 văn bản trong corpus |

Yêu cầu nghiệp vụ BR-01..07 và NFR-01..16: [REQUIREMENTS](../REQUIREMENTS.md); kiến trúc chuẩn:
[ARCHITECTURE](../ARCHITECTURE.md).

## 3. Kiến trúc tổng thể

```text
React (Vite, Nginx) ──REST + SSE──> Java Spring Boot (profile rag) ──HTTP JSON nội bộ──> Python FastAPI (Team 2)
                                         │                                                  │
                                         ▼                                                  ▼
                                   PostgreSQL (hội thoại,                       Retrieval Team 1 (BM25 / Hybrid RRF)
                                   receipt, citation)                           → Rerank (tùy chọn) → Context Builder
                                                                                → Prompt → LLM (Gemini) → kiểm citation
```

- Ba team giao tiếp qua schema trong [contracts/v0.1](../../contracts/v0.1/CONTRACT.md); không team nào sửa
  implementation của team khác để khớp contract.
- Trình duyệt chỉ gọi Java (`/api/v1/*`); API nội bộ `/internal/v1/*` của Python không mở ra ngoài.
- Chuỗi timeout: AI 45 s < Java 50 s < Frontend 60 s; tra cứu Điều luật Java → AI ≤ 10 s, Frontend ≤ 15 s
  ([ARCHITECTURE §8.1](../ARCHITECTURE.md)).

## 4. Data & Retrieval (Team 1)

Nguồn: `team1_data/docs_1/week12/tasks.md` mục 6.1 (VLRA-82), [README Team 1](../team1_data/README.md),
`evaluation/retrieval/runs/vlra77/`.

- **Dữ liệu:** thu thập, làm sạch, chuẩn hóa và tách văn bản theo cấu trúc Điều/Khoản/Điểm; mỗi chunk có metadata
  nguồn, phiên bản, hiệu lực (schema 31 trường). **Article Store** (`articles.jsonl`) giữ nguyên văn từng Điều cho
  Document Viewer.
- **BM25:** tách từ tiếng Việt bằng Underthesea. **Dense:** model `AITeamVN/Vietnamese_Embedding` + Qdrant.
  **Hybrid:** Reciprocal Rank Fusion, k = 60, trọng số BM25 : Dense = 0,5 : 1.
- **Corpus gộp (06/12/2026):** 8 văn bản chính + 1.000 văn bản mở rộng = 1.008 văn bản, 62.958 chunk, Article Store
  18.669 Điều (`data/corpus/processed/`). 63 văn bản bị văn bản mới hơn trong corpus bãi bỏ toàn bộ được ghi
  `het_hieu_luc` và loại khỏi index (3.442 chunk); Viewer vẫn mở được các Điều này.
- **Index snapshot:** số liệu VLRA-77 và G5 dưới đây đo trên corpus chính 2.576 chunk (snapshot tái lập
  `2026-11-27-01`); `2026-12-06-02` (59.516 chunk, corpus gộp) là bản hiện hành, có manifest và SHA-256 trong
  `team1_data/retrieval/index_snapshots/`. Trên `2026-12-06-02`, Dev/Test/Edge giữ nguyên số của `2026-12-06-01`
  (riêng Edge Hybrid MRR@20 0,902 → 0,892); gold của các bộ đề đều thuộc 8 văn bản chính nên chỉ cho thấy
  không tụt, không đo được lợi ích của corpus mở rộng (`team1_data/docs_1/week13/tasks.md`).

| Chỉ số Retrieval trên Test Set (Hybrid, VLRA-77) | Kết quả |
| --- | ---: |
| Câu hỏi / có gold / refusal | 77 / 62 / 15 |
| Recall@5 / @10 / @20 (chuẩn hóa đơn vị tương đương) | 1,000 / 1,000 / 1,000 |
| MRR@20 (chuẩn hóa) | 0,957 |
| Strict Recall@5 / @10 / @20 | 0,9274 / 0,9919 / 1,000 |
| Strict MRR@20 | 0,6976 |
| Retrieval latency p50 / p95 | 136,4 ms / 148,58 ms |

Giới hạn (theo Team 1): Test Set dựng từ văn bản luật nên có thể dễ hơn câu hỏi thực tế; Recall@5 = 1,000 là
Hybrid sau chuẩn hóa, không phải BM25-only; độ trễ Retrieval không phải độ trễ end-to-end.

## 5. AI & RAG (Team 2)

Nguồn đầy đủ: [final_report_ai_rag.md](../team2_rag/final_report_ai_rag.md) (VLRA-T2-49).

- **Pipeline:** Retrieval → BGE Reranker (tùy chọn; lỗi hoặc quá 4 s thì giữ thứ hạng Retrieval) → Context Builder
  (nguyên chunk, gắn nhãn nguồn) → Prompt → Gemini → parse JSON → kiểm citation → kiểm claim (khi bật).
- **Trích dẫn:** `answered` phải có marker liên tục từ `[C1]`, khớp 1–1 với `citations` và metadata nguồn;
  `insufficient_context` không có citation. Đầu ra sai bị chặn bằng `INVALID_LLM_OUTPUT` / `CITATION_INVALID`,
  không tự sửa.
- **Đồng thời:** 1 lượt chạy + tối đa 4 lượt chờ trong cùng hạn 45 s; hàng đầy trả 503, chờ quá hạn trả 504
  ([ADR 0004](../decisions/0004-single-llm-slot.md), vẫn ở trạng thái Proposed).
- **Hạn mức LLM:** giãn cách mặc định 12 lượt gọi Gemini/phút, tính cả retry.
- **Đóng gói:** image Python 3.12, chế độ bàn giao BM25-only + Gemini, một worker
  ([ai-service-handoff.md](../team2_rag/ai-service-handoff.md)).

## 6. Ứng dụng Fullstack (Team 3)

Thiết kế chi tiết: [docs/team3_fullstack](README.md).

| Phần | Nội dung chính | Tài liệu |
| --- | --- | --- |
| Public API | `POST /api/v1/chat/stream` (SSE: `meta` → heartbeat → `delta` → `complete` hoặc `error`), hội thoại, tin nhắn, tra Điều, health | [public-api-specification.md](public-api-specification.md), [openapi.json](openapi.json) |
| Hội thoại và idempotency | Mỗi lượt có `clientRequestId` UUIDv4; gửi lại cùng ID trả kết quả đã lưu, không gọi lại AI; một lượt pending mỗi hội thoại; lượt treo được chuyển `PROCESSING_INTERRUPTED` (NFR-10/11) | [conversation-design.md](conversation-design.md) |
| Persistence | PostgreSQL 4 bảng: `chat_conversations`, `chat_messages`, `chat_citations`, `chat_receipts`; snapshot citation lưu cùng câu trả lời | [persistence-design.md](persistence-design.md) |
| Ranh giới AI | `HttpAiClient` duy nhất, không retry; kiểm schema và quan hệ citation; đổi mã nội bộ sang mã public (ARCHITECTURE §7.1); không biến lỗi kỹ thuật thành `insufficient_context` (BIZ-02) | [rag-integration-specification.md](rag-integration-specification.md) |
| Frontend | React 18 + TypeScript + Vite + Tailwind 4; Chat Panel, dừng nhận, thử lại theo `retryable`, Document Viewer tô Khoản/Điểm, phạm vi dữ liệu, nhãn dữ liệu mẫu khi chạy mock | [frontend-design.md](frontend-design.md) |
| Triển khai | Docker Compose 4 service, chỉ mở cổng web trên localhost, key LLM chỉ cấp cho AI | [deployment-guide.md](deployment-guide.md) |

Kiểm thử tự động chạy trong CI cho mỗi PR (`.github/workflows/verify.yml`): `mvnw test` (Java 25), `npm test` +
`npm run build` (Node 22), harness 4 cổng và test Python của Team 3, gồm kiểm tĩnh cấu hình triển khai
(`team3_fullstack/tests/test_deploy_config.py`).

## 7. Đánh giá G5 (VLRA-81)

Cổng G5 ([REQUIREMENTS §6](../REQUIREMENTS.md)): Recall@5 ≥ 85%, citation correctness ≥ 90%, điểm câu trả lời
target ≥ baseline trên test set độc lập, có báo cáo tái lập. Test Set: `team1_data/golden/test_set_v1.json`,
77 câu (62 `answered`, 15 `insufficient_context`), SHA-256
`2d4b1f4db19e0c798518b4145f2a3f41d31676d2ddd1d1350fb69bd0b06de0a5`.
B0 = BM25-only, không rerank; T0 = Hybrid + BGE Rerank; cùng prompt, model `gemini-3.1-flash-lite`,
temperature 0, context 5 chunk / 9.000 ký tự.

| Tiêu chí G5 | Ngưỡng | Kết quả | Nguồn | Đánh giá |
| --- | --- | --- | --- | --- |
| Recall@5 (NFR-01) | ≥ 85% | Hybrid: 100% chuẩn hóa, 92,74% strict | Team 1, `evaluation/retrieval/runs/vlra77/` | Đạt |
| Citation correctness (NFR-02) | ≥ 90% | B0 100,00% (120/120), T0 100,00% (132/132) | [g5_b0_vs_t0_report.md](../team2_rag/g5_b0_vs_t0_report.md) | Đạt |
| Điểm chấm mù (NFR-03) | T0 ≥ B0 | T0 9,04/10, B0 8,80/10 (40 câu, 2 giám khảo, 5 tiêu chí) | [g5_blind_evaluation_report.md](../team2_rag/g5_blind_evaluation_report.md) | Đạt |
| Báo cáo tái lập | Có raw results | `raw_results` trong `g5_b0_vs_t0_report.json`, phiếu chấm CSV, khóa giải mã | `docs/team2_rag/g5_*` | Đạt |

Chỉ số bổ sung (nguồn: [g5_final_report_team2_section.md](../team2_rag/g5_final_report_team2_section.md)):

| Chỉ số | B0 | T0 |
| --- | ---: | ---: |
| `answered` / `insufficient_context` / `error` | 60 / 16 / 1 | 61 / 15 / 1 |
| Citation coverage | 99,17% | 100,00% |
| Hallucination theo câu (ước lượng từ vựng) | 1,67% | 0,00% |
| Precision / Recall của từ chối | 87,50% / 93,33% | 93,33% / 93,33% |
| Lùi về Hybrid do rerank lỗi/quá hạn | 0 | 3 |

Lỗi dịch vụ được đếm riêng: B0 một `CITATION_INVALID` (`test_045`), T0 một `LLM_TIMEOUT` (`test_009`). Độ đồng
thuận hai giám khảo: chênh lệch tuyệt đối trung bình 0,088 điểm, Spearman ρ = 0,9994.

**Kết luận VLRA-81:** chấp nhận nghiệm thu kỹ thuật có giới hạn cho demo, **không** xác nhận chất lượng pháp lý:

- Test Set mang `review_status="draft_needs_legal_review"`, chưa được người có chuyên môn thẩm định.
- Hallucination 0,00% của T0 là ước lượng từ vựng (`team2_rag/verification/rubric.py`), không chứng minh không có
  sai lệch ngữ nghĩa; citation hợp lệ không thay thế rà soát pháp lý.
- B0/T0 đổi cả Retrieval lẫn Rerank nên chưa tách được đóng góp riêng của BGE; 3 câu T0 thực chất chạy Hybrid.
- Hệ thống triển khai demo chạy **BM25-only** (B0) vì Hybrid + BGE cần GPU và index snapshot; điểm của T0 không
  áp dụng nguyên cho bản demo.
- **G5 đo trên corpus chính 8 văn bản (2.576 chunk)**, trước khi corpus gộp 1.008 văn bản
  được dùng (06/12/2026). Team 1 đã chạy lại Retrieval trên corpus gộp (không tụt), nhưng đánh giá end-to-end B0/T0
  chưa chạy lại. Một số câu `insufficient_context` của Test Set có thể nay có căn cứ: ví dụ `test_063` (`out_of_domain`,
  sáng chế) thuộc Luật Sở hữu trí tuệ 50/2005, văn bản đã có trong corpus mở rộng; số liệu từ chối (Precision/Recall) ở trên
  vì vậy chỉ đúng với corpus cũ.

## 8. Hiệu năng và vận hành (NFR-06..09)

| Yêu cầu | Bằng chứng | Phạm vi kết luận |
| --- | --- | --- |
| NFR-06 Retrieval p95 ≤ 1 s | Hybrid p95 148,58 ms (Team 1, VLRA-77) | Đo Retrieval riêng, sau warm-up |
| NFR-07 E2E p95 ≤ 45 s | Team 2: 50 câu qua `RAGPipeline.query`, p95 19,330 s (BM25-only). Team 3 (VLRA-80): 50 câu, 5 người dùng đồng thời qua UI → Java → Python → Gemini, lượt R09 49/50 hoàn tất, p95 API 27,986 s, 1 lỗi output | Đạt trên BM25-only. Báo cáo tải của Team 3 ghi "chưa chốt nghiệm thu" và đang nằm trên nhánh `feature/team3/tuan`, chưa merge; nhóm đã chấp nhận có giới hạn do hạn mức Gemini free trial |
| NFR-08 Chuỗi timeout | 45 s < 50 s < 60 s; pipeline truyền thời gian còn lại xuống LLM | Kiểm bằng test Team 2 và cấu hình Java/Frontend |
| NFR-09 Viewer | Endpoint AI: warm p95 6,751 ms; Java giới hạn 10 s (`app.rag.article-timeout-ms`), Frontend 15 s | Đo endpoint AI bằng TestClient; luồng qua UI được kiểm chức năng, chưa có số đo p95 qua Java |

Nguồn: [final_report_ai_rag.md](../team2_rag/final_report_ai_rag.md) mục NFR, `docs/team3_fullstack/nfr07-concurrency-review.md`
trên nhánh `feature/team3/tuan`.

## 9. Triển khai (VLRA-84)

Một lệnh `docker compose up -d --build` dựng `db`, `ai`, `backend`, `web` với healthcheck và thứ tự sẵn sàng; chỉ
cổng web `127.0.0.1:8088` được mở; `.env` (key LLM) chỉ truyền cho `ai`; volume `pgdata` giữ hội thoại. Chế độ mock
(`docker-compose.mock.yml`) dùng HTTP mock của Team 2 để kiểm đóng gói khi không có key, có nhãn "Dữ liệu thử
nghiệm". Hướng dẫn: [deployment-guide.md](deployment-guide.md); kiểm tra sống:
`team3_fullstack/deploy/check_stack.py`; kịch bản demo: [demo-script.md](demo-script.md).

Kết quả chạy thật của từng tiêu chí AC-01..06 được ghi trong `team3_fullstack/docs_3/week12/tasks.md`; báo cáo
này không tự đánh dấu đạt khi chưa có lượt chạy trên môi trường sạch. Lượt chạy đó (01/12/2026) dùng corpus
chính 8 văn bản; với corpus gộp, AI cần khoảng 4 phút để dựng index BM25 khi khởi động và cần chạy lại
`check_stack.py` để xác nhận.

## 10. Giới hạn và hướng phát triển

- **Chất lượng pháp lý:** cần chuyên gia thẩm định Test Set và câu trả lời trước khi dùng ngoài phạm vi học thuật.
- **Đo riêng BGE:** giữ nguyên Retrieval để đo tác động của Rerank; cải thiện chọn context cho câu nhiều ý và giảm
  từ chối nhầm (các ca trong [g5_error_analysis.md](../team2_rag/g5_error_analysis.md)).
- **Hiệu năng hệ thống:** đo p95 Viewer qua Java/UI, đo Hybrid + BGE end-to-end, chạy lại bài tải 50/5 sau khi ổn
  định hạn mức provider.
- **Hạ tầng:** đóng gói Hybrid (Qdrant, index snapshot, model cache) và GPU; HTTPS, xác thực, giới hạn tần suất
  theo người dùng, quan sát tập trung (log theo `X-Request-ID`).
- **Dữ liệu:** corpus mở rộng 1.000 văn bản đã vào index (06/12/2026, corpus gộp `data/corpus/processed/`); còn phải mở tay kiểm `source_url` dựng theo mẫu
  của các văn bản này (vbpl.vn chặn truy cập tự động) và rà hiệu lực cấp Điều/Khoản.
- **Link nguồn:** Chạy `scripts/check_source_urls.py` định kỳ và sau mỗi lần
  cập nhật corpus. Mở thủ công các link được báo `unverified` và xác minh
  đúng số hiệu văn bản trước khi thay link hỏng của VBHN 7566/VBHN-BKHĐT.
- **Mở rộng phạm vi:** Bổ sung Bộ luật Lao động cùng các văn bản hướng dẫn.
  Kiểm tra nguồn và hiệu lực trước khi lập chỉ mục, đồng thời bổ sung bộ câu
  hỏi đánh giá riêng cho lĩnh vực lao động.
## 11. Nguồn

| Nội dung | File |
| --- | --- |
| Yêu cầu, kiến trúc, quyết định | `docs/REQUIREMENTS.md`, `docs/ARCHITECTURE.md`, `docs/decisions/` |
| Data & Retrieval | `team1_data/docs_1/week12/tasks.md`, `docs/team1_data/README.md`, `evaluation/retrieval/runs/vlra77/`, `evaluation/retrieval/runs/vlra82/` |
| AI & RAG, G5 | `docs/team2_rag/final_report_ai_rag.md`, `g5_final_report_team2_section.md`, `g5_b0_vs_t0_report.{md,json}`, `g5_blind_evaluation_report.md`, `g5_error_analysis.md` |
| Fullstack và triển khai | `docs/team3_fullstack/`, `docker-compose.yml`, `team3_fullstack/deploy/` |
