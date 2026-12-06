# Team 1 — Data & Retrieval

## Responsibilities

- Legal data and data cleaning; chunking and metadata.
- BM25, Dense Retrieval, embedding và Qdrant.
- Hybrid Retrieval, Reciprocal Rank Fusion (RRF) và Retrieval Evaluation.

Hybrid Retrieval và RRF thuộc Team 1, không thuộc Team 2. Team 1 cung cấp dữ liệu và retriever theo hợp đồng `contracts/v0.1/`; Team 2 điều phối RAG/LLM, Team 3 tích hợp ứng dụng.

## 1. Phạm vi dữ liệu và cấu hình

Hệ thống dùng **corpus gộp** `data/corpus/processed/chunks.jsonl.gz`: 1.008 văn bản, 62.958 chunk cấp Khoản, gồm corpus chính (8 văn bản, 2.576 chunk, `data/doanh-nghiep/`) và corpus mở rộng (1.000 văn bản, 60.382 chunk, `data/doanh-nghiep-mo-rong/`). Article Store gộp `data/corpus/processed/articles.jsonl.gz` có 18.669 Điều cho Viewer. Đây là mặc định của `RAG_CHUNKS`, BM25, Dense, đánh giá và image AI.

Sửa corpus chính hoặc corpus mở rộng thì chạy lại `python scripts/build_combined_corpus.py --write` (kiểm bằng `--check`), rồi dựng snapshot index mới. `source_url` của 1.000 văn bản mở rộng được dựng theo mẫu vbpl.vn và chưa mở kiểm được (vbpl.vn chặn truy cập tự động).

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

BM25 dựng index trong RAM từ corpus khi khởi động (khoảng 4 phút cho 62.958 chunk trên CPU 4 nhân), không cần Qdrant, snapshot hay model embedding. Thử độc lập Top-5:

```powershell
.venv\Scripts\python.exe -c "from team1_data.retrieval import BM25Retriever; r=BM25Retriever.from_jsonl('data/corpus/processed/chunks.jsonl.gz'); print(r.retrieve('Thời hạn góp vốn khi thành lập công ty là bao lâu?', top_k=5))"
```

Tích hợp Team 2: sau khi cài phụ thuộc AI Service và thiết lập `.env` theo `configs/team2-api.env.example` (provider, model và key tương ứng), đặt biến môi trường trong PowerShell:

```powershell
$env:RAG_BM25_ONLY = 'true'
$env:RAG_CHUNKS = 'data/corpus/processed/chunks.jsonl.gz'
.venv\Scripts\python.exe -m uvicorn team2_rag.api:create_app --factory --host 127.0.0.1 --port 8001 --workers 1
```

BM25-only bỏ Dense và reranker. Việc sinh câu trả lời và từ chối thuộc pipeline Team 2, không phải chức năng riêng của BM25.

## 4. Cách 2 — Hybrid từ index snapshot

Snapshot `2026-12-06-02` dựng trên corpus gộp (62.958 chunk; index 59.516 chunk, bỏ 3.442 chunk của 63 văn bản `het_hieu_luc` theo bộ lọc `legal_status`) chứa BM25, Dense và Qdrant local (11 file, 1.033.062.059 byte). Manifest: [`2026-12-06-02.json`](../../team1_data/retrieval/index_snapshots/2026-12-06-02.json). Bản nén `index-snapshot-2026-12-06-02.tar.gz` 553 MB, sha256 `30e797905e5ea0cc0ac19074985d9b1e4f2da0a30607a88fcf85998d1ba4b5b0`, tải từ GitHub Release tag `index-2026-12-06-02` của fork velvetforest: https://github.com/velvetforest/vietnamese-legal-rag/releases/download/index-2026-12-06-02/index-snapshot-2026-12-06-02.tar.gz. Snapshot này thay `2026-12-06-01` (dựng trước khi đánh dấu văn bản hết hiệu lực toàn bộ, nên còn trả NĐ 05/2015/NĐ-CP). Không commit bản nén hoặc dữ liệu index vào Git.

Embedding chunk: dùng lại toàn bộ vector của `2026-12-06-01` (`dense-encode --passage-precision bfloat16 --reuse`, kiểm 32 mẫu đạt ngưỡng cosine 0,999, 0 chunk encode mới; manifest ghi `passage_precision: bfloat16` như snapshot nguồn). Ở snapshot đó, 2.576 vector corpus chính lấy từ `2026-12-04-01`, 60.382 chunk mở rộng encode bằng `--passage-precision bfloat16` (cosine với float32 thấp nhất 0,99993 trên mẫu đo). Câu hỏi lúc chạy vẫn encode float32.

Đặt bản nén ở gốc repo, kiểm tra SHA-256:

```powershell
Get-FileHash index-snapshot-2026-12-06-02.tar.gz -Algorithm SHA256
```

Hash bản nén: `30e797905e5ea0cc0ac19074985d9b1e4f2da0a30607a88fcf85998d1ba4b5b0`. Chỉ giải nén khi hash khớp, tránh ghi đè index đang sử dụng.

```powershell
tar -xzf index-snapshot-2026-12-06-02.tar.gz
.venv\Scripts\python.exe scripts/index_snapshot_manifest.py check team1_data/retrieval/index_snapshots/2026-12-06-02.json
```

Mong đợi `[OK] snapshot matches manifest`. Corpus gộp là file `.gz` (nhị phân) nên không còn lỗi CRLF trên Windows như bản `.jsonl` cũ. Nếu báo `corpus changed`, chạy `python scripts/build_combined_corpus.py --check`; không tự sửa hash trong manifest để bỏ qua lỗi. Đoạn dưới đây chỉ dùng cho snapshot cũ dựng trên `.jsonl`:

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
.venv\Scripts\python.exe -m team1_data.retrieval query "Thời hạn góp vốn khi thành lập công ty là bao lâu?" --index data/index/bm25/2026-12-06-02 --top-k 5
.venv\Scripts\python.exe -m team1_data.retrieval dense-query "Thời hạn góp vốn khi thành lập công ty là bao lâu?" --index data/index/dense/2026-12-06-02 --qdrant-path data/qdrant_storage/2026-12-06-02 --revision dea33aa1ab339f38d66ae0a40e6c40e0a9249568 --top-k 5
```

Chạy Hybrid trong AI Service (đã cài phụ thuộc và cấu hình LLM của Team 2):

```powershell
$env:RAG_BM25_ONLY = 'false'
$env:RAG_BM25_INDEX = 'data/index/bm25/2026-12-06-02'
$env:RAG_DENSE_INDEX = 'data/index/dense/2026-12-06-02'
$env:RAG_QDRANT_PATH = 'data/qdrant_storage/2026-12-06-02'
$env:RAG_CHUNKS = 'data/corpus/processed/chunks.jsonl.gz'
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

Khi cần dựng index mới, dùng trường `build` trong manifest snapshot: `build` (BM25), `dense-encode` (chạy lại đến khi in `[OK] cache complete`; có thể `--reuse` vector của snapshot cũ, `--batch-size 8` nếu thiếu RAM) rồi `dense-build --cache`. Trên CPU 4 nhân có AMX, encode 60.382 chunk bfloat16 mất khoảng 1 giờ 50 phút. Sử dụng thư mục/phiên bản mới để tránh ghi đè snapshot bàn giao. Index dựng lại có thể khác hash bản gốc, không coi là snapshot đã xác minh của A.

## 5. Kiểm thử và đánh giá

```powershell
.venv\Scripts\python.exe -m pytest tests/test_bm25_retrieval.py tests/test_dense_retrieval.py tests/test_hybrid_retrieval.py tests/test_index_snapshot_manifest.py tests/test_test_set_v1.py -q
.venv\Scripts\python.exe scripts/harness_verify.py
```

Trước khi mở PR vào develop, chạy đủ 4 cổng harness và ghi kết quả thực tế. Không coi test bị skip là đã kiểm chứng chức năng tương ứng.

### Kết quả trên corpus gộp (06/12/2026)

Cùng cấu hình `retrieval_v2` (BM25 k1=1,2 b=0,75; Hybrid RRF k=60, BM25:Dense = 0,5:1), cùng bộ đề, đổi corpus. Recall/MRR chuẩn hóa theo đơn vị pháp lý; strict = theo chunk ID. Nguồn: `evaluation/retrieval/runs/{main-corpus-test,combined-corpus-test,main-corpus-dev,combined-corpus-dev,combined-corpus-edge}/`.

| Bộ đề | Cấu hình | Corpus chính (2.576 chunk) R@5 / MRR@20 / strict R@5 | Corpus gộp (62.958 chunk) R@5 / MRR@20 / strict R@5 |
|---|---|---|---|
| Test Set (62 câu có gold) | BM25 | 0,960 / 0,874 / 0,919 | 0,911 / 0,827 / 0,855 |
| Test Set | Hybrid | 1,000 / 0,957 / 0,927 | 0,992 / 0,957 / 0,944 |
| Dev Set (110 câu) | BM25 | 0,874 / 0,818 / 0,792 | 0,784 / 0,778 / 0,731 |
| Dev Set | Hybrid | 0,921 / 0,946 / 0,901 | 0,906 / 0,900 / 0,857 |
| Edge cases (17 câu có gold) | Hybrid | không chạy được (4 câu cần corpus mở rộng) | 0,765 / 0,646 / 0,735 |

Latency Retrieval p95 của Hybrid trên Test Set: 254 ms (corpus chính) và 858 ms (corpus gộp), cùng máy CPU 4 nhân, Qdrant trong RAM.

**Ưu tiên khi xếp hạng (`team1_data/retrieval/priors.py`, bật mặc định qua `retrieval_v2.json` "priors"; tắt bằng `RAG_RETRIEVAL_PRIORS=false`):** văn bản mở rộng ×0,8; văn bản có số hiệu được nêu trong câu hỏi ×2; thêm ×2 nếu đúng Điều được nêu, thêm ×2 nếu đúng Khoản được nêu. Hệ số chọn trên Dev Set. Nguồn: `evaluation/retrieval/runs/combined-corpus-priors-{test,dev,edge}/`.

| Bộ đề (corpus gộp) | Cấu hình | Không ưu tiên R@5 / MRR@20 | Có ưu tiên R@5 / MRR@20 |
|---|---|---|---|
| Test Set (62) | BM25 | 0,911 / 0,827 | 0,944 / 0,858 |
| Test Set | Hybrid | 0,992 / 0,957 | **1,000 / 0,957** |
| Dev Set (110) | BM25 | 0,784 / 0,778 | 0,853 / 0,827 |
| Dev Set | Hybrid | 0,906 / 0,900 | **0,915 / 0,920** |
| Edge cases (17) | BM25 | 0,647 / 0,539 | 0,882 / 0,847 |
| Edge cases | Hybrid | 0,765 / 0,646 | **0,971 / 0,902** |
| Edge — 13 câu corpus chính | Hybrid | 0,923 / 0,776 | 1,000 / 0,910 |
| Edge — 4 câu corpus mở rộng | Hybrid | 0,250 / 0,225 | 0,875 / 0,875 |

Hybrid có ưu tiên p95 1.073 ms trên Test Set (cùng máy). Nhận xét:

- Mọi gold của Dev/Test nằm ở 8 văn bản chính, nên bộ đề chỉ đo được phần "nhiễu" mà corpus mở rộng thêm vào, không đo được lợi ích. Hybrid giữ gần nguyên (Test R@5 1,000 → 0,992); BM25 giảm rõ hơn (0,960 → 0,911) vì văn bản lao động, kế toán, hợp tác xã chen vào top 5.
- 4 edge case hỏi về văn bản mở rộng: Hybrid chỉ đạt R@5 0,25 (13 câu corpus chính đạt 0,923). Các câu này nêu số hiệu văn bản; Dense không bắt được số hiệu. Mẫu quá nhỏ để kết luận.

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
