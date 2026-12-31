import { useEffect, useMemo, useState } from "react";
import { Link } from "react-router-dom";
import {
  ArrowRight,
  ChevronDown,
  Cpu,
  Database,
  FileImage,
  FileSearch,
  FileText,
  Globe,
  KeyRound,
  Landmark,
  LogOut,
  MessageSquareText,
  Mic,
  RefreshCw,
  ScanText,
  Shield,
  ShieldAlert,
  ShieldCheck,
  Sparkles,
  UserCheck,
} from "lucide-react";
import { decodeJwtPayload, fetchAiStatus, fetchUserWorkspace } from "../api/authApi";
import { LANGUAGE_OPTIONS, getLanguageLabel } from "../constants/languages";
import { useAuth } from "../context/AuthContext";

const TUTOR_MODULES = [
  {
    icon: FileText,
    badge: "Ask & Stream",
    title: "Statement Explainer",
    to: "/tutor?tab=ask&topic=statements",
    description:
      "Understand debits, minimum balance charges, NACH auto-debits, IMPS/NEFT entries, and hidden fees.",
  },
  {
    icon: Landmark,
    badge: "EMI & Rates",
    title: "Loan & EMI Decoder",
    to: "/tutor?tab=ask&topic=loans",
    description:
      "Compare flat vs reducing interest rates, total repayment cost, processing fees, and prepayment rules.",
  },
  {
    icon: ShieldCheck,
    badge: "Scam Shield",
    title: "UPI Safety Coach",
    to: "/tutor?tab=ask&topic=upi_safety",
    description:
      "Spot fake collect requests, QR-to-receive traps, screen-sharing scams, and unsafe payment links.",
  },
  {
    icon: FileImage,
    badge: "Vision & Voice",
    title: "Document & Voice Tutor",
    to: "/tutor?tab=image",
    description:
      "Upload statement, loan, or UPI screenshots or ask spoken questions in your preferred Indian language.",
  },
  {
    icon: FileSearch,
    badge: "Cited RAG",
    title: "Document RAG Q&A",
    to: "/tutor?tab=rag",
    description:
      "Upload PDF, CSV, text, or image banking documents, index chunks, and get citation-backed answers.",
  },
  {
    icon: Cpu,
    badge: "Local • $0.00",
    title: "Local AI (Qwen3-VL)",
    to: "/tutor?tab=ollama",
    description:
      "Run private offline banking explanations & screenshot checks directly via local Ollama.",
  },
];

const QUICK_STARTERS = [
  {
    icon: FileText,
    tag: "Bank Statements",
    title: "Decode NACH & AMB charges",
    prompt:
      "What do 'NACH debit', 'IMPS', and 'AMB non-maintenance charge' mean on my bank statement?",
    to:
      "/tutor?tab=ask&topic=statements&q=" +
      encodeURIComponent(
        "What do 'NACH debit', 'IMPS', and 'AMB non-maintenance charge' mean on my bank statement?"
      ),
  },
  {
    icon: Landmark,
    tag: "Loans & EMIs",
    title: "Flat vs Reducing interest",
    prompt:
      "Explain the difference between a 10% flat interest rate and a 10% reducing balance loan.",
    to:
      "/tutor?tab=ask&topic=loans&q=" +
      encodeURIComponent(
        "Explain the difference between a 10% flat interest rate and a 10% reducing balance loan."
      ),
  },
  {
    icon: ShieldAlert,
    tag: "UPI Safety",
    title: "Never enter PIN to receive money",
    prompt:
      "Someone sent a UPI collect request saying I must enter my UPI PIN to receive cashback. Is this safe?",
    to:
      "/tutor?tab=ask&topic=upi_safety&q=" +
      encodeURIComponent(
        "Someone sent a UPI collect request saying I must enter my UPI PIN to receive cashback. Is this safe?"
      ),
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
  const { user, token, logout, verifySession, changePreferredLanguage } = useAuth();
  const [verifying, setVerifying] = useState(false);
  const [verifyMessage, setVerifyMessage] = useState("");
  const [verifyError, setVerifyError] = useState("");
  const [langSaving, setLangSaving] = useState(false);
  const [langFeedback, setLangFeedback] = useState("");
  const [langError, setLangError] = useState("");
  const [stackStatus, setStackStatus] = useState(null);
  const [workspaceAccess, setWorkspaceAccess] = useState(null);

  const isAdmin = user?.role === "admin";
  const claims = useMemo(() => decodeJwtPayload(token), [token]);
  const activeLanguageLabel = getLanguageLabel(user?.preferred_language ?? "en");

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
      setVerifyMessage(`Session verified cleanly for ${freshProfile.email}.`);
    } catch (err) {
      setVerifyError(err.message || "Session verification failed.");
    } finally {
      setVerifying(false);
    }
  }

  async function handleLanguageChange(event) {
    const nextLang = event.target.value;
    setLangSaving(true);
    setLangFeedback("");
    setLangError("");
    try {
      await changePreferredLanguage(nextLang);
      setLangFeedback(`Saved: ${getLanguageLabel(nextLang)}`);
    } catch (err) {
      setLangError(err.message || "Could not update tutor language.");
    } finally {
      setLangSaving(false);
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
            <span>Statements, Loans &amp; UPI Safety • Multilingual AI Tutor</span>
          </div>
        </div>

        <div className="topbar-actions">
          <label className="lang-switch-pill" htmlFor="home-language-select">
            <Globe size={14} aria-hidden="true" />
            <span>Language:</span>
            <select
              id="home-language-select"
              aria-label="Tutor language"
              value={user?.preferred_language ?? "en"}
              onChange={handleLanguageChange}
              disabled={langSaving}
            >
              {LANGUAGE_OPTIONS.map((option) => (
                <option key={option.value} value={option.value}>
                  {option.label}
                </option>
              ))}
            </select>
          </label>

          <Link to="/tutor" className="admin-nav-btn">
            <MessageSquareText size={15} />
            <span>Open Tutor</span>
          </Link>

          {isAdmin && (
            <Link to="/admin" className="admin-nav-btn">
              <Shield size={15} />
              <span>Admin Console</span>
            </Link>
          )}

          <span className={`role-pill ${isAdmin ? "role-admin" : "role-user"}`}>
            {isAdmin ? <Shield size={13} /> : <UserCheck size={13} />}
            <span>{isAdmin ? "Admin" : "User"}</span>
          </span>

          <button type="button" className="secondary-btn" onClick={logout}>
            <LogOut size={16} />
            <span>Sign out</span>
          </button>
        </div>
      </header>

      <main className="dashboard-content">
        {/* HERO SECTION */}
        <section className="home-hero">
          <div className="home-hero-grid">
            <div className="home-hero-copy">
              <div className="status-chip">
                <Sparkles size={14} />
                <span>Explaining in {activeLanguageLabel}</span>
              </div>
              <h1>Welcome back, {user?.full_name}</h1>
              <p>
                Get plain-language guidance on bank statements, loan EMIs, and UPI safety using
                text, voice, document screenshots, or your own uploaded PDFs.
              </p>

              <div className="hero-cta-row">
                <Link to="/tutor?tab=ask" className="hero-primary-cta link-reset">
                  <MessageSquareText size={16} />
                  <span>Ask Banking Tutor</span>
                </Link>
                <Link to="/tutor?tab=image" className="banner-refresh-btn link-reset">
                  <ScanText size={15} />
                  <span>Scan Document</span>
                </Link>
                <Link to="/tutor?tab=voice" className="banner-refresh-btn link-reset">
                  <Mic size={15} />
                  <span>Voice Tutor</span>
                </Link>
                <Link to="/tutor?tab=rag" className="banner-refresh-btn link-reset">
                  <FileSearch size={15} />
                  <span>Document RAG</span>
                </Link>
              </div>
            </div>

            <aside className="hero-summary-panel" aria-label="Workspace capabilities">
              <div className="hero-stat-item">
                <span className="hero-stat-kicker">Language Coverage</span>
                <strong>33 Indian &amp; Tutor Languages</strong>
                <small>Switch anytime from the top bar</small>
              </div>
              <div className="hero-stat-item">
                <span className="hero-stat-kicker">Core Topics</span>
                <strong>Statements • Loans • UPI</strong>
                <small>Beginner-friendly scam &amp; fee checks</small>
              </div>
              <div className="hero-stat-item">
                <span className="hero-stat-kicker">AI Engines &amp; Architecture</span>
                <strong>Gemini + RAG + Qwen3-VL</strong>
                <Link to="/tutor?tab=transformer" className="hero-stat-link">
                  <span>Inspect Transformer Architecture</span>
                  <ArrowRight size={13} />
                </Link>
              </div>
            </aside>
          </div>
        </section>

        {/* CORE BANKING TUTOR MODULES */}
        <section className="home-section">
          <div className="roadmap-header">
            <div>
              <h2>Banking Tutor Studio</h2>
              <p>Choose a tool to inspect a document, ask a question, or run offline local AI.</p>
            </div>
            <Link to="/tutor" className="phase-badge link-reset">
              <span>Full Studio</span>
              <ArrowRight size={14} />
            </Link>
          </div>

          <div className="home-module-grid">
            {TUTOR_MODULES.map((mod) => {
              const Icon = mod.icon;
              return (
                <Link className="module-card module-link-card home-module-card" key={mod.title} to={mod.to}>
                  <div className="module-top">
                    <div className="module-icon" aria-hidden="true">
                      <Icon size={18} />
                    </div>
                    <span className="planned-pill">{mod.badge}</span>
                  </div>
                  <h3>{mod.title}</h3>
                  <p>{mod.description}</p>
                  <div className="module-card-cta">
                    <span>Open tool</span>
                    <ArrowRight size={14} />
                  </div>
                </Link>
              );
            })}
          </div>
        </section>

        {/* QUICK STARTER PROMPTS */}
        <section className="home-section">
          <div className="roadmap-header">
            <div>
              <h2>Popular Questions &amp; Safety Checks</h2>
              <p>Click any common banking topic to open it pre-filled in the tutor.</p>
            </div>
          </div>

          <div className="quick-starter-grid">
            {QUICK_STARTERS.map((item) => {
              const Icon = item.icon;
              return (
                <Link className="quick-starter-card link-reset" key={item.title} to={item.to}>
                  <div className="quick-starter-head">
                    <span className="event-pill">{item.tag}</span>
                    <Icon size={16} className="quick-starter-icon" aria-hidden="true" />
                  </div>
                  <h3>{item.title}</h3>
                  <p>&ldquo;{item.prompt}&rdquo;</p>
                </Link>
              );
            })}
          </div>
        </section>

        {/* ACCOUNT & SESSION SUMMARY */}
        <section className="dashboard-grid">
          <article className="info-card">
            <div className="card-heading">
              <UserCheck size={19} />
              <h2>Account &amp; Preferences</h2>
            </div>
            <dl className="meta-list">
              <div>
                <dt>Name</dt>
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
                <dd>
                  <select
                    className="profile-lang-select"
                    aria-label="Profile tutor language"
                    value={user?.preferred_language ?? "en"}
                    onChange={handleLanguageChange}
                    disabled={langSaving}
                  >
                    {LANGUAGE_OPTIONS.map((option) => (
                      <option key={option.value} value={option.value}>
                        {option.label}
                      </option>
                    ))}
                  </select>
                </dd>
              </div>
              {langFeedback && (
                <div>
                  <dt>Preference Status</dt>
                  <dd className="inline-feedback success">{langFeedback}</dd>
                </div>
              )}
              {langError && (
                <div>
                  <dt>Error</dt>
                  <dd className="inline-feedback error">{langError}</dd>
                </div>
              )}
              <div>
                <dt>Last Login</dt>
                <dd>{formatIsoTimestamp(user?.last_login_at)}</dd>
              </div>
              <div>
                <dt>Total Sign-ins</dt>
                <dd className="mono">{user?.login_count ?? 1}</dd>
              </div>
            </dl>
          </article>

          <article className="info-card">
            <div className="card-heading">
              <KeyRound size={19} />
              <h2>Security &amp; Session</h2>
            </div>
            <dl className="meta-list">
              <div>
                <dt>Session Status</dt>
                <dd className="inline-feedback success">Active Bearer JWT</dd>
              </div>
              <div>
                <dt>Session Expires</dt>
                <dd>{formatUnixTimestamp(claims?.exp)}</dd>
              </div>
              {workspaceAccess && (
                <div>
                  <dt>Access Scope</dt>
                  <dd className="mono">{workspaceAccess.permissions.join(", ")}</dd>
                </div>
              )}
            </dl>

            <details className="tech-details">
              <summary>
                <ChevronDown size={15} />
                <span>Technical session details (ID, sub, jti, iat)</span>
              </summary>
              <dl className="meta-list tech-details-body">
                <div>
                  <dt>User ID</dt>
                  <dd className="mono truncate" title={user?.id ?? ""}>
                    {user?.id ?? "—"}
                  </dd>
                </div>
                <div>
                  <dt>Subject (sub)</dt>
                  <dd className="mono truncate" title={claims?.sub ?? ""}>
                    {claims?.sub ?? "—"}
                  </dd>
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
              </dl>
            </details>

            <div className="verify-actions">
              <button
                type="button"
                className="outline-btn"
                onClick={handleVerifyToken}
                disabled={verifying}
              >
                <RefreshCw size={15} className={verifying ? "spin" : ""} />
                <span>{verifying ? "Verifying..." : "Verify Active Session"}</span>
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

        {stackStatus && (
          <section className="roadmap-section">
            <div className="card-heading">
              <Cpu size={19} />
              <h2>Admin Backend &amp; AI Diagnostics</h2>
            </div>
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
          </section>
        )}
      </main>
    </div>
  );
}
