# 0006. Tài khoản email + mật khẩu và phiên bằng cookie phía server

- Ngày: 2026-12-07 · Trạng thái: **Proposed — cần nhóm duyệt trong PR** · Người đề xuất: Team 3 (haunx)
- Phạm vi code: `team3_fullstack/backend/src/main/java/com/legalai/backend/auth/`, `ChatStore`, `db/chat-schema.sql`,
  `team3_fullstack/frontend/src/context/AuthContext.tsx`, `pages/AuthPage.tsx`.

## Bối cảnh
Trước thay đổi này, mọi người dùng là "Khách" và dùng chung một danh sách hội thoại: ai mở web cũng đọc và xóa được
hội thoại của người khác. Nhóm muốn mở web cho người ngoài dùng (ví dụ qua Cloudflare Tunnel), nên cần mỗi người một
tài khoản và chỉ thấy lịch sử của mình. API key LLM là của nhóm, người dùng không trả phí; giới hạn thật là sức chứa
(1 lượt chạy + 4 lượt chờ, ADR 0004) và hạn mức gọi Gemini.

## Quyết định
1. **Tự đăng ký bằng email + mật khẩu.** Email được cắt khoảng trắng và đổi chữ thường, duy nhất. Mật khẩu 8–64 ký tự và
   tối đa 72 byte UTF-8 (giới hạn của BCrypt; dài hơn thì từ chối, không cắt). Băm bằng BCrypt (`spring-security-crypto`,
   không dùng Spring Security filter chain). Chưa xác minh email và chưa có quên mật khẩu (chưa có máy chủ gửi mail).
2. **Phiên phía server.** Token ngẫu nhiên 256 bit, gửi trong cookie `legal_session` (`HttpOnly`, `SameSite=Strict`,
   `Path=/api/`, sống 7 ngày); bảng `app_sessions` chỉ lưu SHA-256 của token. Đăng xuất xóa dòng phiên. Cookie có
   `Secure` khi request là HTTPS hoặc `X-Forwarded-Proto: https`.
3. **Mọi API public cần phiên**, trừ `/api/v1/auth/*` và `/api/v1/health` (`AuthInterceptor`). Thiếu hoặc hết phiên: 401
   `UNAUTHENTICATED`.
4. **Hội thoại thuộc về tài khoản** (`chat_conversations.user_id`, `chat_receipts.user_id`). Mọi truy vấn của `ChatStore`
   lọc theo tài khoản; hội thoại của người khác trả 404 `CONVERSATION_NOT_FOUND` như không tồn tại. Dùng lại
   `clientRequestId` của tài khoản khác: 409 `REQUEST_ID_CONFLICT`, không phát lại câu trả lời, không lộ hội thoại.
5. **Giới hạn tần suất trong tiến trình** (Backend chạy 1 replica): 10 câu hỏi/phút/tài khoản (`app.auth.chat-per-minute`),
   10 lần đăng nhập sai/15 phút/email (`app.auth.login-failures`), cả hai trả 429 `RATE_LIMITED` (`retryable: true`).
   Đăng nhập sai và email không tồn tại cùng trả 401 `INVALID_CREDENTIALS`, cùng tốn một lần kiểm BCrypt.
6. **Dữ liệu cũ bị xóa khi nâng cấp** (quyết định 07/12/2026): hội thoại tạo trước khi có tài khoản không có chủ, nên
   script schema xóa chúng cùng biên nhận một lần lúc Java khởi động.

## Lý do
- Cookie `HttpOnly` thay cho token trong `localStorage`: mã JavaScript (kể cả nếu bị chèn) không đọc được phiên.
- `SameSite=Strict` cùng việc chỉ nhận JSON (`Content-Type: application/json`) và CORS danh sách origin cố định đủ chặn
  CSRF cho kiến trúc cùng origin (Nginx → Java); không cần token CSRF riêng.
- Phiên phía server cho phép đăng xuất có hiệu lực ngay, không cần danh sách thu hồi như JWT.
- Không kéo cả Spring Security: hệ thống chỉ cần một bước kiểm cookie; giữ nguyên `GlobalExceptionHandler`, CORS và
  envelope lỗi hiện có.

## Phương án đã loại
- **JWT không trạng thái:** không thu hồi được khi đăng xuất, token lộ thì dùng được tới khi hết hạn.
- **Mật khẩu chung cho cả web (basic auth ở Nginx):** chặn người lạ nhưng mọi người vẫn thấy chung lịch sử.

## Hoãn lại
- **Đăng nhập bằng Google (OAuth), quyết định 07/12/2026: làm sau, ở PR riêng.** Cần đăng ký ứng dụng trên Google Cloud
  Console và redirect URI cố định, nên chỉ hợp khi nhóm có link ổn định (không phải `trycloudflare.com` đổi mỗi lần).
  Hướng dự kiến: thêm, không thay mật khẩu; Authorization Code + PKCE + `state` xử lý ở Backend; email Google đã xác minh
  trùng tài khoản có sẵn thì gộp; sau khi xác thực vẫn cấp đúng cookie `legal_session` ở trên, nên phần hội thoại không đổi.

## Hệ quả
- API public thêm 4 endpoint `/api/v1/auth/*` và các mã lỗi `UNAUTHENTICATED`, `INVALID_CREDENTIALS`, `EMAIL_TAKEN`,
  `RATE_LIMITED` (ARCHITECTURE §7). AI Service (Team 2) và dữ liệu (Team 1) không đổi.
- Giới hạn tần suất nằm trong bộ nhớ: khởi động lại Java thì bộ đếm về 0; chạy nhiều replica Java thì phải chuyển sang
  kho dùng chung.
- Chưa có: xác minh email, quên/đổi mật khẩu, xóa tài khoản, giới hạn số tài khoản đăng ký từ một IP.
- Script kiểm thử trình duyệt trong `team3_fullstack/frontend/tests/browser/` cần đăng nhập trước khi chạy.
