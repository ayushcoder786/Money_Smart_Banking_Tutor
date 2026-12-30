import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import {
  Activity,
  AlertCircle,
  ArrowLeft,
  Cpu,
  Database,
  History,
  Landmark,
  LogOut,
  RefreshCw,
  ScanText,
  Shield,
  Users,
} from "lucide-react";
import {
  fetchAdminOverview,
  fetchAiStatus,
  updateUserRole,
} from "../api/authApi";
import { useAuth } from "../context/AuthContext";

function formatIso(iso) {
  if (!iso) return "—";
  return new Date(iso).toLocaleString();
}

export default function AdminPage() {
  const { user, token, logout } = useAuth();
  const [overview, setOverview] = useState(null);
  const [aiStatus, setAiStatus] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [actionMessage, setActionMessage] = useState("");
  const [updatingUserId, setUpdatingUserId] = useState("");

  async function loadData() {
    setLoading(true);
    setError("");
    try {
      const [overviewData, aiData] = await Promise.all([
        fetchAdminOverview(token),
        fetchAiStatus(token),
      ]);
      setOverview(overviewData);
      setAiStatus(aiData);
    } catch (err) {
      setError(err.message || "Failed to load Admin overview.");
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => {
    if (token) {
      loadData();
    }
  }, [token]);

  async function handleRoleChange(targetUser, nextRole) {
    setError("");
    setActionMessage("");
    setUpdatingUserId(targetUser.id);
    try {
      const updated = await updateUserRole(token, targetUser.id, nextRole);
      setOverview((prev) => {
        if (!prev) return prev;
        const users = prev.users.map((u) => (u.id === updated.id ? updated : u));
        return {
          ...prev,
          users,
          summary: {
            total_users: users.length,
            admin_count: users.filter((u) => u.role === "admin").length,
            user_count: users.filter((u) => u.role === "user").length,
          },
        };
      });
      setActionMessage(`Updated ${updated.email} to role "${updated.role}".`);
    } catch (err) {
      setError(err.message || "Could not update user role.");
    } finally {
      setUpdatingUserId("");
    }
  }

  return (
    <div className="dashboard-shell">
      <header className="topbar">
        <div className="topbar-brand">
          <div className="brand-mark small" aria-hidden="true">
            <Landmark size={18} />
          </div>
          <div>
            <strong>Money-Smart Banking Tutor</strong>
            <span>Admin RBAC Console • MongoDB Atlas</span>
          </div>
        </div>

        <div className="topbar-actions">
          <span className="role-pill role-admin">
            <Shield size={13} /> Role: Admin
          </span>
          <Link to="/dashboard" className="secondary-btn link-reset">
            <ArrowLeft size={15} />
            <span>Workspace</span>
          </Link>
          <button type="button" className="secondary-btn" onClick={logout}>
            <LogOut size={16} />
            <span>Sign out</span>
          </button>
        </div>
      </header>

      <main className="dashboard-content">
        <section className="welcome-banner">
          <div className="admin-banner-row">
            <div>
              <div className="status-chip">
                <Shield size={15} />
                <span>Admin-Only Protected Route (/api/admin/*)</span>
              </div>
              <h1>Role-Based Access Control Console</h1>
              <p>
                Signed in as <strong>{user?.full_name}</strong> ({user?.email}). Manage user and
                admin roles stored in MongoDB Atlas and inspect recent signup and login activity.
              </p>
            </div>
            <button
              type="button"
              className="banner-refresh-btn"
              onClick={loadData}
              disabled={loading}
            >
              <RefreshCw size={15} className={loading ? "spin" : ""} />
              <span>{loading ? "Refreshing..." : "Refresh Data"}</span>
            </button>
          </div>
        </section>

        {error && (
          <div className="alert alert-error" role="alert">
            <AlertCircle size={18} />
            <span>{error}</span>
          </div>
        )}

        {actionMessage && (
          <div className="alert alert-info" role="status">
            <Shield size={18} />
            <span>{actionMessage}</span>
          </div>
        )}

        {overview && (
          <>
            <section className="kpi-grid">
              <div className="kpi-card">
                <span className="kpi-label">Total Accounts</span>
                <strong className="kpi-value">{overview.summary.total_users}</strong>
              </div>
              <div className="kpi-card">
                <span className="kpi-label">Admin Accounts</span>
                <strong className="kpi-value">{overview.summary.admin_count}</strong>
              </div>
              <div className="kpi-card">
                <span className="kpi-label">User (Learner) Accounts</span>
                <strong className="kpi-value">{overview.summary.user_count}</strong>
              </div>
            </section>

            <section className="info-card">
              <div className="card-heading">
                <Users size={19} />
                <h2>Registered Accounts &amp; Role Assignment</h2>
              </div>

              <div className="table-wrap">
                <table className="data-table">
                  <thead>
                    <tr>
                      <th>Name</th>
                      <th>Email</th>
                      <th>Role</th>
                      <th>Logins</th>
                      <th>Last Login</th>
                      <th>Action</th>
                    </tr>
                  </thead>
                  <tbody>
                    {overview.users.map((account) => {
                      const isSelf = account.id === user?.id;
                      const nextRole = account.role === "admin" ? "user" : "admin";
                      const busy = updatingUserId === account.id;

                      return (
                        <tr key={account.id}>
                          <td>
                            <strong>{account.full_name}</strong>
                            {isSelf && <span className="self-tag">You</span>}
                          </td>
                          <td>{account.email}</td>
                          <td>
                            <span
                              className={`role-pill ${
                                account.role === "admin" ? "role-admin" : "role-user"
                              }`}
                            >
                              {account.role}
                            </span>
                          </td>
                          <td className="mono">{account.login_count}</td>
                          <td>{formatIso(account.last_login_at)}</td>
                          <td>
                            <button
                              type="button"
                              className="table-action-btn"
                              disabled={isSelf || busy}
                              title={
                                isSelf
                                  ? "Cannot demote your own active session"
                                  : `Switch role to ${nextRole}`
                              }
                              onClick={() => handleRoleChange(account, nextRole)}
                            >
                              {busy
                                ? "Saving..."
                                : nextRole === "admin"
                                ? "Make Admin"
                                : "Make User"}
                            </button>
                          </td>
                        </tr>
                      );
                    })}
                  </tbody>
                </table>
              </div>
            </section>

            <section className="info-card">
              <div className="card-heading">
                <History size={19} />
                <h2>Recent Authentication Audit Log</h2>
              </div>

              <div className="table-wrap">
                <table className="data-table">
                  <thead>
                    <tr>
                      <th>Event</th>
                      <th>Email</th>
                      <th>Role</th>
                      <th>IP</th>
                      <th>Timestamp</th>
                    </tr>
                  </thead>
                  <tbody>
                    {overview.login_history.map((entry) => (
                      <tr key={entry.id}>
                        <td>
                          <span className="event-pill">{entry.event_type}</span>
                        </td>
                        <td>{entry.email}</td>
                        <td>
                          <span
                            className={`role-pill ${
                              entry.role === "admin" ? "role-admin" : "role-user"
                            }`}
                          >
                            {entry.role}
                          </span>
                        </td>
                        <td className="mono">{entry.ip_address ?? "—"}</td>
                        <td>{formatIso(entry.timestamp)}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </section>
          </>
        )}

        {aiStatus && (
          <section className="info-card">
            <div className="card-heading">
              <Activity size={19} />
              <h2>Admin System &amp; AI Configuration Diagnostics</h2>
            </div>
            <div className="stack-strip no-border">
              <div className="stack-chip">
                <Database size={14} />
                <span>
                  Atlas DB: <strong>{aiStatus.database?.db_name}</strong> (
                  {aiStatus.database?.connected ? "Connected" : "Unreachable"})
                </span>
              </div>
              <div className="stack-chip">
                <Cpu size={14} />
                <span>
                  Gemini: <strong>{aiStatus.gemini?.model}</strong> (
                  {aiStatus.gemini?.configured ? "Key configured" : "API key placeholder"})
                </span>
              </div>
              <div className="stack-chip">
                <ScanText size={14} />
                <span>
                  Ollama Vision: <strong>{aiStatus.ollama?.model}</strong> (
                  {aiStatus.ollama?.reachable
                    ? aiStatus.ollama?.model_available
                      ? "Ready"
                      : "Online, model missing"
                    : "Offline"}
                  )
                </span>
              </div>
              <div className="stack-chip mono">
                {Number(aiStatus.gemini?.context_window ?? 0).toLocaleString()} ctx • $
                {aiStatus.gemini?.input_price_per_million}/$
                {aiStatus.gemini?.output_price_per_million} per 1M
              </div>
            </div>
          </section>
        )}
      </main>
    </div>
  );
}
