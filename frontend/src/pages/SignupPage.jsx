import { useMemo, useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import {
  AlertCircle,
  ArrowRight,
  CheckCircle2,
  Circle,
  Eye,
  EyeOff,
  Globe,
  KeyRound,
  Lock,
  Mail,
  Shield,
  User,
} from "lucide-react";
import AuthLayout from "../components/AuthLayout";
import { useAuth } from "../context/AuthContext";

const LANGUAGE_OPTIONS = [
  { value: "en", label: "English" },
  { value: "hi", label: "Hindi (हिन्दी)" },
  { value: "hinglish", label: "Hinglish" },
];

export default function SignupPage() {
  const navigate = useNavigate();
  const { signup, clearNotice } = useAuth();

  const [fullName, setFullName] = useState("");
  const [email, setEmail] = useState("");
  const [preferredLanguage, setPreferredLanguage] = useState("en");
  const [role, setRole] = useState("user");
  const [adminInviteCode, setAdminInviteCode] = useState("");
  const [password, setPassword] = useState("");
  const [confirmPassword, setConfirmPassword] = useState("");
  const [showPassword, setShowPassword] = useState(false);
  const [error, setError] = useState("");
  const [submitting, setSubmitting] = useState(false);

  const checks = useMemo(() => {
    return {
      minLength: password.length >= 8 && new TextEncoder().encode(password).length <= 72,
      hasLetter: /\p{L}/u.test(password),
      hasDigit: /\d/.test(password),
      matches: Boolean(password) && password === confirmPassword,
    };
  }, [password, confirmPassword]);

  async function handleSubmit(event) {
    event.preventDefault();
    setError("");
    clearNotice();

    const trimmedName = fullName.trim().replace(/\s+/g, " ");
    const trimmedEmail = email.trim();

    if (trimmedName.length < 2) {
      setError("Please enter your full name (at least 2 characters).");
      return;
    }
    if (!trimmedEmail || !/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(trimmedEmail)) {
      setError("Please enter a valid email address.");
      return;
    }
    if (!checks.minLength || !checks.hasLetter || !checks.hasDigit) {
      setError("Password must be 8–72 characters and include at least one letter and one number.");
      return;
    }
    if (!checks.matches) {
      setError("Passwords do not match. Please re-enter to confirm.");
      return;
    }
    if (role === "admin" && !adminInviteCode.trim()) {
      setError("Please enter the Admin Invite Code to register as an Admin.");
      return;
    }

    setSubmitting(true);
    try {
      await signup({
        fullName: trimmedName,
        email: trimmedEmail,
        password,
        preferredLanguage,
        role,
        adminInviteCode: adminInviteCode.trim(),
      });
      navigate(role === "admin" ? "/admin" : "/dashboard", { replace: true });
    } catch (err) {
      setError(err.message || "Could not create your account. Please try again.");
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <AuthLayout
      mode="signup"
      title="Create your learner account"
      subtitle="Register once to receive your personal JWT session for the Banking Tutor workspace."
    >
      {error && (
        <div className="alert alert-error" role="alert">
          <AlertCircle size={18} />
          <span>{error}</span>
        </div>
      )}

      <form className="auth-form" onSubmit={handleSubmit} noValidate>
        <div className="field-group">
          <label htmlFor="signup-name">Full name</label>
          <div className="input-wrap">
            <User size={17} className="input-icon" aria-hidden="true" />
            <input
              id="signup-name"
              name="fullName"
              type="text"
              autoComplete="name"
              placeholder="e.g. Asha Verma"
              value={fullName}
              onChange={(e) => setFullName(e.target.value)}
              disabled={submitting}
              required
            />
          </div>
        </div>

        <div className="field-row">
          <div className="field-group">
            <label htmlFor="signup-email">Email address</label>
            <div className="input-wrap">
              <Mail size={17} className="input-icon" aria-hidden="true" />
              <input
                id="signup-email"
                name="email"
                type="email"
                autoComplete="email"
                placeholder="you@example.com"
                value={email}
                onChange={(e) => setEmail(e.target.value)}
                disabled={submitting}
                required
              />
            </div>
          </div>

          <div className="field-group">
            <label htmlFor="signup-language">Tutor language</label>
            <div className="input-wrap">
              <Globe size={17} className="input-icon" aria-hidden="true" />
              <select
                id="signup-language"
                name="preferredLanguage"
                value={preferredLanguage}
                onChange={(e) => setPreferredLanguage(e.target.value)}
                disabled={submitting}
              >
                {LANGUAGE_OPTIONS.map((option) => (
                  <option key={option.value} value={option.value}>
                    {option.label}
                  </option>
                ))}
              </select>
            </div>
          </div>
        </div>

        <div className="field-group">
          <label>Account role</label>
          <div className="role-selector" role="radiogroup" aria-label="Account role">
            <button
              type="button"
              role="radio"
              aria-checked={role === "user"}
              className={`role-option ${role === "user" ? "selected" : ""}`}
              onClick={() => setRole("user")}
              disabled={submitting}
            >
              <User size={15} />
              <span>User (Learner)</span>
            </button>
            <button
              type="button"
              role="radio"
              aria-checked={role === "admin"}
              className={`role-option ${role === "admin" ? "selected" : ""}`}
              onClick={() => setRole("admin")}
              disabled={submitting}
            >
              <Shield size={15} />
              <span>Admin</span>
            </button>
          </div>
        </div>

        {role === "admin" && (
          <div className="field-group">
            <label htmlFor="signup-invite-code">Admin invite code</label>
            <div className="input-wrap">
              <KeyRound size={17} className="input-icon" aria-hidden="true" />
              <input
                id="signup-invite-code"
                name="adminInviteCode"
                type="password"
                autoComplete="off"
                placeholder="Enter admin_invite_code from backend/.env"
                value={adminInviteCode}
                onChange={(e) => setAdminInviteCode(e.target.value)}
                disabled={submitting}
                required
              />
            </div>
          </div>
        )}

        <div className="field-group">
          <label htmlFor="signup-password">Password</label>
          <div className="input-wrap">
            <Lock size={17} className="input-icon" aria-hidden="true" />
            <input
              id="signup-password"
              name="password"
              type={showPassword ? "text" : "password"}
              autoComplete="new-password"
              placeholder="Create a strong password"
              value={password}
              onChange={(e) => setPassword(e.target.value)}
              disabled={submitting}
              required
            />
            <button
              type="button"
              className="password-toggle"
              onClick={() => setShowPassword((prev) => !prev)}
              aria-label={showPassword ? "Hide password" : "Show password"}
            >
              {showPassword ? <EyeOff size={17} /> : <Eye size={17} />}
            </button>
          </div>
        </div>

        <div className="field-group">
          <label htmlFor="signup-confirm-password">Confirm password</label>
          <div className="input-wrap">
            <Lock size={17} className="input-icon" aria-hidden="true" />
            <input
              id="signup-confirm-password"
              name="confirmPassword"
              type={showPassword ? "text" : "password"}
              autoComplete="new-password"
              placeholder="Re-enter your password"
              value={confirmPassword}
              onChange={(e) => setConfirmPassword(e.target.value)}
              disabled={submitting}
              required
            />
          </div>
        </div>

        <ul className="password-checklist" aria-label="Password requirements">
          <li className={checks.minLength ? "met" : ""}>
            {checks.minLength ? <CheckCircle2 size={14} /> : <Circle size={14} />}
            <span>8–72 characters</span>
          </li>
          <li className={checks.hasLetter ? "met" : ""}>
            {checks.hasLetter ? <CheckCircle2 size={14} /> : <Circle size={14} />}
            <span>Contains a letter</span>
          </li>
          <li className={checks.hasDigit ? "met" : ""}>
            {checks.hasDigit ? <CheckCircle2 size={14} /> : <Circle size={14} />}
            <span>Contains a number</span>
          </li>
          <li className={checks.matches ? "met" : ""}>
            {checks.matches ? <CheckCircle2 size={14} /> : <Circle size={14} />}
            <span>Passwords match</span>
          </li>
        </ul>

        <button type="submit" className="primary-btn" disabled={submitting}>
          <span>{submitting ? "Creating account..." : "Create learner account"}</span>
          <ArrowRight size={17} />
        </button>
      </form>

      <p className="auth-switch-hint">
        Already have an account?{" "}
        <Link to="/login" className="text-link">
          Sign in here
        </Link>
      </p>
    </AuthLayout>
  );
}
