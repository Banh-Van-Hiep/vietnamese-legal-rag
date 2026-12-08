// Trang đăng nhập / đăng ký. Đã đăng nhập thì quay về trang định mở (tham số next) hoặc trang chủ.
import { Link, Navigate, useSearchParams } from "react-router-dom";
import AuthForm from "../components/auth/AuthForm";
import Seal from "../components/common/Seal";
import { statusTextClass } from "../components/common/classes";
import { useAuth } from "../context/AuthContext";

/** Chỉ nhận đường dẫn nội bộ, tránh chuyển hướng ra trang ngoài hoặc vòng lại trang đăng nhập. */
export function safeNext(value: string | null): string {
  if (!value || !value.startsWith("/") || value.startsWith("//") || value.startsWith("/\\")) return "/";
  if (value === "/login" || value === "/register" || value.startsWith("/login?") || value.startsWith("/register?")) return "/";
  return value;
}

export default function AuthPage({ mode }: { mode: "login" | "register" }) {
  const { status } = useAuth();
  const [params] = useSearchParams();
  const next = safeNext(params.get("next"));
  const keep = next === "/" ? "" : `?next=${encodeURIComponent(next)}`;
  if (status === "authenticated" || status === "expired") return <Navigate to={next} replace />;

  return (
    <div className="grid min-h-full place-items-center bg-paper px-4 py-10">
      <main className="w-full max-w-[400px] rounded-2xl border border-line bg-surface px-7 pt-7 pb-6 shadow-[0_1px_2px_rgba(18,27,46,0.04),0_6px_24px_-12px_rgba(18,27,46,0.18)]">
        <Seal size={56} className="mx-auto mb-4 block" />
        <h1 className="text-center font-serif text-[24px] leading-[1.3] font-semibold text-ink-950">
          {mode === "login" ? "Đăng nhập" : "Tạo tài khoản"}
        </h1>
        <p className="mt-1.5 mb-6 text-center text-[14px] text-muted">
          Legal AI — Trợ lý Luật Doanh nghiệp. Lịch sử hỏi đáp chỉ hiển thị trong tài khoản của bạn.
        </p>
        {status === "loading" ? (
          <p className={statusTextClass} role="status">Đang kiểm tra phiên đăng nhập…</p>
        ) : (
          <AuthForm key={mode} mode={mode} />
        )}
        <p className="mt-5 text-center text-[14px] text-muted">
          {mode === "login" ? "Chưa có tài khoản? " : "Đã có tài khoản? "}
          <Link className="font-medium text-seal-strong underline-offset-[3px] hover:underline"
            to={`${mode === "login" ? "/register" : "/login"}${keep}`}>
            {mode === "login" ? "Đăng ký" : "Đăng nhập"}
          </Link>
        </p>
      </main>
    </div>
  );
}
