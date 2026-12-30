import { useMemo, useState } from "react";
import {
  CheckCircle2,
  FileText,
  KeyRound,
  Landmark,
  LogOut,
  Mic,
  RefreshCw,
  ScanText,
  ShieldCheck,
  UserCheck,
} from "lucide-react";
import { decodeJwtPayload } from "../api/authApi";
import { useAuth } from "../context/AuthContext";

const LANGUAGE_LABELS = {
  en: "English",
  hi: "Hindi",
  hinglish: "Hinglish",
};

const UPCOMING_MODULES = [
  {
    icon: FileText,
    title: "Statement Explainer",
    description:
      "Upload bank statement pages or screenshots to break down debits, minimum balance fees, and recurring charges.",
  },
  {
    icon: Landmark,
    title: "Loan & EMI Decoder",
    description:
      "Inspect loan offer documents to understand reducing vs flat rates, total interest payable, and hidden fees.",
  },
  {
    icon: ShieldCheck,
    title: "UPI Safety Coach",
    description:
      "Review payment screenshots and collect requests to spot phishing, fake QR tricks, and PIN-scam patterns.",
  },
  {
    icon: Mic,
    title: "Voice & Image Tutor",
    description:
      "Ask questions by voice and hear clear, calm audio explanations in your preferred language.",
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

  const claims = useMemo(() => decodeJwtPayload(token), [token]);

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
          <div>
            <div className="status-chip">
              <CheckCircle2 size={15} />
              <span>Authenticated via Bearer JWT</span>
            </div>
            <h1>Welcome, {user?.full_name}</h1>
            <p>
              Your authentication and JWT session layer are live. Only Login, Sign Up, and
              protected session verification are enabled in this phase before building the
              Statement, Loan, UPI Safety, Voice, and Document Image modules.
            </p>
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
              <h2>Planned Banking Tutor Workspace</h2>
              <p>
                Scoping guard: these core domain modules are intentionally reserved for Phase 2+.
              </p>
            </div>
            <span className="phase-badge">
              <ScanText size={14} /> Ready for Phase 2 Integration
            </span>
          </div>

          <div className="module-grid">
            {UPCOMING_MODULES.map((mod) => {
              const Icon = mod.icon;
              return (
                <div className="module-card" key={mod.title}>
                  <div className="module-top">
                    <div className="module-icon" aria-hidden="true">
                      <Icon size={18} />
                    </div>
                    <span className="planned-pill">Phase 2+</span>
                  </div>
                  <h3>{mod.title}</h3>
                  <p>{mod.description}</p>
                </div>
              );
            })}
          </div>
        </section>
      </main>
    </div>
  );
}
