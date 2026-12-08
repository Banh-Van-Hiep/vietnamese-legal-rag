// Chặn các trang ứng dụng khi chưa đăng nhập. Phiên hết hạn giữa chừng: giữ nguyên trang, mở hộp đăng nhập lại.
import { Navigate, Outlet, useLocation, useNavigate } from "react-router-dom";
import { useAuth } from "../../context/AuthContext";
import { statusTextClass } from "../common/classes";
import AuthForm from "./AuthForm";

export default function RequireAuth() {
  const { status } = useAuth();
  const location = useLocation();
  if (status === "loading") return <p className={statusTextClass} role="status">Đang kiểm tra phiên đăng nhập…</p>;
  if (status === "anonymous") {
    const next = location.pathname + location.search;
    return <Navigate to={next === "/" ? "/login" : `/login?next=${encodeURIComponent(next)}`} replace />;
  }
  return (
    <>
      <Outlet />
      {status === "expired" && <SessionExpiredDialog />}
    </>
  );
}

function SessionExpiredDialog() {
  const { email, signOut } = useAuth();
  const navigate = useNavigate();
  return (
    <div className="fixed inset-0 z-50 grid place-items-center bg-[rgba(18,27,46,0.45)] px-4"
      role="dialog" aria-modal="true" aria-labelledby="session-expired-title" data-testid="session-expired">
      <div className="w-full max-w-[400px] rounded-2xl bg-surface px-6 pt-6 pb-5 shadow-[0_6px_24px_-6px_rgba(18,27,46,0.35)]">
        <h2 id="session-expired-title" className="font-serif text-[20px] font-semibold text-ink-950">Phiên đăng nhập đã hết hạn</h2>
        <p className="mt-1.5 mb-5 text-[14px] text-muted">
          Đăng nhập lại để tiếp tục. Trang đang mở và câu hỏi đang soạn vẫn được giữ nguyên.
        </p>
        <AuthForm mode="login" fixedEmail={email ?? undefined} />
        <button type="button" className="mt-4 text-[13.5px] text-muted underline underline-offset-[3px] hover:text-ink"
          onClick={async () => { await signOut(); navigate("/login", { replace: true }); }}>
          Dùng tài khoản khác
        </button>
      </div>
    </div>
  );
}
