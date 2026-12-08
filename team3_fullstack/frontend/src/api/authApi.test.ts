import { afterEach, describe, expect, it, vi } from "vitest";
import { ApiError, authEvents, reportAuthFailure } from "./client";
import { authErrorText, currentAccount, emailProblem, login, passwordProblem } from "./authApi";

// ADR 0006: tài khoản email + mật khẩu, phiên bằng cookie HttpOnly.
afterEach(() => vi.unstubAllGlobals());

function respond(status: number, body: unknown) {
  const fn = vi.fn(async () => new Response(JSON.stringify(body), { status, headers: { "Content-Type": "application/json" } }));
  vi.stubGlobal("fetch", fn);
  return fn;
}

describe("kiểm tra đầu vào giống Backend", () => {
  it.each([["", "Nhập email."], ["khong-phai-email", "Email không hợp lệ."], ["a@b", "Email không hợp lệ."],
    [`${"a".repeat(250)}@b.vn`, "Email không hợp lệ."]])("email %j", (email, message) => {
    expect(emailProblem(email)).toBe(message);
  });
  it("email hợp lệ, bỏ khoảng trắng hai đầu", () => expect(emailProblem("  an@vi.du.vn ")).toBeNull());
  it("mật khẩu 8–64 ký tự và tối đa 72 byte UTF-8", () => {
    expect(passwordProblem("1234567")).not.toBeNull();
    expect(passwordProblem("12345678")).toBeNull();
    expect(passwordProblem("x".repeat(64))).toBeNull();
    expect(passwordProblem("x".repeat(65))).not.toBeNull();
    expect(passwordProblem("đ".repeat(40))).not.toBeNull(); // 40 ký tự nhưng 80 byte
  });
});

describe("gọi API tài khoản", () => {
  it("gửi cookie (credentials include) và chỉ nhận đúng trường email", async () => {
    const fetch = respond(200, { email: "an@vi.du" });
    await expect(login(" an@vi.du ", " mật khẩu có dấu cách ")).resolves.toEqual({ email: "an@vi.du" });
    const [url, options] = fetch.mock.calls[0] as unknown as [string, RequestInit];
    expect(url).toMatch(/\/api\/v1\/auth\/login$/);
    expect(options.credentials).toBe("include");
    // Email được cắt khoảng trắng, mật khẩu giữ nguyên như người dùng gõ.
    expect(JSON.parse(options.body as string)).toEqual({ email: "an@vi.du", password: " mật khẩu có dấu cách " });
    respond(200, { email: "an@vi.du", token: "lộ" });
    await expect(currentAccount()).rejects.toMatchObject({ code: "INVALID_RESPONSE_BODY" });
  });
  it("401 UNAUTHENTICATED phát sự kiện hết phiên; 401 sai mật khẩu thì không", async () => {
    const expired = vi.fn();
    authEvents.addEventListener("expired", expired);
    try {
      respond(401, { error: { code: "UNAUTHENTICATED", message: "Cần đăng nhập.", retryable: false } });
      await expect(currentAccount()).rejects.toBeInstanceOf(ApiError);
      expect(expired).toHaveBeenCalledTimes(1);
      respond(401, { error: { code: "INVALID_CREDENTIALS", message: "Sai.", retryable: false } });
      await expect(login("an@vi.du", "sai-mat-khau")).rejects.toMatchObject({ code: "INVALID_CREDENTIALS" });
      reportAuthFailure(403, "UNAUTHENTICATED");
      expect(expired).toHaveBeenCalledTimes(1);
    } finally { authEvents.removeEventListener("expired", expired); }
  });
  it("câu báo lỗi của form", () => {
    expect(authErrorText(new ApiError("x", 401, "INVALID_CREDENTIALS", false))).toBe("Email hoặc mật khẩu không đúng.");
    expect(authErrorText(new ApiError("x", 409, "EMAIL_TAKEN", false))).toContain("đã được đăng ký");
    expect(authErrorText(new ApiError("x", 429, "RATE_LIMITED", true))).toContain("quá nhiều lần");
    expect(authErrorText(new TypeError("Failed to fetch"))).toContain("Không kết nối");
  });
});
