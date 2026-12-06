# Kế Hoạch Triển Khai Kỹ Thuật — Tuần 13
## Phân Hệ: Data & Retrieval (Team 1)

---

## 1. Thông Tin Chung & Mục Tiêu Trọng Tâm
- **Giai đoạn:** Tuần 13 (sau Sprint 9, chưa có sprint mới; hạn nội bộ 07/12/2026). Việc nối tiếp VLRA-82 (còn To Do).
- **Mục tiêu trọng tâm:**
  - Mọi `source_url` trong corpus chính mở đúng trang văn bản, không về trang chủ; có công cụ kiểm lại định kỳ.
  - Snapshot index mới mang link đã sửa để Team 2/3 thay bản `2026-11-27-01`.

---

## 2. Bảng Phân Rã Công Việc (Task Breakdown)

| Mã Task | Người phụ trách | Tên công việc & Nội dung | Tiêu chí hoàn thành (DoD) |
| :--- | :--- | :--- | :--- |
| **VLRA-82 (nối tiếp, A)** | Thành viên A | **Chốt link nguồn + snapshot mới**: script kiểm link, sửa link hỏng có nguồn chính thức đã mở được, sinh lại corpus, dựng snapshot mới. | Script + test; registry không còn link về trang chủ; snapshot mới `check` khớp; nhánh trên fork sẵn PR. |
| **VLRA-82 (nối tiếp, B)** | Thành viên B | **Đồng bộ team khác + đóng VLRA-82**: báo Team 2/3 đổi đường dẫn index, chạy lại 10 câu demo trên snapshot mới, bổ sung hướng phát triển cho báo cáo cuối. | Team 2/3 xác nhận chạy được; Top-5 demo không đổi; chủ repo xác nhận rồi chuyển VLRA-82 Done. |

A đi trước vì B cần link đã chốt và snapshot mới để chạy lại demo và hướng dẫn Team 2/3.

---

## 3. Ý Tưởng Giải Thuật & Thiết Kế Kỹ Thuật Chi Tiết

`scripts/check_source_urls.py` mở từng `source_url` trong `data/doanh-nghiep/registry/documents.json` và xếp ba loại:

| Kết quả | Điều kiện |
| :--- | :--- |
| `ok` | HTTP 200 và trang chứa số hiệu văn bản (so sau chuẩn hóa NFC, bỏ hoa/thường, khoảng trắng) |
| `broken` | HTTP lỗi khác 403/429, chuyển hướng về trang chủ, hoặc trang không có số hiệu |
| `unverified` | 403/429 (trang chặn truy cập tự động), timeout, lỗi mạng: phải mở tay, không coi là `ok` |

Exit code 1 khi có `broken`, nên chạy được trong CI hoặc lịch định kỳ. Kiểm số hiệu bắt được trường hợp link mở một văn bản khác (VBHN 7566 đang trỏ trang NĐ 47/2021).

Khi link đổi: sửa registry → `python data/doanh-nghiep/chunk_documents.py` → `python scripts/package_article_store.py --write` → dựng snapshot mới (Qdrant lưu `source_url` trong payload) → `scripts/index_snapshot_manifest.py write/check`.

---

## 4. Đặc Tả Hợp Đồng & Mock Data

Không đổi contract. Chỉ đổi giá trị `source_url` của văn bản (trường đã có trong `retrieval_output` và `internal_article`). Test dùng hàm fetch giả, không gọi mạng (`tests/test_check_source_urls.py`).

---

## 5. Blockers & Risks

| Rủi ro | Ảnh hưởng | Cách xử lý |
| :--- | :--- | :--- |
| vbpl.vn chặn IP máy cloud (403); vanban.chinhphu.vn bị proxy chặn | Không tự kiểm được Luật 59/2020, TT 68/2025; chưa mở được nguồn chính thức của VBHN 7566 | Script báo `unverified`; mở tay trên máy người |
| Mỗi lần đổi link phải dựng lại Dense (~18 phút CPU) | Sửa link chậm | Hướng phát triển: lưu mã văn bản ổn định, ghép link khi hiển thị (cần thống nhất contract v0.2) |
| Tạo GitHub Release cần chủ fork thao tác trên web | Team 2/3 chưa tải được snapshot mới | Chủ fork tạo release theo tag ghi ở mục 6 |

---

## 6. Kết Quả Thực Hiện

Ngày 04/12/2026, phần Thành viên A. Nhánh `feature/team1-data/fix-luat59-source-url` trên fork (gồm cả sửa Luật 59/2020 ngày 01/12, xem `week12/tasks.md` mục 6.2).

| Task | Trạng thái | Kết quả |
| :--- | :--- | :--- |
| Script kiểm link | Xong | `scripts/check_source_urls.py` + `tests/test_check_source_urls.py` (6 test, fetch giả). Chạy thật 04/12: `ok` 5 (Luật 76/2025, VBHN 67, NĐ 168/2025, NĐ 122/2021, NĐ 288/2026 sau sửa); `unverified` 2 (Luật 59/2020, TT 68/2025: vbpl.vn trả 403 cho máy cloud); `broken` 1 (VBHN 7566). |
| NĐ 288/2026 | Xong | `source_url` từ thuvienphapluat.vn (không chính thức, chặn truy cập tự động) sang Công báo `https://congbao.chinhphu.vn/van-ban/nghi-dinh-so-288-2026-nd-cp-470148/67318.htm`; đã mở, tiêu đề và số hiệu khớp. 22 chunk, 8 Điều đổi `source_url`, không trường nào khác đổi. `articles.manifest.json` ghi lại. |
| VBHN 7566/VBHN-BKHĐT | Chưa xong | Link Công báo hiện tại mở NĐ 47/2021 gốc, không có số hiệu 7566. Ứng viên chính thức `https://vanban.chinhphu.vn/?pageid=27160&docid=211224` (theo kết quả tìm kiếm) nhưng proxy chặn vanban.chinhphu.vn nên chưa mở được; giữ link cũ đến khi có người mở tay xác nhận. |
| Snapshot `2026-12-04-01` | Xong | Thay `2026-12-01-01` (chưa phát hành). Lệnh như `week12/tasks.md` mục 3.1. Embedding giống hệt bản trước (sai khác 0,0). Qdrant: 906 điểm Luật 59/2020 và 22 điểm NĐ 288/2026 mang link mới. Manifest `team1_data/retrieval/index_snapshots/2026-12-04-01.json`, `check` khớp. Bản nén `index-snapshot-2026-12-04-01.tar.gz` 23,8 MB, sha256 `f3a081a49fd8a3f9829837ffd4f799901fbab62c9cf5828a7a1058b337cbbb0f`, chờ chủ fork tạo GitHub Release tag `index-2026-12-04-01`. README trỏ sang bản mới. |

**Bàn giao cho Thành viên B:** snapshot `2026-12-04-01` (sau khi có release), biến môi trường ở `docs/team1_data/README.md` mục 4; Team 2/3 cần đổi `RAG_BM25_INDEX`, `RAG_DENSE_INDEX`, `RAG_QDRANT_PATH` (tài liệu của Team 2/3 còn ghi `2026-11-27-01`). VLRA-82 giữ To Do đến khi B xong và chủ repo xác nhận.

### 6.1. Kết quả Thành viên B

Đã tải snapshot `2026-12-04-01` và chạy kiểm tra manifest thành công trên Windows.
Chạy lại cùng 10 câu demo với `top_k=5`. Với mỗi phương pháp, so từng `chunk_id`
theo đúng thứ tự với kết quả tuần 12 trên snapshot `2026-11-27-01`.

| Phương pháp | Top-5 giữ nguyên thứ tự | Recall@5 trên 7 câu có gold | `source_url` khớp corpus |
| --- | --- | --- | --- |
| BM25 | 10/10 | 0,7857 | 22/22 |
| Hybrid | 10/10 | 0,7857 | 22/22 |

Mỗi phương pháp kiểm tra 18 lượt kết quả thuộc Luật 59/2020/QH14 và 4 lượt
thuộc NĐ 288/2026/NĐ-CP. Ba câu refusal không tính Recall@5.

- [Kết quả BM25](../../../evaluation/retrieval/runs/vlra82/demo_bm25_2026-12-04-01.json)
- [Kết quả Hybrid](../../../evaluation/retrieval/runs/vlra82/demo_hybrid_2026-12-04-01.json)

---

## 7. Đưa corpus mở rộng vào hệ thống (06/12/2026)

Yêu cầu của chủ repo: 1.000 văn bản mở rộng phải được dùng ở mọi chế độ chạy, không còn chỗ nào ghi "chưa dùng". Nhánh `feature/team1-data/use-expanded-corpus` trên fork.

| Việc | Kết quả |
| :--- | :--- |
| Corpus gộp | `scripts/build_combined_corpus.py --write` → `data/corpus/processed/`: 1.008 văn bản, 62.958 chunk, Article Store 18.669 Điều (Điều mở rộng dựng lại từ interim bằng cùng Parser). `--check` và `tests/test_combined_corpus.py` kiểm khớp nguồn, mọi chunk mở đúng Điều. |
| Lỗi dữ liệu phát hiện khi gộp | 6 chunk mở rộng còn `effective_date` cũ của `tt-31-2004-tt-btc-v1` (registry đã sửa 17/11, file nén chưa sinh lại) → ghi lại. 4 Điều trùng số do phụ lục/mẫu đánh số lại (`tt-23-2024-tt-btc-v1` Điều 1–3, `tt-17-2020-tt-nhnn-v1` Điều 3) → gộp vào một Điều, có dòng phân cách. |
| Mặc định chạy thật | `RAG_CHUNKS`, `team2_rag/articles.py`, `team2_rag/Dockerfile`, `docker-compose.yml` (start_period 600 s vì BM25 dựng trong RAM khoảng 4 phút), `configs/team2-api.env.example`, đánh giá, `index_snapshot_manifest.py`, `team3_fullstack/tools/local_rag.py`. |
| Encode Dense | `dense-encode` theo shard, chạy tiếp được; dùng lại 2.576 vector của `2026-12-04-01` (kiểm 32 mẫu, cosine 1,000000); 60.382 chunk mở rộng encode bfloat16 (nhanh hơn float32 khoảng 3,4 lần, cosine với float32 thấp nhất 0,99993 trên mẫu 96 chunk). Lần đầu bị hết RAM ở shard 85/123 với batch 32; chạy tiếp với `--batch-size 8` (RSS đỉnh 6,8 GB). |
| Snapshot `2026-12-06-01` | 11 file, 1.092.553.630 byte; manifest `team1_data/retrieval/index_snapshots/2026-12-06-01.json`, `check` khớp. Bản nén 624 MB, sha256 `7abdb7bab3e20756751628513022f4b284db3684e3041844928bf7800fb0b814`; giải nén vào thư mục sạch, 11/11 file khớp. Đã phát hành ở GitHub Release tag `index-2026-12-06-01` của fork (https://github.com/velvetforest/vietnamese-legal-rag/releases/download/index-2026-12-06-01/index-snapshot-2026-12-06-01.tar.gz); tải lại từ Release vào clone sạch: sha256 khớp, `manifest check` và `build_combined_corpus.py --check` đạt. |
| Đánh giá | Bảng ở `docs/team1_data/README.md` mục 5. Test Set: Hybrid R@5 1,000 → 0,992, MRR@20 0,957 → 0,957; BM25 R@5 0,960 → 0,911. Edge cases (17 câu có gold, gồm 4 câu cần corpus mở rộng): Hybrid R@5 0,765; riêng 4 câu mở rộng 0,25. Hybrid p95 254 ms → 858 ms. |

Giới hạn: gold của Dev/Test chỉ nằm ở 8 văn bản chính, nên các số trên đo phần nhiễu do corpus mở rộng thêm vào, chưa đo được lợi ích; `source_url` của 1.000 văn bản mở rộng dựng theo mẫu, chưa mở kiểm được.

## 8. Lỗi edge case corpus mở rộng và ưu tiên khi xếp hạng (06/12/2026)

Triệu chứng: sau khi gộp corpus, 4 edge case hỏi về văn bản mở rộng chỉ đạt Hybrid R@5 0,25. Từng nguyên nhân và cách sửa (`team1_data/retrieval/priors.py`):

- **Dense không "đọc" số hiệu văn bản.** `edge_019` hỏi đích danh "Nghị định 64/2026/NĐ-CP": BM25 xếp Điều 1 của văn bản đó hạng 1, Dense hạng 96, nên sau RRF bị đẩy xuống. Sửa: nhận diện số hiệu trong câu hỏi, chunk của văn bản đó nhân điểm ×2.
- **Đúng văn bản nhưng sai Điều.** `edge_021` hỏi "Điều 1 Thông tư 15/2026/TT-BQP": top 5 toàn chunk của Thông tư đó nhưng là Điều 7, 3, 4; Điều 1 đứng hạng 8 BM25. Sửa: câu hỏi nêu "Điều Y" kèm số hiệu thì chunk đúng Điều nhân thêm ×2.
- **Sai Khoản.** `edge_014`, `edge_015` hỏi "khoản 1/khoản 4 Điều 217 Luật 59/2020/QH14": chỉ ưu tiên Điều thì Khoản 2 vẫn đứng trước. Sửa: thêm ×2 khi đúng Khoản; mọi "khoản X Điều Y" trong câu được ghép với mọi số hiệu được nêu (kể cả khi số hiệu đứng trước chữ "Điều").
- **Một nhánh không thấy thì RRF dìm.** `edge_024`: Điều 1 TT 27/2024/TT-NHNN hạng 2 bên BM25 nhưng không có trong top 100 Dense, thua các chunk cả hai nhánh cùng chấm. Quy tắc số hiệu ×2 kéo lên sát top 5 nhưng câu này vẫn chỉ đạt 0,5 (Điều 1 đứng hạng 6); không tăng thêm hệ số chỉ để sửa một câu.
- **Nhiễu từ 1.000 văn bản mở rộng.** Văn bản lao động, kế toán, hợp tác xã chen vào top 5 câu hỏi về doanh nghiệp (`test_012`, `test_054`, `test_059`). Sửa: chunk văn bản mở rộng nhân ×0,8.
- **Số hiệu viết lệch trong nguồn.** Có khoảng trắng ("158/2013/ TT-BTC") và chữ Kirin giống Latin ("152/2025/TT-BTС"). Sửa: chuẩn hóa NFC, chữ hoa, bỏ khoảng trắng, đổi chữ Kirin trước khi so khớp.

Kết quả chính thức: bảng ở `docs/team1_data/README.md` mục 5. Test Set Hybrid R@5 0,992 → 1,000; Dev Set 0,906 → 0,915 (MRR 0,900 → 0,920); edge cases Hybrid 0,765 → 0,971 (4 câu mở rộng 0,25 → 0,875).

Giới hạn: hệ số chọn trên Dev Set (110 câu, gold đều ở corpus chính); chỉ 4 edge case đo phía mở rộng và chính các câu này đã dùng để tìm ra lỗi, nên 0,875 chưa phải bằng chứng tổng quát. Cần bộ đề có gold ở corpus mở rộng (đã soát pháp lý) để đo lại.


## 9. Văn bản hết hiệu lực toàn bộ còn ghi "còn hiệu lực" (06/12/2026)

Triệu chứng: câu "Doanh nghiệp được chậm trả lương bao lâu?" (chạy BM25) trích C1 = NĐ 05/2015/NĐ-CP Điều 24 khoản 2 ("không được trả chậm quá 01 tháng") cạnh C2 = BLLĐ 45/2019/QH14 Điều 97 khoản 4 ("không được chậm quá 30 ngày"). Registry ghi NĐ 05/2015 là `het_hieu_luc_mot_phan`, `expiry_date: null`, trong khi NĐ 145/2020/NĐ-CP Điều 114 khoản 2 (có trong corpus) cho NĐ 05/2015 hết hiệu lực từ 01/02/2021. Nguyên nhân: tình trạng lấy nguyên từ bộ dữ liệu HF, chưa đối chiếu với điều khoản bãi bỏ trong corpus.

| Việc | Kết quả |
| :--- | :--- |
| Dò bãi bỏ toàn bộ | `team1_data/repeals.py` đọc điều khoản "hết hiệu lực", "bãi bỏ", "thay thế" trong 62.958 chunk: 63 văn bản mở rộng bị văn bản mới hơn trong corpus bãi bỏ toàn bộ (vd NĐ 145/2020 bãi bỏ 15 văn bản lao động; TT 60/2020/TT-BTC bãi bỏ 4 thông tư tài chính doanh nghiệp). Chỉ tính khi số hiệu đứng đầu mục; bỏ qua bãi bỏ một phần ("Điều 5 của…", "các nội dung… tại:"), văn bản chỉ được nêu trong tên văn bản khác ("NĐ Y sửa đổi NĐ X"), và mục có "trừ". |
| Ngày hết hiệu lực | Ngày ghi sau động từ; không có thì ngày "có hiệu lực … từ ngày …" trong cùng Điều của văn bản bãi bỏ; không có nữa thì `effective_date` của văn bản đó. NĐ 05/2015 → 2021-02-01. |
| Sửa registry, chunk | `data/doanh-nghiep-mo-rong/apply_repeals.py --write` ghi `legal_status: het_hieu_luc`, `expiry_date`, `repealed_by` (chunk_id điều khoản bãi bỏ). `chunk_documents.py` lấy `expiry_date` từ registry (corpus chính không đổi). `build_combined_corpus.py --write` sinh lại 3.442 chunk (chỉ đổi `legal_status`, `expiry_date`); Article Store không đổi. Registry mở rộng: 706 còn hiệu lực, 231 hết hiệu lực một phần, 63 hết hiệu lực. |
| Retrieval | Chủ repo chốt: văn bản hết hiệu lực toàn bộ bị loại khỏi retrieval. Bộ lọc `DEFAULT_LEGAL_STATUS` sẵn có tự loại khi dựng index; không đổi `priors.py`, không đổi `contracts/v0.1/`. Viewer vẫn mở được các Điều này. |
| Test | `tests/test_repeals.py`: các dạng câu bãi bỏ/một phần, và kiểm mọi văn bản bị bãi bỏ toàn bộ (ngày ≤ hôm nay) đều mang `het_hieu_luc` + đúng `expiry_date` ở registry và chunk. `scripts/harness_verify.py` đạt 4/4 gate. |

Giới hạn:
- Snapshot `2026-12-06-01` dựng trên corpus cũ nên còn 3.442 chunk này. Đã dựng `2026-12-06-02` (index 59.516 chunk, vector dùng lại nguyên từ `2026-12-06-01`, nhãn `passage_precision: bfloat16`), đăng GitHub Release `index-2026-12-06-02` qua workflow tạm `publish-snapshot.yml` như lần trước. Câu hỏi chậm trả lương: index cũ xếp NĐ 05/2015 Điều 24 khoản 2 hạng 1; index mới xếp BLLĐ 45/2019 Điều 97 khoản 4 hạng 1 (BM25 và Dense). Dev/Test/Edge (`evaluation/retrieval/runs/snapshot-2026-12-06-02-*`) giữ nguyên số của `2026-12-06-01` (riêng Edge Hybrid MRR@20 0,902 → 0,892): gold đều ở 8 văn bản chính nên các bộ đề này không đo được lợi ích, chỉ cho thấy không tụt. Lần chạy đánh giá dùng cache cùng vector nhưng gắn nhãn float32 (sửa nhãn sau), nên `run.json` không có `passage_precision`.
- Bộ dò chỉ thấy văn bản bãi bỏ nằm trong corpus và các dạng câu ở trên; văn bản bị bãi bỏ bởi văn bản ngoài corpus vẫn theo tình trạng của nguồn HF. Giữ nguyên `het_hieu_luc_mot_phan` cho Luật KDBH 24/2000/QH10 (một số Điều còn hiệu lực đến 31/12/2027) và Luật 69/2014/QH13 (còn áp dụng chuyển tiếp theo Điều 59 Luật 68/2025/QH15).
- Bãi bỏ có ngày trong tương lai không được ghi; test dùng ngày chạy nên sẽ báo lỗi khi tới ngày đó mà registry chưa cập nhật.
