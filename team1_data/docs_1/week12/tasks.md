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
| VLRA-82 (phần 2) | Chưa làm | Thành viên B |
