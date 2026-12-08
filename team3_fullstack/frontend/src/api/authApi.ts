// Tài khoản (ADR 0006): đăng ký, đăng nhập, đăng xuất, đọc phiên hiện tại. Token chỉ nằm trong cookie HttpOnly.
import { ApiError, request } from "./client";
import { object, requireValue } from "./publicContract";

export interface Account { email: string }

export const PASSWORD_MIN = 8;
export const PASSWORD_MAX = 64;
const EMAIL = /^[^\s@]+@[^\s@]+\.[^\s@]+$/;

/** Cùng quy tắc với Backend; trả về câu báo lỗi hoặc null nếu hợp lệ. */
export function emailProblem(email: string): string | null {
  const value = email.trim();
  if (!value) return "Nhập email.";
  if (value.length > 254 || !EMAIL.test(value)) return "Email không hợp lệ.";
  return null;
}
export function passwordProblem(password: string): string | null {
  const length = Array.from(password).length;
  if (length < PASSWORD_MIN || length > PASSWORD_MAX) return `Mật khẩu phải dài ${PASSWORD_MIN}–${PASSWORD_MAX} ký tự.`;
  // BCrypt chỉ đọc 72 byte UTF-8; Backend từ chối thay vì cắt bớt.
  if (new TextEncoder().encode(password).length > 72) return "Mật khẩu quá dài khi có nhiều ký tự có dấu.";
  return null;
}

function account(value: unknown): Account {
  const a = object(value, ["email"]);
  requireValue(typeof a.email === "string" && a.email.length > 0 && a.email.length <= 254);
  return { email: a.email };
}
async function adapt(result: Promise<unknown>): Promise<Account> {
  const value = await result;
  try { return account(value); }
  catch { throw new ApiError("Dữ liệu máy chủ không khớp yêu cầu. Hãy tải lại.", 502, "INVALID_RESPONSE_BODY", true); }
}

export function currentAccount(signal?: AbortSignal): Promise<Account> {
  return adapt(request("/api/v1/auth/me", { signal }));
}
export function login(email: string, password: string): Promise<Account> {
  return adapt(request("/api/v1/auth/login", { method: "POST", json: { email: email.trim(), password } }));
}
export function register(email: string, password: string): Promise<Account> {
  return adapt(request("/api/v1/auth/register", { method: "POST", json: { email: email.trim(), password } }));
}
export function logout(): Promise<void> {
  return request<void>("/api/v1/auth/logout", { method: "POST" });
}

/** Câu hiển thị cho lỗi của form đăng nhập/đăng ký. */
export function authErrorText(error: unknown): string {
  if (!(error instanceof ApiError)) return "Không kết nối được máy chủ. Hãy thử lại.";
  switch (error.code) {
    case "INVALID_CREDENTIALS": return "Email hoặc mật khẩu không đúng.";
    case "EMAIL_TAKEN": return "Email này đã được đăng ký. Hãy đăng nhập.";
    case "RATE_LIMITED": return "Bạn đã thử quá nhiều lần. Hãy đợi vài phút rồi thử lại.";
    default: return error.message;
  }
}
