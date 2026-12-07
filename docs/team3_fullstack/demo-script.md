# Kịch bản demo end-to-end (VLRA-84)

**Loại:** kịch bản demo Team 3, chạy trên Docker Compose ([hướng dẫn triển khai](deployment-guide.md)).
**Chế độ demo mặc định:** BM25-only + Gemini, qua web → Java → AI → PostgreSQL. Phần so sánh có/không Reranker
dùng kết quả đã lưu của Team 2 ([demo_rerank_script.md](../team2_rag/demo_rerank_script.md)), không gọi lại model.

Câu trả lời trong demo là đầu ra của hệ thống thử nghiệm, không phải tư vấn pháp lý; Test Set vẫn ở trạng thái
`draft_needs_legal_review`.

## 1. Chuẩn bị (trước buổi demo 30 phút)

1. `docker compose up -d --build`, chờ `docker compose ps` báo 4 service healthy.
2. `python team3_fullstack/deploy/check_stack.py` phải báo `ALL PASSED`. Nếu Gemini lỗi hoặc hết hạn mức, chuyển
   sang phương án dự phòng ở mục 4.
3. Mở <http://localhost:8088> trong cửa sổ ẩn danh, phóng to 125%. Mở sẵn một tab
   `docker compose logs -f ai backend` để giải thích khi cần.
4. Gemini giới hạn 12 lượt gọi/phút (`LLM_RATE_LIMIT_RPM=12`) và AI chỉ chạy 1 câu một lúc: hỏi lần lượt,
   chờ câu trước xong rồi mới hỏi câu sau.

## 2. Luồng trình bày (khoảng 10 phút)

| Bước | Thao tác | Điều cần chỉ ra |
| --- | --- | --- |
| 1 | Màn hình chào | Ô "Phạm vi dữ liệu": chỉ pháp luật doanh nghiệp, chế độ "Dữ liệu thật của bản phát hành" |
| 2 | Hỏi `test_020`: *Cuộc họp Hội đồng thành viên của công ty trách nhiệm hữu hạn một thành viên do tổ chức làm chủ sở hữu được tiến hành khi có bao nhiêu thành viên dự họp?* | Trạng thái chờ, rồi câu trả lời có marker `[1]`, `[2]`; danh sách "Căn cứ pháp lý" |
| 3 | Bấm marker đầu tiên | Document Viewer mở nguyên văn Điều, tô Khoản/Điểm được trích; link "Nguồn chính thức" |
| 4 | Hỏi tiếp trong cùng hội thoại `test_048`: *Giám đốc công ty trách nhiệm hữu hạn một thành viên phải đáp ứng tiêu chuẩn gì và có những quyền, nghĩa vụ nào?* | Câu hỏi nhiều ý, nhiều căn cứ; lịch sử hội thoại được gửi kèm (tối đa 5 cặp) |
| 5 | Hỏi *Thủ tục ly hôn đơn phương tại tòa án gồm những bước nào?* | Không có trong corpus → câu trả lời dạng tin nhắn thường nói chưa đủ căn cứ, không có trích dẫn, khác hẳn thông báo lỗi (khung đỏ) |
| 6 | Hỏi *Công ty đó có được giảm vốn không?* (câu tham chiếu mơ hồ) | Hệ thống hỏi lại cần nêu rõ đối tượng thay vì đoán |
| 7 | Tải lại trang (F5) ở URL `/c/<id>` | Hội thoại vẫn còn: lưu trong PostgreSQL, Nginx trả SPA cho mọi route |
| 8 | (Tùy chọn) `docker compose stop ai`, hỏi một câu, rồi `docker compose start ai` | Lỗi "Dịch vụ tạm thời không sẵn sàng" có nút thử lại; lỗi kỹ thuật không bị biến thành "Chưa đủ căn cứ" |
| 9 | So sánh có/không Reranker | Chuyển sang [demo_rerank_script.md](../team2_rag/demo_rerank_script.md): `test_062` (T0 tốt hơn), `test_052` (T0 kém hơn) |

Câu dự phòng nếu một câu trả lời quá lâu hoặc lỗi: `test_001`, `test_030` (single_clause), `test_056`
(multi_clause). Không dùng câu `out_of_domain` của Test Set (như `test_063` về sáng chế) làm ví dụ "ngoài phạm vi" mà chưa
thử trước: từ 06/12/2026 corpus có thêm 1.000 văn bản mở rộng (gồm Luật Sở hữu trí tuệ, Bộ luật Lao động),
nên một số câu từng ngoài phạm vi nay có căn cứ. Danh sách 10 câu demo và kết quả truy hồi top-5 của Team 1:
`team1_data/docs_1/week12/tasks.md` mục 6.1 B3, file `evaluation/retrieval/runs/vlra82/`.

## 3. Lời dẫn gợi ý

- Mở đầu: "Hệ thống trả lời câu hỏi Luật Doanh nghiệp, mỗi nhận định phải có trích dẫn tới đúng Điều/Khoản trong
  corpus 1.008 văn bản (62.958 đoạn: 8 văn bản chính và 1.000 văn bản mở rộng). Không đủ căn cứ thì từ chối, không đoán."
- Khi mở Viewer: "Trích dẫn trỏ tới nguyên văn trong Article Store, không phải văn bản do mô hình viết lại."
- Khi nói về chất lượng: dùng số liệu G5 kèm giới hạn trong [Final Project Report](final-project-report.md#7-đánh-giá-g5-vlra-81),
  không nói "chính xác 100%".

## 4. Phương án dự phòng

| Tình huống | Xử lý |
| --- | --- |
| Gemini lỗi/hết hạn mức | Chờ 1 phút rồi hỏi lại (có nút thử lại). Nếu vẫn lỗi: chạy mock (`docker compose -f docker-compose.yml -f docker-compose.mock.yml up -d --build`), **nói rõ đây là dữ liệu mẫu** (giao diện có nhãn "Dữ liệu thử nghiệm"), chỉ dùng để minh họa luồng và Viewer |
| Máy demo không có mạng | Không chạy được live (cần gọi Gemini). Dùng mock như trên; build image trước khi mất mạng |
| Docker không chạy | Chạy từng phần theo README của Team 2/Team 3 (Python `uvicorn`, Java `mvnw spring-boot:run` profile `rag`, `npm run dev`) |
