// Phiên đăng nhập dùng chung (ADR 0006). Backend giữ phiên bằng cookie HttpOnly; FE chỉ biết email của tài khoản.
import { createContext, useCallback, useContext, useEffect, useMemo, useRef, useState, type ReactNode } from "react";
import { authEvents } from "../api/client";
import { currentAccount, login, logout, register } from "../api/authApi";
import { forgetAllTurns } from "../api/pendingTurn";

/**
 * loading: đang hỏi /auth/me; anonymous: chưa đăng nhập; authenticated: có phiên;
 * expired: phiên vừa hết hạn khi đang dùng, giữ nguyên trang để đăng nhập lại mà không mất câu đang gõ.
 */
export type AuthStatus = "loading" | "anonymous" | "authenticated" | "expired";

interface AuthState {
  status: AuthStatus;
  email: string | null;
  /** Tăng sau mỗi lần đăng nhập, để danh sách hội thoại tải lại. */
  sessionVersion: number;
  signIn: (email: string, password: string) => Promise<void>;
  signUp: (email: string, password: string) => Promise<void>;
  signOut: () => Promise<void>;
}

const AuthContext = createContext<AuthState | null>(null);

export function AuthProvider({ children }: { children: ReactNode }) {
  const [status, setStatus] = useState<AuthStatus>("loading");
  const [email, setEmail] = useState<string | null>(null);
  const [sessionVersion, setSessionVersion] = useState(0);
  const lastEmail = useRef<string | null>(null);

  useEffect(() => {
    const controller = new AbortController();
    currentAccount(controller.signal)
      .then((account) => { lastEmail.current = account.email; setEmail(account.email); setStatus("authenticated"); })
      .catch(() => { if (!controller.signal.aborted) setStatus((s) => (s === "loading" ? "anonymous" : s)); });
    return () => controller.abort();
  }, []);

  useEffect(() => {
    const expired = () => setStatus((s) => (s === "authenticated" ? "expired" : s === "loading" ? "anonymous" : s));
    authEvents.addEventListener("expired", expired);
    return () => authEvents.removeEventListener("expired", expired);
  }, []);

  const signedIn = useCallback((account: { email: string }) => {
    // Tài khoản khác đăng nhập trên cùng tab: bỏ biên nhận của tài khoản trước.
    if (lastEmail.current && lastEmail.current !== account.email) forgetAllTurns();
    lastEmail.current = account.email;
    setEmail(account.email);
    setStatus("authenticated");
    setSessionVersion((v) => v + 1);
  }, []);
  const signIn = useCallback(async (e: string, p: string) => signedIn(await login(e, p)), [signedIn]);
  const signUp = useCallback(async (e: string, p: string) => signedIn(await register(e, p)), [signedIn]);
  const signOut = useCallback(async () => {
    try { await logout(); } catch { /* Phiên phía server có thể đã hết; vẫn xóa trạng thái phía trình duyệt. */ }
    forgetAllTurns();
    setEmail(null);
    setStatus("anonymous");
  }, []);

  const value = useMemo<AuthState>(() => ({ status, email, sessionVersion, signIn, signUp, signOut }),
    [status, email, sessionVersion, signIn, signUp, signOut]);
  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}

export function useAuth(): AuthState {
  const ctx = useContext(AuthContext);
  if (!ctx) throw new Error("useAuth phải nằm trong AuthProvider");
  return ctx;
}
