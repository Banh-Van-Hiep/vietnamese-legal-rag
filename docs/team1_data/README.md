# Team 1 — Data & Retrieval

## Responsibilities

- Legal data and data cleaning; chunking and metadata.
- BM25, Dense Retrieval, embedding và Qdrant.
- Hybrid Retrieval, Reciprocal Rank Fusion (RRF) và Retrieval Evaluation.

Hybrid Retrieval và RRF thuộc Team 1, không thuộc Team 2. Team 1 cung cấp dữ liệu và retriever theo hợp đồng `contracts/v0.1/`; Team 2 điều phối RAG/LLM, Team 3 tích hợp ứng dụng.

## 1. Phạm vi dữ liệu và cấu hình

Corpus chính thuộc lĩnh vực doanh nghiệp, gồm 8 văn bản và 2.576 chunk cấp Khoản tại `data/doanh-nghiep/processed/chunks.jsonl`. Article Store tại `data/doanh-nghiep/processed/articles.jsonl` phục vụ tra cứu toàn văn Điều. Corpus mở rộng 1.000 văn bản chưa được đưa vào index chính.

Cấu hình [`retrieval_v2.json`](../../team1_data/retrieval/retrieval_v2.json): BM25 Lucene (`k1=1.2`, `b=0.75`, Underthesea), Dense cosine với `AITeamVN/Vietnamese_Embedding` revision `dea33aa1ab339f38d66ae0a40e6c40e0a9249568`, Hybrid RRF `k=60`, trọng số BM25:Dense = `0.5:1`. Bộ lọc nhận `con_hieu_luc` và `het_hieu_luc_mot_phan`; đây là metadata cấp văn bản, không thay thế rà soát hiệu lực cấp Điều/Khoản.

## 2. Cài đặt

Chạy từ gốc repository. Ví dụ PowerShell trên Windows; khuyến nghị Python 3.12 (môi trường bàn giao của Team 2). Nếu đã có venv tương thích, sử dụng lại thay vì tạo mới.

```powershell
py -3.12 -m venv .venv
.venv\Scripts\python.exe -m pip install -e ".[test,api,retrieval]"
.venv\Scripts\python.exe -m pip check
```

Để dùng Hybrid, cài thêm Dense trong môi trường tương thích:

```powershell
.venv\Scripts\python.exe -m pip install -e ".[test,api,retrieval,dense]"
```

Để chạy AI Service thật (có LLM), làm theo [README Team 2](../../team2_rag/README.md) và các file requirements của Team 2. Không đưa API key vào Git, log hay tài liệu. Demo Retrieval độc lập dưới đây không cần API key.

## 3. Cách 1 — BM25-only (mặc định demo Team 3)

BM25 dựng index trong RAM từ corpus khi khởi động, không cần Qdrant, snapshot hay model embedding. Thử độc lập Top-5:

```powershell
.venv\Scripts\python.exe -c "from team1_data.retrieval import BM25Retriever; r=BM25Retriever.from_jsonl('data/doanh-nghiep/processed/chunks.jsonl'); print(r.retrieve('Thời hạn góp vốn khi thành lập công ty là bao lâu?', top_k=5))"
```

Tích hợp Team 2: sau khi cài phụ thuộc AI Service và thiết lập `.env` theo `configs/team2-api.env.example` (provider, model và key tương ứng), đặt biến môi trường trong PowerShell:

```powershell
$env:RAG_BM25_ONLY = 'true'
$env:RAG_CHUNKS = 'data/doanh-nghiep/processed/chunks.jsonl'
.venv\Scripts\python.exe -m uvicorn team2_rag.api:create_app --factory --host 127.0.0.1 --port 8001 --workers 1
```

BM25-only bỏ Dense và reranker. Việc sinh câu trả lời và từ chối thuộc pipeline Team 2, không phải chức năng riêng của BM25.

## 4. Cách 2 — Hybrid từ index snapshot

Snapshot `2026-12-04-01` chứa BM25, Dense và Qdrant local (11 file, 43.949.457 byte). Manifest: [`2026-12-04-01.json`](../../team1_data/retrieval/index_snapshots/2026-12-04-01.json). Các index nằm ngoài Git. Tải bản nén `index-snapshot-2026-12-04-01.tar.gz` từ GitHub Release tag `index-2026-12-04-01`: https://github.com/velvetforest/vietnamese-legal-rag/releases/download/index-2026-12-04-01/index-snapshot-2026-12-04-01.tar.gz. Snapshot này thay `2026-11-27-01` vì Qdrant lưu `source_url` trong payload; bản cũ còn link vbpl.vn kiểu cũ của Luật 59/2020 (mở ra trang chủ) và link thuvienphapluat.vn của NĐ 288/2026. Không commit bản nén hoặc dữ liệu index vào Git.

Đặt bản nén ở gốc repo, kiểm tra SHA-256:

```powershell
Get-FileHash index-snapshot-2026-12-04-01.tar.gz -Algorithm SHA256
```

Hash bản nén: `f3a081a49fd8a3f9829837ffd4f799901fbab62c9cf5828a7a1058b337cbbb0f`. Chỉ giải nén khi hash khớp, tránh ghi đè index đang sử dụng.

```powershell
tar -xzf index-snapshot-2026-12-04-01.tar.gz
.venv\Scripts\python.exe scripts/index_snapshot_manifest.py check team1_data/retrieval/index_snapshots/2026-12-04-01.json
```

Mong đợi `[OK] snapshot matches manifest`. Nếu báo `corpus changed`, kiểm tra phiên bản corpus và LF/CRLF trên Windows; không tự sửa hash trong manifest để bỏ qua lỗi. Trường hợp thành viên B gặp trên Windows: corpus có 2.576 CRLF, hash của bản LF khớp manifest. Có thể chuẩn hóa bản làm việc sau khi xác nhận hash LF khớp:

```powershell
@'
import hashlib, json
from pathlib import Path
m = json.loads(Path("team1_data/retrieval/index_snapshots/2026-12-04-01.json").read_text(encoding="utf-8"))
p = Path(m["corpus"]["path"])
lf = p.read_bytes().replace(b"\r\n", b"\n")
assert hashlib.sha256(lf).hexdigest() == m["corpus"]["sha256"]
p.write_bytes(lf)
'@ | .venv\Scripts\python.exe -
.venv\Scripts\python.exe scripts/index_snapshot_manifest.py check team1_data/retrieval/index_snapshots/2026-12-04-01.json
```

Không commit thay đổi corpus chỉ do xuống dòng. Nếu hash sau chuẩn hóa vẫn không khớp, kiểm tra phiên bản dữ liệu với A.

Kiểm nhanh từng nhánh (BM25/Dense), dùng đúng model revision:

```powershell
.venv\Scripts\python.exe -m team1_data.retrieval query "Thời hạn góp vốn khi thành lập công ty là bao lâu?" --index data/index/bm25/2026-12-04-01 --top-k 5
.venv\Scripts\python.exe -m team1_data.retrieval dense-query "Thời hạn góp vốn khi thành lập công ty là bao lâu?" --index data/index/dense/2026-12-04-01 --qdrant-path data/qdrant_storage/2026-12-04-01 --revision dea33aa1ab339f38d66ae0a40e6c40e0a9249568 --top-k 5
```

Chạy Hybrid trong AI Service (đã cài phụ thuộc và cấu hình LLM của Team 2):

```powershell
$env:RAG_BM25_ONLY = 'false'
$env:RAG_BM25_INDEX = 'data/index/bm25/2026-12-04-01'
$env:RAG_DENSE_INDEX = 'data/index/dense/2026-12-04-01'
$env:RAG_QDRANT_PATH = 'data/qdrant_storage/2026-12-04-01'
$env:RAG_CHUNKS = 'data/doanh-nghiep/processed/chunks.jsonl'
$env:RAG_BM25_WEIGHT = '0.5'
$env:RAG_DENSE_WEIGHT = '1.0'
$env:RAG_RERANK = 'false'
$env:HF_HOME = Join-Path $HOME '.cache\huggingface'
.venv\Scripts\python.exe -m uvicorn team2_rag.api:create_app --factory --host 127.0.0.1 --port 8001 --workers 1
```

Dừng service BM25-only trước khi dùng cùng cổng 8001. Hai index phải cùng phiên bản và tập `chunk_ids`. Qdrant local chỉ cho một tiến trình mở thư mục tại một thời điểm, cần quyền ghi; không chạy đồng thời nhiều service trên cùng storage. Lần đầu có thể tải model khoảng 2 GB; thiết lập cache phù hợp môi trường. Dense của runtime Team 2 hiện chạy CPU. Docker và API xem [hướng dẫn bàn giao AI Service](../team2_rag/ai-service-handoff.md).

Kiểm tra service từ terminal khác:

```powershell
Invoke-RestMethod http://127.0.0.1:8001/internal/v1/ready
.venv\Scripts\python.exe -m team2_rag.smoke_check --base-url http://127.0.0.1:8001 --out .local/team2-smoke.json
```

Smoke check live gọi LLM; chỉ chạy khi có cấu hình provider hợp lệ. Readiness không chứng minh chất lượng câu trả lời.

### Dựng lại index

Khi cần dựng index mới để thử nghiệm, dùng lệnh tại [week12/tasks.md, mục 3.1](../../team1_data/docs_1/week12/tasks.md) hoặc trường `build` trong manifest. Sử dụng thư mục/phiên bản mới để tránh ghi đè snapshot bàn giao. Index dựng lại có thể khác hash bản gốc, không coi là snapshot đã xác minh của A.

## 5. Kiểm thử và đánh giá

```powershell
.venv\Scripts\python.exe -m pytest tests/test_bm25_retrieval.py tests/test_dense_retrieval.py tests/test_hybrid_retrieval.py tests/test_index_snapshot_manifest.py tests/test_test_set_v1.py -q
.venv\Scripts\python.exe scripts/harness_verify.py
```

Trước khi mở PR vào develop, chạy đủ 4 cổng harness và ghi kết quả thực tế. Không coi test bị skip là đã kiểm chứng chức năng tương ứng.

Kết quả VLRA-77: [summary.md](../../evaluation/retrieval/runs/vlra77/summary.md), [raw results](../../evaluation/retrieval/runs/vlra77/vlra77_raw_results.json) và [báo cáo tuần 11](../../team1_data/docs_1/week11/tasks.md).

| Chỉ số Hybrid | Kết quả VLRA-77 |
|---|---:|
| Recall@5/10/20 (chuẩn hóa theo đơn vị pháp lý) | 1.000 / 1.000 / 1.000 |
| MRR@20 | 0.957 |
| Strict Recall@5 (chunk ID) | 0.9274 |
| p95 Retrieval | 148.58 ms |

Test Set 77 câu, gồm 62 câu có gold được tính Recall/MRR và 15 câu cần từ chối. Toàn bộ đang `draft_needs_legal_review`; câu hỏi soạn từ chính văn bản nên có thể dễ hơn câu thực tế. Số liệu này thuộc cấu hình Hybrid VLRA-77, không phải BM25-only, không phải phép đo end-to-end và không chứng minh khả năng từ chối của LLM.

### Kết quả demo VLRA-82

Thành viên B đã chạy 10 câu BM25-only và Hybrid trực tiếp từ snapshot `2026-11-27-01` trên Windows. Cả hai chế độ trả đủ 50 chunk (5/câu). Recall@5 thô theo nhóm căn cứ tương đương trên 7 câu có gold đều đạt 0.7857; 3 câu refusal không tính Recall. Hybrid cho Top-5 cùng thứ tự với VLRA-77 raw ở cả 10 câu. Đây là kiểm thử Retrieval độc lập, không phải kiểm thử LLM hay toàn hệ thống. Chi tiết tại [week12/tasks.md](../../team1_data/docs_1/week12/tasks.md), [BM25 raw](../../evaluation/retrieval/runs/vlra82/demo_bm25.json), [Hybrid raw](../../evaluation/retrieval/runs/vlra82/demo_hybrid.json).

## 6. Tài liệu thiết kế

| Tài liệu | Nội dung |
|---|---|
| [`legal-data-specification.md`](legal-data-specification.md) | Danh mục văn bản, nguồn, định dạng và registry |
| [`data-processing-flow.md`](data-processing-flow.md) | Pipeline tiền xử lý, làm sạch, chuẩn hóa, validation |
| [`chunk-format-spec.md`](chunk-format-spec.md) | Quy tắc chunk và context header |
| [`metadata-specification.md`](metadata-specification.md) | Metadata, ID, ánh xạ retrieval_output |
| [`schemas/chunk_metadata.schema.json`](schemas/chunk_metadata.schema.json) | Schema chunk |
| [`retrieval-design.md`](retrieval-design.md) | Thiết kế truy hồi, interface và đánh giá |
| [`bm25-proposal.md`](bm25-proposal.md) | BM25 và tokenizer |
| [`dense-retrieval-proposal.md`](dense-retrieval-proposal.md) | Embedding và Qdrant |
| [`hybrid-retrieval-proposal.md`](hybrid-retrieval-proposal.md) | RRF và hợp nhất thứ hạng |

Vấn đề mở cần thống nhất với Team 2/3: bổ sung `document_number`, `issued_date`, `legal_status` trong contract retrieval v0.2; phiên bản image Qdrant nếu triển khai server. Không thay đổi contract trong phần bàn giao này.
