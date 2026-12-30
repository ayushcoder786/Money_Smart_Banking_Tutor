import { Link, Navigate } from "react-router-dom";
import { ArrowLeft, ShieldAlert } from "lucide-react";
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

export function RoleRoute({ allowedRoles, children }) {
  const { user, isAuthenticated, initializing } = useAuth();
  if (initializing) {
    return <AuthBootScreen />;
  }
  if (!isAuthenticated) {
    return <Navigate to="/login" replace />;
  }
  const role = user?.role ?? "user";
  if (!allowedRoles.includes(role)) {
    return (
      <div className="access-denied-shell">
        <div className="access-denied-card" role="alert">
          <div className="access-denied-icon" aria-hidden="true">
            <ShieldAlert size={28} />
          </div>
          <span className="denied-code">403 • Access Restricted</span>
          <h1>Admin role required</h1>
          <p>
            You are signed in as <strong>{user?.email}</strong> with role{" "}
            <strong className="mono">{role}</strong>. Only accounts with the{" "}
            <strong className="mono">{allowedRoles.join(", ")}</strong> role can open this console.
          </p>
          <Link to="/dashboard" className="primary-btn link-btn">
            <ArrowLeft size={16} />
            <span>Return to Learner Workspace</span>
          </Link>
        </div>
      </div>
    );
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
