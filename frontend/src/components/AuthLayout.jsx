import { Link } from "react-router-dom";
import {
  FileText,
  Landmark,
  Mic,
  ScanText,
  ShieldCheck,
  KeyRound,
} from "lucide-react";

const PILLARS = [
  {
    icon: FileText,
    title: "Statements Explained",
    desc: "Understand debits, bank fees, and balance changes in plain language.",
  },
  {
    icon: Landmark,
    title: "Loan Clarity",
    desc: "Decode EMI schedules, interest costs, and hidden charges before signing.",
  },
  {
    icon: ShieldCheck,
    title: "UPI Safety Shield",
    desc: "Spot fake QR traps, collect-request scams, and unsafe payment links.",
  },
];

export default function AuthLayout({ mode, title, subtitle, children }) {
  return (
    <div className="auth-shell">
      <aside className="brand-panel">
        <div className="brand-top">
          <div className="brand-badge">
            <ShieldCheck size={15} />
            <span>Financial Literacy • Phase 1 Auth</span>
          </div>

          <div className="brand-logo-row">
            <div className="brand-mark" aria-hidden="true">
              <Landmark size={24} />
            </div>
            <div>
              <h1 className="brand-name">Money-Smart Banking Tutor</h1>
              <p className="brand-tagline">
                Explaining Statements, Loans and UPI Safety Through Voice and Document Images
              </p>
            </div>
          </div>

          <div className="pillar-list">
            {PILLARS.map((pillar) => {
              const Icon = pillar.icon;
              return (
                <div className="pillar-item" key={pillar.title}>
                  <div className="pillar-icon" aria-hidden="true">
                    <Icon size={18} />
                  </div>
                  <div>
                    <h3>{pillar.title}</h3>
                    <p>{pillar.desc}</p>
                  </div>
                </div>
              );
            })}
          </div>
        </div>

        <div className="brand-footer">
          <div className="modality-chips">
            <span className="modality-chip">
              <Mic size={14} /> Voice Guidance (Coming Soon)
            </span>
            <span className="modality-chip">
              <ScanText size={14} /> Document Images (Coming Soon)
            </span>
          </div>
          <p className="security-caption">
            <KeyRound size={14} />
            <span>Protected by signed JWT bearer sessions &amp; bcrypt password hashing.</span>
          </p>
        </div>
      </aside>

      <main className="auth-main">
        <div className="auth-card">
          <div className="auth-tabs" role="tablist" aria-label="Authentication mode">
            <Link
              to="/login"
              role="tab"
              aria-selected={mode === "login"}
              className={`auth-tab ${mode === "login" ? "active" : ""}`}
            >
              Log In
            </Link>
            <Link
              to="/signup"
              role="tab"
              aria-selected={mode === "signup"}
              className={`auth-tab ${mode === "signup" ? "active" : ""}`}
            >
              Sign Up
            </Link>
          </div>

          <header className="auth-card-header">
            <h2>{title}</h2>
            <p>{subtitle}</p>
          </header>

          {children}
        </div>
      </main>
    </div>
  );
}
