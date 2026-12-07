import { describe, expect, it } from "vitest";
import { renderToStaticMarkup } from "react-dom/server";
import AuthForm from "../components/auth/AuthForm";
import { AuthProvider } from "../context/AuthContext";
import { safeNext } from "./AuthPage";

describe("safeNext: chỉ quay về trang nội bộ sau khi đăng nhập", () => {
  it.each([[null, "/"], ["/c/12", "/c/12"], ["/search?q=von", "/search?q=von"], ["https://evil.example", "/"],
    ["//evil.example", "/"], ["/\\evil.example", "/"], ["/login", "/"], ["/register?next=/c/1", "/"]])("%j → %j", (value, expected) => {
    expect(safeNext(value)).toBe(expected);
  });
});

describe("AuthForm", () => {
  const render = (mode: "login" | "register", fixedEmail?: string) =>
    renderToStaticMarkup(<AuthProvider><AuthForm mode={mode} fixedEmail={fixedEmail} /></AuthProvider>);
  it("đăng ký có ô nhập lại mật khẩu và gợi ý trình duyệt tạo mật khẩu mới", () => {
    const html = render("register");
    expect(html.match(/type="password"/g)).toHaveLength(2);
    expect(html).toMatch(/autocomplete="new-password"/i); // React SSR casing of the attribute varies
    expect(html).toContain("Tạo tài khoản");
  });
  it("đăng nhập lại khi hết phiên giữ cố định email", () => {
    const html = render("login", "an@vi.du");
    expect(html.match(/type="password"/g)).toHaveLength(1);
    expect(html).toMatch(/autocomplete="current-password"/i);
    const emailInput = html.match(/<input[^>]*type="email"[^>]*>/)?.[0] ?? "";
    expect(emailInput).toContain('value="an@vi.du"');
    expect(emailInput).toMatch(/readonly/i);
  });
});
