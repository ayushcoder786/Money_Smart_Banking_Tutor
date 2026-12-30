import { Navigate } from "react-router-dom";
import { useAuth } from "../context/AuthContext";

function AuthBootScreen() {
  return (
    <div className="boot-screen" role="status" aria-live="polite">
      <div className="boot-spinner" />
      <p>Verifying your secure JWT session...</p>
    </div>
  );
}

export function ProtectedRoute({ children }) {
  const { isAuthenticated, initializing } = useAuth();
  if (initializing) {
    return <AuthBootScreen />;
  }
  if (!isAuthenticated) {
    return <Navigate to="/login" replace />;
  }
  return children;
}

export function PublicOnlyRoute({ children }) {
  const { isAuthenticated, initializing } = useAuth();
  if (initializing) {
    return <AuthBootScreen />;
  }
  if (isAuthenticated) {
    return <Navigate to="/dashboard" replace />;
  }
  return children;
}
