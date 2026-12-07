// Form đăng nhập / đăng ký dùng chung cho trang đăng nhập và hộp "phiên đã hết hạn".
import { useId, useState, type FormEvent } from "react";
import { authErrorText, emailProblem, passwordProblem, PASSWORD_MAX, PASSWORD_MIN } from "../../api/authApi";
import { useAuth } from "../../context/AuthContext";

interface Props {
  mode: "login" | "register";
  /** Hộp phiên hết hạn: đăng nhập lại đúng tài khoản đang dùng. */
  fixedEmail?: string;
}

const inputClass =
  "block w-full rounded-lg border border-line-strong bg-surface px-3.5 py-2.5 text-[15px] outline-0 focus:border-ink-700 read-only:bg-paper read-only:text-muted";
const labelClass = "mb-1.5 block text-[13.5px] font-medium text-ink-700";

export default function AuthForm({ mode, fixedEmail }: Props) {
  const { signIn, signUp } = useAuth();
  const id = useId();
  const [email, setEmail] = useState(fixedEmail ?? "");
  const [password, setPassword] = useState("");
  const [confirm, setConfirm] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const register = mode === "register";

  async function submit(e: FormEvent) {
    e.preventDefault();
    if (busy) return;
    const problem = emailProblem(email)
      ?? (register ? passwordProblem(password) : password ? null : "Nhập mật khẩu.")
      ?? (register && password !== confirm ? "Mật khẩu nhập lại không khớp." : null);
    if (problem) { setError(problem); return; }
    setBusy(true);
    setError(null);
    try {
      await (register ? signUp : signIn)(email, password);
    } catch (err) {
      setError(authErrorText(err));
      setBusy(false);
    }
  }

  return (
    <form onSubmit={submit} noValidate className="flex flex-col gap-4" data-testid={`${mode}-form`}>
      <div>
        <label className={labelClass} htmlFor={`${id}-email`}>Email</label>
        <input id={`${id}-email`} className={inputClass} type="email" autoComplete="email" inputMode="email"
          value={email} readOnly={fixedEmail !== undefined} onChange={(e) => setEmail(e.target.value)} />
      </div>
      <div>
        <label className={labelClass} htmlFor={`${id}-password`}>Mật khẩu</label>
        <input id={`${id}-password`} className={inputClass} type="password" maxLength={PASSWORD_MAX * 2}
          autoComplete={register ? "new-password" : "current-password"} autoFocus={fixedEmail !== undefined}
          value={password} onChange={(e) => setPassword(e.target.value)}
          aria-describedby={register ? `${id}-hint` : undefined} />
        {register && (
          <p id={`${id}-hint`} className="mt-1.5 text-[13px] text-muted">{PASSWORD_MIN}–{PASSWORD_MAX} ký tự.</p>
        )}
      </div>
      {register && (
        <div>
          <label className={labelClass} htmlFor={`${id}-confirm`}>Nhập lại mật khẩu</label>
          <input id={`${id}-confirm`} className={inputClass} type="password" autoComplete="new-password"
            maxLength={PASSWORD_MAX * 2} value={confirm} onChange={(e) => setConfirm(e.target.value)} />
        </div>
      )}
      {error && (
        <p role="alert" data-testid="auth-error" className="rounded-lg bg-seal-soft px-3 py-2 text-[13.5px] text-seal-strong">
          {error}
        </p>
      )}
      <button type="submit" disabled={busy}
        className="rounded-lg bg-ink-900 px-4 py-2.5 text-[15px] font-semibold text-white hover:bg-ink-700 disabled:opacity-60">
        {busy ? "Đang xử lý…" : register ? "Tạo tài khoản" : "Đăng nhập"}
      </button>
    </form>
  );
}
