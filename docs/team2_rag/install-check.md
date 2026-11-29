# Kiểm tra cài đặt và chạy AI Service (VLRA-T2-46, VLRA-T2-48)

Ngày 25/11/2026, nhánh `feature/team2-week12-delivery` (gốc `develop` `1c6c890`). Máy: macOS (Apple Silicon), Python 3.12.15, không GPU.

## 1. Cài trong venv sạch (T2-46)

```bash
python3.12 -m venv /tmp/venv-clean
/tmp/venv-clean/bin/pip install --upgrade pip
/tmp/venv-clean/bin/pip install -r team2_rag/requirements.txt
/tmp/venv-clean/bin/pip install -e .
```

| Bước | Kết quả |
| :--- | :--- |
| Cài `team2_rag/requirements.txt` (21 gói khóa phiên bản) | Thành công |
| `pip install -e .` | Thành công (setuptools in cảnh báo về cách build editable, không ảnh hưởng) |
| `python -m team2_rag --scenario answered` (mock CLI) | Trả JSON `status=answered` kèm citation mẫu |
| `python -m pytest team2_rag/tests -q` | 368 passed |

Chưa kiểm: Linux/container (Team 3 kiểm trong VLRA-84), extras `.[dense,reranker]` (cần GPU, chưa khóa phiên bản).

## 2. Live server BM25-only (T2-48)

```bash
RAG_BM25_ONLY=true .venv/bin/python -m uvicorn team2_rag.api:create_app --factory --host 127.0.0.1 --port 8001 --workers 1
curl http://127.0.0.1:8001/internal/v1/ready
curl -H 'Content-Type: application/json' -H 'X-Request-ID: w12-smoke-2' \
  -d '{"question":"Công ty TNHH một thành viên có được phát hành cổ phần không?","history":[]}' \
  http://127.0.0.1:8001/internal/v1/query
```

| Kiểm tra | Kết quả |
| :--- | :--- |
| Khởi động tới `/internal/v1/ready` = 200 | 9 giây |
| `/internal/v1/health` | 200 |
| Câu hỏi mẫu, lần 1 | `LLM_UNAVAILABLE`: Gemini trả HTTP 503 cả 4 lần thử (2 lần model chính, 2 lần model dự phòng), 16,5 giây |
| Câu hỏi mẫu, lần 2 (sau 1 phút) | `answered`, 2 citation, 24,7 giây; 3 lần đầu vẫn 503, lần cuối thành công |

Nối dây Retrieval → Context Builder → LLM → kiểm citation hoạt động. Gemini bản miễn phí hay trả 503 khi quá tải; log `llm_http ... status=503` ghi đúng từng lần thử.

Chưa kiểm: chế độ Hybrid + Rerank (chờ index snapshot của Team 1, VLRA-82, và máy có GPU).

## 3. Kiểm lại gói bàn giao và API demo (29/11/2026)

- macOS Apple Silicon, Python 3.12, venv mới. Cài `requirements.txt` đã khóa, cài module, `pip check` và bốn cổng Harness đều đạt.
- CI chạy môi trường Linux. Test `tests/test_team2_container.py` build Dockerfile từ file khóa, chạy `pip check`, gọi mock query và tra đúng Điều trong container. Lượt CI của commit `e9bd9f3` ghi 631 test đạt, 6 bỏ qua và 4.099 subtest đạt. Java và React đều qua CI. [Kết quả CI](https://github.com/Banh-Van-Hiep/vietnamese-legal-rag/actions/runs/46281321047)
- Cấu hình live dùng BM25-only, Gemini, Java JDK 25 và PostgreSQL 16 trên máy cục bộ. Dùng câu hỏi bên trên cho lượt thử.

| Điểm kiểm | Kết quả |
| --- | --- |
| AI Service trực tiếp | `/ready` HTTP 200. `/query` trả `answered`, 2 citation trong 11,575 giây. Tra Điều theo citation đúng ID, HTTP 200 trong 14 ms. |
| Java gọi AI thật | API chat nhận `meta → delta → complete`, trạng thái `answered`, 2 citation trong 3,443 giây. |
| Gửi lại cùng mã yêu cầu | Nhận lại nguyên kết quả đã lưu trong 52 ms. |
| Java mở Điều từ citation | API công khai trả đúng mã Điều, có nội dung trong 26 ms. |

Các thời gian trên đo một lượt thử cho mỗi bước. T2-52 chọn BM25-only để demo hỏi đáp và mở Điều.
Phần minh họa reranker dùng [kết quả G5 đã lưu](demo_rerank_script.md).

## 4. Kiểm giao diện và bộ cài Hybrid (30/11/2026)

Chạy React, Java, PostgreSQL và AI Service BM25-only từ source trên macOS. Kiểm bằng Chromium headless.

| Điểm kiểm | Kết quả |
| --- | --- |
| Gửi câu thiếu dữ kiện trên web | “Công ty đó phải làm gì?” hiện yêu cầu nêu rõ đối tượng. Java lưu `insufficient_context`, 0 citation. |
| Mở lại câu trả lời live | Hội thoại đã lưu hiển thị đủ 2 citation của câu trả lời Gemini từ mục 3. |
| Bấm citation | Article Viewer mở đúng Điều 74, Luật 59/2020/QH14, có nguyên văn và tô sáng phần trích. Từ lúc bấm đến lúc nội dung hiện là 888 ms trong lượt thử. |
| Gửi mới qua web với Gemini | Với DB demo mới, gửi “Luật Doanh nghiệp quy định về những vấn đề gì?”. Web hiển thị câu trả lời và 5 citation sau 7,411 giây. Bấm citation đầu mở đúng Điều 4, có nguyên văn và tô sáng, sau 61 ms. Ba lượt dùng câu mẫu ở mục 2 gặp 504 tại bước gọi Gemini. |
| Bộ cài Hybrid | Cài `requirements-gpu.txt` trên macOS Apple Silicon, Python 3.12.15 trong venv riêng. `uv pip check` đạt. Torch 2.11.0, Transformers 4.57.6, Sentence Transformers 5.7.0. |
| Phân giải bộ khóa CUDA | `uv pip install --dry-run` cho Linux x86_64, Python 3.12 phân giải được 109 gói. |

## 5. Kiểm Hybrid + BGE với index dựng lại (30/11/2026)

Từ manifest Team 1, dựng lại toàn bộ 2.576 đoạn trên macOS bằng embedding
`AITeamVN/Vietnamese_Embedding@dea33aa` với MPS FP16. Hash corpus và hash danh sách chunk ID đều
khớp manifest. Lưu index với tên riêng `2026-11-27-01-rebuilt-macos-fp16`.

Khởi động FastAPI từ venv Hybrid. Dùng BGE `BAAI/bge-reranker-v2-m3@953dc6f` trên CPU với
`RAG_RERANK=true`, `RAG_STRICT_RERANK=true`, `RAG_RERANK_TRUNCATE=true` và timeout rerank 12 giây.
Truy xuất Hybrid dùng top 10, trọng số BM25/Dense 0,5/1. Dùng `python -m team2_rag.smoke_check`
với câu mẫu ở mục 2.

| Điểm kiểm | Kết quả |
| --- | --- |
| `/internal/v1/ready` | HTTP 200, embedding và BGE đã nạp. |
| Hybrid → BGE → Gemini thật | `answered`, 2 citation sau 12,933 giây. Lượt Gemini đầu trả 503, lần thử lại trả 200 với model `gemini-3.1-flash-lite`. BGE chạy ở chế độ nghiêm ngặt, không lùi về thứ hạng Hybrid. |
| Tra Điều từ citation đầu tiên | Khớp ID Điều, HTTP 200 sau 12 ms. |

Kết quả trên kiểm một lượt chạy với index dựng lại trên macOS. Nghiệm thu trên snapshot gốc và CUDA
cần bản nén do Team 1 phát hành. Compose chung chờ Team 3.
