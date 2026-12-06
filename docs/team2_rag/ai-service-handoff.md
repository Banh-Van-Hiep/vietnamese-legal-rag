# Bàn giao AI Service cho Team 3 — VLRA-T2-48 / VLRA-84

Team 2 bàn giao image AI Service. Team 3 ghép image này với Java, PostgreSQL và web.
Cấu hình demo dùng **BM25-only** và Gemini. Kết quả chạy từng môi trường nằm trong [nhật ký cài đặt](install-check.md).

## Image, cài đặt và khởi động

Build từ gốc repo. Image dùng Python 3.12, cài phụ thuộc BM25 theo file khóa và chạy một worker.

```bash
docker build -f team2_rag/Dockerfile -t legal-rag-ai .
docker run --rm --env-file .env -e RAG_BM25_ONLY=true -p 127.0.0.1:8001:8001 legal-rag-ai
```

**Giữ `--workers 1` và một replica**: slot khóa và hàng đợi nằm trong từng process, không chia sẻ giữa
workers/replicas. Tăng số process sẽ tăng số query chạy đồng thời, phá giới hạn chung 1 lượt chạy + 4 lượt chờ.
Không bật reload trong container triển khai.

Với Hybrid + Rerank, dùng `requirements-gpu.txt` và runtime CUDA phù hợp với Torch 2.11.
Image ở trên dùng cho BM25-only. Cách chạy Hybrid trực tiếp và đặt thiết bị nằm trong [README Team 2](../../team2_rag/README.md).

## Biến môi trường

Không đưa secret vào image. Khi chạy local, key chỉ ở `.env` (sao chép từ
`configs/team2-api.env.example`); trong container, cấp qua biến môi trường lúc chạy hoặc mount `.env`
chỉ đọc tại `/app/.env`. Không ghi key vào Dockerfile, tài liệu hay log.

| Biến | Bắt buộc / mặc định bàn giao | Ý nghĩa |
| --- | --- | --- |
| `RAG_BM25_ONLY` | `true` | BM25 + LLM, không Dense/Qdrant/BGE; code tự mặc định `false` nếu bỏ biến. |
| `LLM_PROVIDER` | Bắt buộc chọn, ví dụ `gemini` | Code mặc định `openai`; phải khớp key và model. |
| `LLM_MODEL` | Bắt buộc, không có mặc định | Tên model được cấp cho project. |
| `GEMINI_API_KEY` | Bắt buộc khi chọn `gemini` | Với provider khác dùng `OPENAI_API_KEY` / `QWEN_API_KEY`; Ollama không cần key. |
| `RAG_CHUNKS` | `data/corpus/processed/chunks.jsonl.gz` | Corpus gộp 62.958 chunk (8 văn bản chính + 1.000 văn bản mở rộng); BM25 dựng index trong RAM khi khởi động (khoảng 4 phút trên CPU 4 nhân). |
| `LLM_TIMEOUT_SECONDS` | Tùy chọn, `30.0` | Hạn gọi provider; deadline API vẫn tối đa 45 giây. |
| `LLM_RATE_LIMIT_RPM` | Tùy chọn, `12` | Giới hạn Gemini, tính cả retry; `0` tắt giới hạn. |
| `LLM_ALLOW_FALLBACK` | Tùy chọn, `true` | Cho Gemini dùng model dự phòng; benchmark đặt `false`. |
| `LLM_CONTEXT_WINDOW_TOKENS` | Tùy chọn; bắt buộc với Ollama | Khớp cửa sổ model; nếu bỏ, code dùng ngân sách ký tự xấp xỉ. |
| `RAG_TOP_K`, `RAG_VERIFY_CLAIMS` | Tùy chọn, `10`, `false` | Số kết quả truy xuất và kiểm tra claims. |

Với Hybrid + Rerank, bổ sung:

| Biến | Giá trị / yêu cầu |
| --- | --- |
| `RAG_BM25_ONLY` | `false` |
| `RAG_BM25_INDEX` | Bắt buộc; ví dụ `data/index/bm25/2026-12-06-01`. |
| `RAG_DENSE_INDEX` | Bắt buộc; ví dụ `data/index/dense/2026-12-06-01`. |
| `RAG_QDRANT_PATH` | Đường dẫn Qdrant local có volume ghi được; ưu tiên hơn URL nếu được đặt. |
| `RAG_QDRANT_URL` | Dùng khi không đặt path; mặc định `http://localhost:6333`, đổi sang tên service Qdrant trong mạng container. |
| `RAG_RERANK`, `RAG_RERANK_DEVICE` | `true`, `cuda` khi GPU sẵn sàng; mặc định code là `false`, `cpu`. |
| `RAG_BM25_WEIGHT`, `RAG_DENSE_WEIGHT` | Tùy chọn, mặc định `0.5`, `1.0`. |
| `RAG_RETRIEVAL_TIMEOUT` | Tùy chọn, mặc định `10` giây. |
| `RAG_RERANK_TIMEOUT_SECONDS`, `RAG_STRICT_RERANK` | Tùy chọn, mặc định `4` giây, `false`; lỗi rerank có thể giữ thứ hạng Hybrid. |

Dense embedder hiện cố định CPU; `RAG_RERANK_DEVICE` chỉ áp dụng BGE. Bảng đầy đủ các biến và mặc định:
[README Team 2](../../team2_rag/README.md#cấu-hình). `timeout_seconds=45` và `max_waiting=4` là tham số
factory `create_app`, không có biến môi trường để thay đổi chúng.

## Dữ liệu và volume

| Đường dẫn trong container (với `/app` là gốc) | Chế độ | Quyền / lưu ý |
| --- | --- | --- |
| `/app/data/corpus/processed/chunks.jsonl.gz` | Mọi chế độ live | Chỉ đọc; có thể đổi bằng `RAG_CHUNKS`. |
| `/app/data/corpus/processed/articles.jsonl.gz` | Article Viewer thật | Chỉ đọc; đường dẫn cố định trong `team2_rag/articles.py`, không có biến đổi đường dẫn. |
| `/app/data/index/bm25/2026-12-06-01/` | Hybrid | Chỉ đọc; mount toàn bộ index và `index_manifest.json`, đặt `RAG_BM25_INDEX`. |
| `/app/data/index/dense/2026-12-06-01/` | Hybrid | Chỉ đọc; mount toàn bộ snapshot và `index_manifest.json`, đặt `RAG_DENSE_INDEX`. |
| `/app/data/qdrant_storage/2026-12-06-01/` | Hybrid dùng Qdrant local | Đọc/ghi, volume bền vững, đặt `RAG_QDRANT_PATH`; phải chứa collection khớp Dense manifest. |

Team 1 đã merge [manifest snapshot 2026-11-27-01](../../team1_data/retrieval/index_snapshots/2026-11-27-01.json).
Sau khi giải nén bản gốc vào repo, kiểm tra bằng lệnh sau. Vị trí bản nén do Team 1 hoặc chủ repo bàn giao.

```bash
python scripts/index_snapshot_manifest.py check team1_data/retrieval/index_snapshots/2026-11-27-01.json
```

Nếu cần tự dựng index để thử, dùng trường `build` trong manifest. Các file mới có thể khác hash của bản gốc.
Hai manifest Hybrid phải cùng `index_version` và tập `chunk_ids`, đồng bộ với chunks. Nếu dùng Qdrant server thì dữ liệu volume do service Qdrant quản lý.
Hybrid cần thêm model embedding/BGE và cache; chuẩn bị model/cache trước khi chạy nếu môi trường không có mạng.
Package API hiện đặt `HF_HOME`/`TORCH_HOME` mặc định theo đường dẫn Windows; container Hybrid nên đặt
hai biến này đến cache Linux có quyền ghi (ví dụ `/app/model-cache`, `/app/model-cache/torch`).

Kiểm Hybrid và BGE trên GPU sau khi kiểm hash snapshot. Cài `requirements-gpu.txt` trong venv Python 3.12 riêng
theo README và đặt provider, model, khóa API trong `.env`. Mở AI Service từ gốc repo:

```bash
RAG_BM25_ONLY=false RAG_RERANK=true RAG_RERANK_DEVICE=cuda RAG_STRICT_RERANK=true \
RAG_BM25_INDEX=data/index/bm25/2026-11-27-01 \
RAG_DENSE_INDEX=data/index/dense/2026-11-27-01 \
RAG_QDRANT_PATH=data/qdrant_storage/2026-11-27-01 \
python -m uvicorn team2_rag.api:create_app --factory --host 127.0.0.1 --port 8001 --workers 1
```

Từ terminal thứ hai, chạy `python -m team2_rag.smoke_check --out .local/team2-hybrid-smoke.json`.
Dùng `RAG_STRICT_RERANK=true` khi kiểm để lỗi BGE hiện ra thay vì tự lùi về Hybrid.

## Healthcheck và nối với Java

Healthcheck dùng **`GET /internal/v1/ready`**. Có thể dùng thư viện chuẩn Python trong image slim:

```bash
python -c 'import urllib.request; urllib.request.urlopen("http://127.0.0.1:8001/internal/v1/ready", timeout=5).close()'
```

200 `{"status":"ready"}` nghĩa là pipeline khởi tạo xong; lỗi khởi tạo trả 503 `LLM_UNAVAILABLE`.
`GET /internal/v1/health` chỉ báo process sống. Readiness không kiểm key với provider, Article Store,
hoặc chất lượng câu trả lời; cần thử một câu hỏi và mở Điều luật riêng khi nghiệm thu live.

Phía Java đặt **`RAG_BASE_URL=http://ai-service:8001`** nếu Compose đặt tên service là `ai-service`
(đổi hostname theo Compose thực tế). Java gọi `POST /internal/v1/query` với JSON đúng hai khóa
`question`, `history` và truyền header `X-Request-ID`. Giao diện không gọi trực tiếp dịch vụ nội bộ.

Giữ chuỗi timeout **45 giây (dịch vụ) < 50 giây (Java) < 60 giây (Frontend)**; thời gian chờ hàng đợi
nằm trong 45 giây. Hàng đầy trả 503 `LLM_UNAVAILABLE`, quá hạn trả 504 `LLM_TIMEOUT`; công việc quá hạn
HTTP vẫn giữ slot đến khi kết thúc. Tra cứu Điều luật: Java → dịch vụ tối đa 10 giây, Frontend tối đa 15 giây.
Mã lỗi và mapping Java: [hướng dẫn tích hợp](ui-integration-guide.md).

## Kiểm nhanh sau khi ghép

Chạy `python -m team2_rag.smoke_check` để kiểm readiness, câu hỏi có citation và tra Điều từ citation đó.
Demo BM25-only đã gửi câu qua web với Gemini thật, qua Java và PostgreSQL, rồi bấm citation mở đúng Điều.
Hybrid + BGE đã chạy với index dựng lại, BGE chạy nghiêm ngặt trên CPU. CI kiểm image Linux bằng mock API.
Nghiệm thu snapshot gốc trên CUDA và Compose chung xem [nhật ký kiểm thử](install-check.md).
