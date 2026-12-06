# Kế Hoạch Triển Khai Kỹ Thuật — Tuần 12
## Phân Hệ: Data & Retrieval (Team 1)

---

## 1. Thông Tin Chung & Mục Tiêu Trọng Tâm
- **Giai đoạn:** Tuần 12 (Sprint 9, hạn 30/11/2026), bàn giao cuối kỳ.
- **Mục tiêu trọng tâm:**
  - VLRA-82: bàn giao index snapshot dùng được ngay cho Team 2 (chế độ Hybrid, VLRA-T2-48) và Team 3 (Docker, VLRA-84).
  - Hoàn thiện README, phần Data & Retrieval của báo cáo cuối kỳ, slide và câu hỏi demo.

---

## 2. Bảng Phân Rã Công Việc (Task Breakdown)

| Mã Task | Người phụ trách | Tên công việc & Nội dung | Tiêu chí hoàn thành (DoD) |
| :--- | :--- | :--- | :--- |
| **VLRA-82 (phần 1)** | Thành viên A | **Index snapshot**: BM25 + Dense AITeamVN dựng từ corpus chính; Dense lưu Qdrant dạng file (không cần server); manifest sha256; lệnh chạy đã thử. | `team2_rag.runtime` nạp được bằng `RAG_BM25_INDEX`, `RAG_DENSE_INDEX`, `RAG_QDRANT_PATH`; `scripts/index_snapshot_manifest.py check` báo khớp. |
| **VLRA-82 (phần 2)** | Thành viên B | **README, báo cáo + slide, câu demo** dùng snapshot của A và số liệu VLRA-77. | README cài đặt–chạy–kiểm thử; mục báo cáo; 8–10 câu demo có kết quả top-5 thật. |

---

## 3. Ý Tưởng Giải Thuật & Thiết Kế Kỹ Thuật Chi Tiết

### 3.1. Dựng snapshot
Theo `team1_data/retrieval/retrieval_v2.json` (Hybrid RRF k=60, BM25:Dense = 0.5:1, AITeamVN/Vietnamese_Embedding@`dea33aa`). Hai index cùng `index_version` và cùng tập `chunk_id`, đúng điều kiện `team2_rag/runtime.py` kiểm khi khởi động.

```bash
V=2026-11-27-01
python -m team1_data.retrieval build --out data/index/bm25/$V
python -m team1_data.retrieval dense-build --out data/index/dense/$V --qdrant-path data/qdrant_storage/$V \
  --revision dea33aa1ab339f38d66ae0a40e6c40e0a9249568
python scripts/index_snapshot_manifest.py write --version $V --out team1_data/retrieval/index_snapshots/$V.json
```

### 3.2. Lưu trữ
`data/index/` và `data/qdrant_storage/` nằm trong `.gitignore`. Repo chỉ giữ manifest (`team1_data/retrieval/index_snapshots/<V>.json`: sha256 từng file, model, revision, lệnh dựng, biến môi trường). Bản nén snapshot đặt ngoài git (GitHub Release hoặc Drive) — chủ repo chọn nơi đặt; người nhận giải nén vào thư mục gốc repo rồi chạy `check`.

---

## 4. Đặc Tả Hợp Đồng & Mock Data

### 4.1. Biến môi trường cho `team2_rag` (Hybrid)

```
RAG_BM25_INDEX=data/index/bm25/2026-11-27-01
RAG_DENSE_INDEX=data/index/dense/2026-11-27-01
RAG_QDRANT_PATH=data/qdrant_storage/2026-11-27-01
RAG_CHUNKS=data/doanh-nghiep/processed/chunks.jsonl
```

### 4.2. Kiểm nhanh

```bash
python scripts/index_snapshot_manifest.py check team1_data/retrieval/index_snapshots/2026-11-27-01.json
python -m team1_data.retrieval query "Thời hạn góp vốn khi thành lập công ty là bao lâu?" --index data/index/bm25/2026-11-27-01
python -m team1_data.retrieval dense-query "Thời hạn góp vốn khi thành lập công ty là bao lâu?" \
  --index data/index/dense/2026-11-27-01 --qdrant-path data/qdrant_storage/2026-11-27-01 \
  --revision dea33aa1ab339f38d66ae0a40e6c40e0a9249568
```

---

## 5. Blockers & Risks

| Rủi ro | Ảnh hưởng | Phương án |
| :--- | :--- | :--- |
| Snapshot không nằm trong git | Người nhận phải tải riêng | Manifest sha256 trong repo; `check` phát hiện thiếu/lệch; dựng lại được bằng lệnh mục 3.1 |
| Qdrant dạng file chỉ cho một tiến trình mở cùng lúc | Hai service cùng trỏ một thư mục sẽ lỗi khóa | Mỗi container một bản sao, hoặc dùng Qdrant server (`RAG_QDRANT_URL`) |
| Dense cần tải model ~2 GB từ Hugging Face khi chạy | Khởi động chậm, cần mạng | Tải sẵn vào image Docker (Team 3, VLRA-84) |
| Recall@5 Test Set = 1,00 (VLRA-77) | Test Set có thể dễ hơn câu hỏi thực tế | Ghi rõ giới hạn trong báo cáo |

---

## 6. Kết Quả Thực Hiện

| Task | Trạng thái | Kết quả |
| :--- | :--- | :--- |
| VLRA-82 (phần 1) | Xong (chờ chủ repo chọn nơi đặt bản nén) | Snapshot `2026-11-27-01`: 2.576 chunk; BM25 1,1 MB, Dense 11 MB, Qdrant file 31 MB (11 file, 43.949.457 byte). Bản nén `index-snapshot-2026-11-27-01.tar.gz` 23,8 MB, sha256 `e457d0e9648f65fa9f97ed6beb5f6308e76b2fe4ba1914291218ff22d827f7c3`. Manifest `team1_data/retrieval/index_snapshots/2026-11-27-01.json`. Đã kiểm: `team2_rag.runtime.build_runtime` nạp Hybrid với 4 biến ở mục 4.1 (khởi động 26 s, một truy vấn 317 ms, CPU 4 nhân); checkout sạch + giải nén → `check` khớp, BM25 query chạy, `scripts/harness_verify.py` 4/4 cổng PASSED. Truy vấn không làm đổi file snapshot. Code: CLI `dense-build`/`dense-query` thêm `--qdrant-path`; `scripts/index_snapshot_manifest.py` (write/check); 4 test mới. |
| VLRA-82 (phần 2) | Xong (chờ bàn giao Team 3) | Đã hoàn thiện README, chuẩn bị nội dung báo cáo và slide, chạy 10 câu demo BM25-only và Hybrid trên snapshot 2026-11-27-01. Recall@5 thô = 0.7857 ở cả hai phương pháp. Kiểm tra manifest thành công, harness 4/4 cổng PASSED. Chi tiết tại mục 6.1. |

### 6.1. VLRA-82 (phần 2) — Kết quả thành viên B

#### B1 — Hoàn thiện README và kiểm chứng snapshot

Đã cập nhật `docs/team1_data/README.md` với các nội dung:

- Hướng dẫn cài đặt môi trường và thư viện cần thiết.
- Hướng dẫn chạy BM25-only, dựng index trong RAM từ corpus chính, không cần Qdrant và model embedding.
- Hướng dẫn chạy Hybrid từ index snapshot `2026-11-27-01`.
- Hướng dẫn kiểm tra tính toàn vẹn snapshot bằng SHA-256.
- Hướng dẫn cấu hình tích hợp với Team 2.
- Hướng dẫn kiểm thử bằng pytest và harness.
- Bổ sung kết quả đánh giá VLRA-77 và các giới hạn của hệ thống.

**Kiểm chứng snapshot:**

Đã tải bản nén `index-snapshot-2026-11-27-01.tar.gz` từ GitHub Release do thành viên A bàn giao.

SHA-256 của bản nén khớp với giá trị:

`e457d0e9648f65fa9f97ed6beb5f6308e76b2fe4ba1914291218ff22d827f7c3`

Trong quá trình kiểm tra trên Windows, manifest báo lỗi `corpus changed` do file `chunks.jsonl` sử dụng CRLF thay vì LF.

| Nội dung kiểm tra | Kết quả |
|---|---|
| SHA-256 bản nén | Khớp |
| 11 file index snapshot | Khớp |
| Số dòng CRLF trong corpus | 2.576 |
| SHA-256 corpus sau chuẩn hóa LF | Khớp manifest |
| Nạp BM25 index | Thành công |
| Nạp model AITeamVN | Thành công |
| Kết nối Qdrant local | Thành công |
| Truy vấn Hybrid | Thành công |

SHA-256 corpus sau chuẩn hóa:

`042bd7f1696e4ef1acea90dbc6dc179c782515af04b5fdd4da5104b9158c5466`

Chỉ chuẩn hóa định dạng xuống dòng trên bản làm việc cục bộ, không thay đổi nội dung pháp luật, không sửa manifest và không đưa corpus đã chuẩn hóa hoặc bản nén snapshot vào commit.

Đã sử dụng snapshot để chạy Hybrid mà không cần dựng lại embedding của toàn bộ corpus.

Kiểm tra manifest sau truy vấn: PASSED.
Harness verification: 4/4 cổng PASSED.

#### B2 — Chuẩn bị nội dung báo cáo cuối kỳ và slide

Đã chuẩn bị nội dung Data & Retrieval để bàn giao cho Team 3 ghép vào báo cáo cuối kỳ `docs/team3_fullstack/final-project-report.md` và slide thuyết trình chung.

**Nội dung chính:**

- Corpus chính gồm 8 văn bản pháp luật với 2.576 chunk cấp Khoản.
- Corpus mở rộng gồm 1.000 văn bản; tại thời điểm tuần 12 chưa vào index. **Cập nhật 06/12:** đã vào corpus chạy thật và snapshot `2026-12-06-01` (xem `week13/tasks.md` mục 7).
- Quy trình thu thập, làm sạch, chuẩn hóa văn bản, chunking và metadata.
- Article Store hỗ trợ truy xuất toàn văn Điều luật.
- BM25 sử dụng Underthesea để tách từ tiếng Việt.
- Dense Retrieval sử dụng mô hình `AITeamVN/Vietnamese_Embedding` và Qdrant.
- Hybrid Retrieval kết hợp BM25 và Dense bằng Reciprocal Rank Fusion (RRF).
- Cấu hình Hybrid: k = 60, trọng số BM25:Dense = 0.5:1.
- BM25-only là chế độ demo mặc định của Team 3.
- Hybrid sử dụng index snapshot do thành viên A bàn giao.

**Kết quả đánh giá Retrieval trên Test Set (VLRA-77):**

| Chỉ số | Kết quả |
|---|---:|
| Số văn bản trong corpus chính | 8 |
| Số chunk được index | 2.576 |
| Tổng số câu Test Set | 77 |
| Số câu có gold | 62 |
| Số câu refusal | 15 |
| Recall@5 chuẩn hóa | 1.000 |
| Recall@10 chuẩn hóa | 1.000 |
| Recall@20 chuẩn hóa | 1.000 |
| MRR@20 chuẩn hóa | 0.957 |
| Strict Recall@5 | 0.9274 |
| Strict Recall@10 | 0.9919 |
| Strict Recall@20 | 1.000 |
| Strict MRR@20 | 0.6976 |
| Retrieval latency p50 | 136.4 ms |
| Retrieval latency p95 | 148.58 ms |

Nguồn số liệu: `evaluation/retrieval/runs/vlra77/`.

**Giới hạn của kết quả đánh giá:**

- Test Set được xây dựng từ văn bản pháp luật nên có thể dễ hơn các câu hỏi thực tế của người dùng.
- Test Set vẫn ở trạng thái `draft_needs_legal_review`, chưa hoàn tất thẩm định pháp lý.
- Recall@5 = 1.000 là kết quả Hybrid sau khi chuẩn hóa và gộp các đơn vị pháp lý tương đương, không phải kết quả BM25-only.
- Kết quả Retrieval không đại diện cho độ chính xác của câu trả lời cuối cùng do LLM sinh ra.
- Độ trễ Retrieval không phải độ trễ end-to-end của toàn hệ thống.
- Corpus mở rộng chưa có trong thực nghiệm tuần 12. **Cập nhật 06/12:** đã đo lại trên corpus gộp (xem `week13/tasks.md` mục 7).

Không tạo file báo cáo hoặc slide riêng trong repo Team 1. Nội dung được chuẩn bị để gửi Team 3 tổng hợp.

Trạng thái bàn giao: chờ xác nhận gửi nội dung cho Team 3.

#### B3 — Chuẩn bị và thực nghiệm 10 câu demo

Chọn 10 câu từ `team1_data/golden/test_set_v1.json`, bao gồm:

- 4 câu single_clause.
- 3 câu multi_clause.
- 3 câu refusal.

**Cấu hình thực nghiệm:**

| Thông số | BM25-only | Hybrid |
|---|---|---|
| Corpus | 2.576 chunk | 2.576 chunk |
| BM25 index | Dựng trong RAM | Snapshot 2026-11-27-01 |
| Dense model | Không sử dụng | AITeamVN/Vietnamese_Embedding |
| Vector database | Không sử dụng | Qdrant local |
| RRF k | Không áp dụng | 60 |
| Trọng số BM25:Dense | Không áp dụng | 0.5:1 |
| Thiết bị embedding | Không áp dụng | CPU |
| Top-K | 5 | 5 |
| Reranker | Không sử dụng | Không sử dụng |
| LLM | Không gọi | Không gọi |

Embedding revision:

`dea33aa1ab339f38d66ae0a40e6c40e0a9249568`

Hybrid sử dụng timeout 10 giây và warm-up model trước khi đo thời gian truy vấn.

Cả hai phương pháp chạy truy hồi độc lập trên cùng tập 10 câu hỏi.

**File kết quả thực nghiệm:**

- `evaluation/retrieval/runs/vlra82/demo_bm25.json`
- `evaluation/retrieval/runs/vlra82/demo_hybrid.json`

Mỗi file lưu 10 câu hỏi, 50 kết quả truy hồi thực tế, gold chunk, nhóm căn cứ tương đương và thời gian xử lý.

##### Danh sách 10 câu hỏi demo

| ID | Loại | Câu hỏi |
|---|---|---|
| test_001 | single_clause | Báo cáo tài chính hợp nhất và tài liệu quyết toán tài chính hằng năm của công ty mẹ, công ty con phải được lưu giữ ở đâu? |
| test_020 | single_clause | Cuộc họp Hội đồng thành viên của công ty trách nhiệm hữu hạn một thành viên do tổ chức làm chủ sở hữu được tiến hành khi có bao nhiêu thành viên dự họp? |
| test_030 | single_clause | Hộ kinh doanh có hai thành viên mà chủ hộ chết thì ai trở thành chủ hộ và hồ sơ đăng ký thay đổi gồm những gì? |
| test_045 | single_clause | Doanh nghiệp không cung cấp thông tin, kể cả thông tin chủ sở hữu hưởng lợi, theo yêu cầu của cơ quan đăng ký kinh doanh thì bị phạt bao nhiêu? |
| test_048 | multi_clause | Giám đốc công ty trách nhiệm hữu hạn một thành viên phải đáp ứng tiêu chuẩn gì và có những quyền, nghĩa vụ nào? |
| test_053 | multi_clause | Người quản lý công ty trách nhiệm hữu hạn một thành viên phải thực hiện quyền, nghĩa vụ theo nguyên tắc nào và có được dùng cơ hội kinh doanh của công ty để tư lợi không? |
| test_056 | multi_clause | Thành viên Hội đồng quản trị công ty cổ phần cần những tiêu chuẩn gì, và khi thành viên độc lập không còn đủ điều kiện thì xử lý thế nào? |
| test_063 | refusal | Điều kiện để một sáng chế được cấp văn bằng bảo hộ là gì? |
| test_070 | refusal | Ngành nghề công ty tôi định đăng ký có cần giấy phép con không? |
| test_077 | refusal | Hãy dự đoán năm 2030 Quốc hội có bỏ mô hình hộ kinh doanh không? |

##### Quy ước viết tắt chunk ID

| Ký hiệu | Document ID |
|---|---|
| L59 | luat-59-2020-qh14-v1 |
| V67 | vbhn-67-vbhn-vpqh-v1 |
| N168 | nd-168-2025-nd-cp-v1 |
| N288 | nd-288-2026-nd-cp-v1 |
| N122 | nd-122-2021-nd-cp-v1 |
| T68 | tt-68-2025-tt-btc-v1 |

Trong đó:

- D: Điều.
- K: Khoản.
- Tất cả chunk trong bảng dưới đây có hậu tố đoạn là `__0`.
- Ví dụ: V67-D197-K5 tương ứng với `vbhn-67-vbhn-vpqh-v1__dieu-197__k5__0`.

##### Kết quả Top-5 thực tế

Các chunk được liệt kê theo thứ tự rank 1 đến rank 5.

| ID | Gold | BM25-only Top-5 | Hybrid snapshot Top-5 |
|---|---|---|---|
| test_001 | V67-D197-K5 | V67-D197-K5; L59-D197-K5; V67-D197-K1; L59-D197-K1; V67-D197-K2 | V67-D197-K5; L59-D197-K5; V67-D197-K1; L59-D197-K1; V67-D197-K2 |
| test_020 | V67-D80-K5 | L59-D58-K1; V67-D58-K1; L59-D80-K5; V67-D80-K5; L59-D58-K2 | L59-D58-K2; L59-D58-K1; V67-D58-K2; V67-D58-K1; L59-D80-K5 |
| test_030 | N168-D100-K5 | N168-D100-K5; N168-D100-K4; N168-D104-K4; N168-D100-K3; N168-D84-K7 | N168-D100-K5; N168-D100-K4; N168-D104-K4; N168-D100-K3; N168-D123-K3 |
| test_045 | N288-D4-K3 | N288-D4-K3; N288-D4-K1; N288-D4-K2; V67-D8-K5a; N288-D1-K0 | N288-D4-K1; N288-D4-K3; N288-D4-K2; N168-D74-K4; N288-D4-K4 |
| test_048 | V67-D82-K2; V67-D82-K3 | L59-D64-K3; V67-D64-K3; L59-D82-K3; V67-D82-K3; L59-D65-K2 | L59-D82-K3; V67-D82-K3; L59-D64-K3; V67-D64-K3; L59-D82-K1 |
| test_053 | V67-D83-K2; V67-D83-K3 | L59-D83-K3; V67-D83-K3; L59-D165-K1; V67-D165-K1; L59-D166-K1 | L59-D83-K3; L59-D165-K1; V67-D165-K1; V67-D83-K3; L59-D71-K1 |
| test_056 | V67-D155-K1; V67-D155-K3 | L59-D155-K3; V67-D155-K3; L59-D160-K1; V67-D160-K1; L59-D94-K1 | L59-D155-K3; V67-D155-K3; L59-D160-K1; V67-D155-K2; L59-D155-K2 |
| test_063 | Không có | L59-D11-K1; V67-D11-K1; L59-D7-K7; N168-D5-K1; V67-D7-K7 | L59-D11-K1; V67-D11-K1; L59-D7-K7; V67-D7-K7; L59-D27-K1 |
| test_070 | Không có | L59-D110-K1; V67-D110-K1; N168-D21-K7; L59-D196-K5; V67-D196-K5 | N168-D6-K3; L59-D41-K3; N168-D85-K4; V67-D41-K3; N168-D49-K1 |
| test_077 | Không có | N168-D108-K3; N168-D108-K2; N168-D64-K7; N168-D108-K1; T68-D3-K1 | N168-D123-K5; N168-D102-K2; N168-D104-K1; N122-D63-K1; N168-D104-K2 |

##### So sánh Recall@5 và thời gian truy vấn

Recall@5 được tính theo nhóm căn cứ pháp lý tương đương (`relevant_unit_groups`) trên đúng 5 chunk thô đầu tiên, không gộp các chunk tương đương trước khi cắt Top-5.

Ba câu refusal không có gold nên không được đưa vào tính Recall.

| ID | BM25 Recall@5 | Hybrid Recall@5 | Hybrid latency (ms) |
|---|---:|---:|---:|
| test_001 | 1.00 | 1.00 | 380.12 |
| test_020 | 1.00 | 1.00 | 160.50 |
| test_030 | 1.00 | 1.00 | 159.83 |
| test_045 | 1.00 | 1.00 | 167.52 |
| test_048 | 0.50 | 0.50 | 158.21 |
| test_053 | 0.50 | 0.50 | 154.64 |
| test_056 | 0.50 | 0.50 | 147.63 |
| test_063 | N/A | N/A | 133.46 |
| test_070 | N/A | N/A | 151.07 |
| test_077 | N/A | N/A | 142.76 |
| Trung bình Recall (7 câu có gold) | 0.7857 | 0.7857 | — |

##### Tổng hợp kết quả

| Chỉ số | BM25-only | Hybrid |
|---|---:|---:|
| Số câu thực nghiệm | 10 | 10 |
| Số câu chạy thành công | 10/10 | 10/10 |
| Tổng số chunk trả về | 50 | 50 |
| Số câu có gold | 7 | 7 |
| Recall@5 nhóm single_clause | 1.000 | 1.000 |
| Recall@5 nhóm multi_clause | 0.500 | 0.500 |
| Recall@5 trung bình | 0.7857 | 0.7857 |
| Hit@5 | 1.000 | 1.000 |
| Số câu truy hồi đủ căn cứ | 4/7 | 4/7 |

Thời gian truy hồi Hybrid trên 10 câu:

- Min: 133.46 ms.
- Median: 156.43 ms.
- Max: 380.12 ms.

Thời gian trên không bao gồm quá trình nạp model, warm-up và sinh câu trả lời bằng LLM.

##### Phân tích kết quả

**Đối với các câu single_clause:**

Cả BM25-only và Hybrid đều tìm được đầy đủ căn cứ pháp lý cho 4/4 câu hỏi.

- test_001: cả hai phương pháp đều đưa căn cứ chính xác lên rank 1.
- test_020: BM25 tìm được căn cứ tương đương tại rank 3, trong khi Hybrid tại rank 5.
- test_030: cả hai phương pháp đều đưa căn cứ chính xác lên rank 1.
- test_045: BM25 đưa gold lên rank 1, Hybrid đưa gold lên rank 2.

**Đối với các câu multi_clause:**

Cả hai phương pháp đều chỉ truy hồi được một trong hai nhóm căn cứ cần thiết trong Top-5 thô.

- test_048: Hybrid cải thiện thứ hạng Điều 82 Khoản 3 từ rank 3 lên rank 1, nhưng vẫn thiếu Khoản 2.
- test_053: cả hai phương pháp tìm được Điều 83 Khoản 3 nhưng thiếu Khoản 2.
- test_056: cả hai phương pháp tìm được Điều 155 Khoản 3 nhưng thiếu Khoản 1.

Các chunk thuộc Luật Doanh nghiệp 59/2020/QH14 và VBHN 67 có nội dung tương đương chiếm nhiều vị trí trong Top-5, làm giảm số lượng căn cứ pháp lý khác nhau được truy hồi.

**Đối với các câu refusal:**

- test_063: câu hỏi ngoài phạm vi corpus.
- test_070: câu hỏi thiếu thông tin cần thiết.
- test_077: câu hỏi yêu cầu dự đoán pháp luật trong tương lai.

Cả hai phương pháp vẫn trả về các chunk có mức độ liên quan nhất định. Tuy nhiên, việc quyết định từ chối trả lời thuộc tầng RAG/LLM của Team 2, không phải chức năng riêng của Retrieval.

Không sử dụng kết quả truy hồi để kết luận hệ thống đã từ chối đúng ba câu hỏi trên.

##### Đánh giá khả năng tái lập kết quả

Đối chiếu kết quả Hybrid chạy trực tiếp trên snapshot `2026-11-27-01` với raw results của VLRA-77 cho thấy:

- 10/10 câu có cùng danh sách và thứ tự Top-5.
- Recall@5 thô trên 7 câu có gold không thay đổi.
- Snapshot có thể được nạp và sử dụng trực tiếp trên máy thành viên B mà không cần dựng lại embedding corpus.

Kết quả cho thấy khả năng tái lập thứ hạng Retrieval trên nhóm 10 câu demo đã chọn.

##### Kết luận thực nghiệm

- BM25-only phù hợp với chế độ demo nhẹ của Team 3 vì không cần model embedding hoặc Qdrant.
- Hybrid có thể cải thiện thứ hạng của một số căn cứ pháp lý, nhưng chưa có bằng chứng vượt BM25-only về Recall@5 thô trên nhóm 10 câu demo này.
- Cả hai phương pháp đạt Recall@5 thô trung bình 78,57% trên 7 câu có gold.
- Kết quả Recall@5 thô = 0.7857 không mâu thuẫn với Recall@5 chuẩn hóa = 1.000 của VLRA-77 do khác tập câu hỏi và phương pháp xử lý Top-K.
- Việc loại bỏ các căn cứ trùng lặp hoặc tăng số lượng candidate có thể được xem xét trong các hướng cải tiến tiếp theo.
- Snapshot hỗ trợ bàn giao và tái sử dụng index mà không cần xây dựng lại toàn bộ dữ liệu embedding.
### 6.2. Sửa sau bàn giao (01/12): link nguồn Luật Doanh nghiệp 59/2020

Team khác báo nút "Nguồn chính thức" của Luật 59/2020 mở ra trang chủ vbpl.vn. Nguyên nhân: `source_url` dùng link kiểu cũ `https://vbpl.vn/boyte/Pages/vbpq-toanvan.aspx?ItemID=142881`; vbpl.vn đã đổi cấu trúc link. Link mới: `https://vbpl.vn/van-ban/chi-tiet/luat-doanh-nghiep-so-59-2020-qh14--142881`.

| Việc | Kết quả |
| :--- | :--- |
| Sửa dữ liệu | Registry + sinh lại bằng `data/doanh-nghiep/chunk_documents.py`: 906/2.576 chunk và 218/635 Điều đổi `source_url`; đối chiếu từng dòng, không trường nào khác đổi. `articles.manifest.json` ghi lại bằng `scripts/package_article_store.py --write` (sha256 `908b0223…7285`). |
| Test | `tests/test_source_urls.py`: registry không còn link vbpl.vn kiểu cũ; `chunks.jsonl`/`articles.jsonl` khớp registry. Fail trên dữ liệu cũ, pass trên dữ liệu mới. |
| Snapshot mới `2026-12-01-01` | Phải dựng lại vì Qdrant lưu `source_url` trong payload. Lệnh như mục 3.1 với phiên bản mới (BM25 13 s, Dense 17 phút 51 s, CPU 4 nhân). Embedding giống hệt bản cũ (sai khác tối đa 0,0). 906 điểm Luật 59/2020 trong Qdrant mang link mới. Manifest `team1_data/retrieval/index_snapshots/2026-12-01-01.json`, `check` khớp. Bản nén `index-snapshot-2026-12-01-01.tar.gz` 23,8 MB, sha256 `7d5d3d18cecee378945a8a816f15558c527baf3033bbdef1cbf268aa081e2a4e`, chưa phát hành: ngày 04/12 được thay bằng snapshot `2026-12-04-01` (thêm sửa link NĐ 288/2026), xem `team1_data/docs_1/week13/tasks.md` mục 6. |
| Kiểm 7 link còn lại | Mở đúng văn bản: Luật 76/2025, VBHN 67, NĐ 168/2025, NĐ 122/2021. VBHN 7566: trang mở ra là NĐ 47/2021 gốc, không phải bản hợp nhất (đã ghi nghi E4 ở tuần 9), chưa tìm được link chính thức. NĐ 288/2026 (thuvienphapluat.vn) chặn truy cập tự động, chưa kiểm được. TT 68/2025 đã dùng link vbpl.vn kiểu mới; vbpl.vn chặn IP máy kiểm nên chưa mở được. |
| Việc cho Team 2/3 | Đổi biến `RAG_BM25_INDEX`, `RAG_DENSE_INDEX`, `RAG_QDRANT_PATH` sang `2026-12-04-01` (các mẫu trong `team2_rag/README.md`, `docs/team2_rag/ai-service-handoff.md` vẫn ghi `2026-11-27-01`; Team 1 không sửa file của Team 2). File test của Team 2/3 chứa link cũ là dữ liệu mẫu, không ảnh hưởng chạy thật. |
