// Định tuyến các trang. Trang ứng dụng cần đăng nhập (ADR 0006); /try-backend là trang thử nghiệm của chế độ mock.
import { Outlet, Route, Routes } from "react-router-dom";
import RequireAuth from "./components/auth/RequireAuth";
import AppLayout from "./components/layout/AppLayout";
import { AuthProvider } from "./context/AuthContext";
import AuthPage from "./pages/AuthPage";
import BackendPlayground from "./pages/BackendPlayground";
import ChatPage from "./pages/ChatPage";
import DocumentPage from "./pages/DocumentPage";
import SearchPage from "./pages/SearchPage";

export default function App() {
  return (
    <Routes>
      <Route path="/try-backend" element={<BackendPlayground />} />
      <Route element={<AuthRoutes />}>
        <Route path="/login" element={<AuthPage mode="login" />} />
        <Route path="/register" element={<AuthPage mode="register" />} />
        <Route element={<RequireAuth />}>
          <Route element={<AppLayout />}>
            <Route path="/" element={<ChatPage />} />
            <Route path="/c/:conversationId" element={<ChatPage />} />
            <Route path="/search" element={<SearchPage />} />
            <Route path="/documents/:documentId" element={<DocumentPage />} />
            <Route path="/documents/:documentId/articles/:articleId" element={<DocumentPage />} />
          </Route>
        </Route>
      </Route>
    </Routes>
  );
}

function AuthRoutes() {
  return <AuthProvider><Outlet /></AuthProvider>;
}
