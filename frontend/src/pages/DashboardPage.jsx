import { useEffect, useMemo, useState } from "react";
import { Link } from "react-router-dom";
import {
  CheckCircle2,
  Cpu,
  Database,
  FileSearch,
  FileText,
  KeyRound,
  Landmark,
  LogOut,
  MessageSquareText,
  Mic,
  RefreshCw,
  ScanText,
  Shield,
  ShieldCheck,
  UserCheck,
} from "lucide-react";
import { decodeJwtPayload, fetchAiStatus, fetchUserWorkspace } from "../api/authApi";
import { useAuth } from "../context/AuthContext";

const LANGUAGE_LABELS = {
  en: "English",
  hi: "Hindi",
  hinglish: "Hinglish",
};

const TUTOR_MODULES = [
  {
    icon: FileText,
    title: "Statement Explainer",
    to: "/tutor?tab=ask&topic=statements",
    description:
      "Break down bank statement debits, minimum balance fees, NACH auto-debits, and charges.",
  },
  {
    icon: Landmark,
    title: "Loan & EMI Decoder",
    to: "/tutor?tab=ask&topic=loans",
    description:
      "Understand reducing vs flat rates, total interest payable, processing fees, and EMI math.",
  },
  {
    icon: ShieldCheck,
    title: "UPI Safety Coach",
    to: "/tutor?tab=ask&topic=upi_safety",
    description:
      "Analyze suspicious collect requests, fake QR traps, and PIN-scam patterns safely.",
  },
  {
    icon: Mic,
    title: "Voice & Document Scanner",
    to: "/tutor?tab=image",
    description:
      "Upload statement/loan/UPI images or speak questions aloud in English, Hindi, or Hinglish.",
  },
  {
    icon: FileSearch,
    title: "Document RAG Q&A",
    to: "/tutor?tab=rag",
    description:
      "Upload PDF, CSV, text, or image banking documents, ingest chunks, and ask cited RAG questions.",
  },
  {
    icon: Cpu,
    title: "Local AI (Qwen3-VL)",
    to: "/tutor?tab=ollama",
    description:
      "Run private offline banking explanations & statement image checks locally via Ollama (qwen3-vl:2b-instruct).",
  },
];

function formatUnixTimestamp(ts) {
  if (!ts) return "—";
  return new Date(ts * 1000).toLocaleString();
}

function formatIsoTimestamp(iso) {
  if (!iso) return "—";
  return new Date(iso).toLocaleString();
}

export default function DashboardPage() {
  const { user, token, logout, verifySession } = useAuth();
  const [verifying, setVerifying] = useState(false);
  const [verifyMessage, setVerifyMessage] = useState("");
  const [verifyError, setVerifyError] = useState("");
  const [stackStatus, setStackStatus] = useState(null);
  const [workspaceAccess, setWorkspaceAccess] = useState(null);

  const isAdmin = user?.role === "admin";
  const claims = useMemo(() => decodeJwtPayload(token), [token]);

  useEffect(() => {
    if (!token) return;
    let cancelled = false;
    fetchUserWorkspace(token)
      .then((data) => {
        if (!cancelled) setWorkspaceAccess(data);
      })
      .catch(() => {});

    if (isAdmin) {
      fetchAiStatus(token)
        .then((data) => {
          if (!cancelled) setStackStatus(data);
        })
        .catch(() => {});
    } else {
      setStackStatus(null);
    }

    return () => {
      cancelled = true;
    };
  }, [token, isAdmin]);

  async function handleVerifyToken() {
    setVerifying(true);
    setVerifyMessage("");
    setVerifyError("");
    try {
      const freshProfile = await verifySession();
      setVerifyMessage(
        `JWT verified by Python backend (/api/auth/me) for ${freshProfile.email}.`
      );
    } catch (err) {
      setVerifyError(err.message || "JWT verification failed.");
    } finally {
      setVerifying(false);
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
            <span>Authenticated Learner Shell • Phase 1</span>
          </div>
        </div>

        <div className="topbar-actions">
          <span className={`role-pill ${isAdmin ? "role-admin" : "role-user"}`}>
            {isAdmin ? <Shield size={13} /> : <UserCheck size={13} />}
            <span>Role: {isAdmin ? "Admin" : "User"}</span>
          </span>
          <Link to="/tutor" className="admin-nav-btn">
            <MessageSquareText size={15} />
            <span>Banking Tutor</span>
          </Link>
          {isAdmin && (
            <Link to="/admin" className="admin-nav-btn">
              <Shield size={15} />
              <span>Admin Console</span>
            </Link>
          )}
          <span className="lang-pill">
            Language: {LANGUAGE_LABELS[user?.preferred_language] ?? user?.preferred_language}
          </span>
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
                <CheckCircle2 size={15} />
                <span>Authenticated via Bearer JWT</span>
              </div>
              <h1>Welcome, {user?.full_name}</h1>
              <p>
                Your JWT session and MongoDB Atlas profile are active. Launch the Money-Smart
                Banking Tutor studio to ask questions, analyze Statement/Loan/UPI document images,
                or speak voice questions.
              </p>
            </div>
            <Link to="/tutor" className="banner-refresh-btn link-reset">
              <MessageSquareText size={15} />
              <span>Open Banking Tutor</span>
            </Link>
          </div>
        </section>

        <section className="dashboard-grid">
          <article className="info-card">
            <div className="card-heading">
              <UserCheck size={19} />
              <h2>Learner Profile</h2>
            </div>
            <dl className="meta-list">
              <div>
                <dt>User ID</dt>
                <dd className="mono truncate" title={user?.id ?? ""}>
                  {user?.id ?? "—"}
                </dd>
              </div>
              <div>
                <dt>Full Name</dt>
                <dd>{user?.full_name}</dd>
              </div>
              <div>
                <dt>Email</dt>
                <dd>{user?.email}</dd>
              </div>
              <div>
                <dt>Role</dt>
                <dd>
                  <span className={`role-pill ${isAdmin ? "role-admin" : "role-user"}`}>
                    {user?.role ?? "user"}
                  </span>
                </dd>
              </div>
              <div>
                <dt>Tutor Language</dt>
                <dd>{LANGUAGE_LABELS[user?.preferred_language] ?? user?.preferred_language}</dd>
              </div>
              <div>
                <dt>Last Login</dt>
                <dd>{formatIsoTimestamp(user?.last_login_at)}</dd>
              </div>
              <div>
                <dt>Login Count</dt>
                <dd className="mono">{user?.login_count ?? 1}</dd>
              </div>
            </dl>
          </article>

          <article className="info-card">
            <div className="card-heading">
              <KeyRound size={19} />
              <h2>Active JWT Session</h2>
            </div>
            <dl className="meta-list">
              <div>
                <dt>Auth Scheme</dt>
                <dd className="mono">Authorization: Bearer &lt;JWT&gt;</dd>
              </div>
              <div>
                <dt>Subject (sub)</dt>
                <dd className="mono">{claims?.sub ?? "—"}</dd>
              </div>
              <div>
                <dt>Token ID (jti)</dt>
                <dd className="mono truncate" title={claims?.jti ?? ""}>
                  {claims?.jti ?? "—"}
                </dd>
              </div>
              <div>
                <dt>Role Claim (role)</dt>
                <dd className="mono">{claims?.role ?? "—"}</dd>
              </div>
              <div>
                <dt>Issued At (iat)</dt>
                <dd>{formatUnixTimestamp(claims?.iat)}</dd>
              </div>
              <div>
                <dt>Expires At (exp)</dt>
                <dd>{formatUnixTimestamp(claims?.exp)}</dd>
              </div>
            </dl>

            <div className="verify-actions">
              <button
                type="button"
                className="outline-btn"
                onClick={handleVerifyToken}
                disabled={verifying}
              >
                <RefreshCw size={15} className={verifying ? "spin" : ""} />
                <span>{verifying ? "Verifying..." : "Verify JWT with Backend"}</span>
              </button>

              {verifyMessage && (
                <p className="inline-feedback success" role="status">
                  {verifyMessage}
                </p>
              )}
              {verifyError && (
                <p className="inline-feedback error" role="alert">
                  {verifyError}
                </p>
              )}
            </div>
          </article>
        </section>

        <section className="roadmap-section">
          <div className="roadmap-header">
            <div>
              <h2>Money-Smart Banking Tutor Modules</h2>
              <p>
                Jump directly into Statements, Loans, UPI Safety, Document Images, or Voice Tutor.
              </p>
            </div>
            <Link to="/tutor" className="phase-badge link-reset">
              <ScanText size={14} /> Launch Studio
            </Link>
          </div>

          <div className="module-grid">
            {TUTOR_MODULES.map((mod) => {
              const Icon = mod.icon;
              return (
                <Link className="module-card module-link-card" key={mod.title} to={mod.to}>
                  <div className="module-top">
                    <div className="module-icon" aria-hidden="true">
                      <Icon size={18} />
                    </div>
                    <span className="planned-pill">Open</span>
                  </div>
                  <h3>{mod.title}</h3>
                  <p>{mod.description}</p>
                </Link>
              );
            })}
          </div>

          {workspaceAccess && (
            <div className="stack-strip" aria-label="Role permissions">
              <div className="stack-chip">
                <ShieldCheck size={14} />
                <span>
                  Active Permissions:{" "}
                  <strong className="mono">{workspaceAccess.permissions.join(", ")}</strong>
                </span>
              </div>
            </div>
          )}

          {stackStatus && (
            <div className="stack-strip" aria-label="Configured backend and AI stack">
              <div className="stack-chip">
                <Database size={14} />
                <span>
                  Atlas DB: <strong>{stackStatus.database?.db_name}</strong>
                </span>
              </div>
              <div className="stack-chip">
                <Cpu size={14} />
                <span>
                  Gemini: <strong>{stackStatus.gemini?.model}</strong> (
                  {stackStatus.gemini?.configured ? "Key configured" : "API key placeholder"})
                </span>
              </div>
              <div className="stack-chip">
                <ScanText size={14} />
                <span>
                  Ollama Vision: <strong>{stackStatus.ollama?.model}</strong> (
                  {stackStatus.ollama?.reachable
                    ? stackStatus.ollama?.model_available
                      ? "Ready"
                      : "Online, model missing"
                    : "Offline"}
                  )
                </span>
              </div>
              <div className="stack-chip mono">
                {Number(stackStatus.gemini?.context_window ?? 0).toLocaleString()} ctx • $
                {stackStatus.gemini?.input_price_per_million}/$
                {stackStatus.gemini?.output_price_per_million} per 1M
              </div>
            </div>
          )}
        </section>
      </main>
    </div>
  );
}
