// =====================================================================================
// AuthPage.tsx - THE LOG IN and REGISTER PAGES   (addresses: /login and /register)
//
// One file for both pages: mode="login" or mode="register" (see App.tsx).
//   left side : green panel with the title and 3 reasons to create an account
//   right side: the form (name only when registering, then email + password)
//
// After success the user is sent to "?next=..." (the page they wanted), or to /farms.
// Server requests: POST /auth/login  or  POST /auth/register  (through useAuth()).
// =====================================================================================
import { useState, type FormEvent } from "react";
import { Link, Navigate, useNavigate, useSearchParams } from "react-router-dom";
import { useTranslation } from "react-i18next";
import { useAuth } from "../auth/AuthContext";
import Icon from "../components/Icon";
import { ErrorBox } from "../components/Status";

/** Where to go after login. Only pages of this site are allowed (never another website). */
function safeNext(next: string | null): string {
  const isOurPage = next && next.startsWith("/") && !next.startsWith("//");
  return isOurPage ? next : "/farms";
}

export default function AuthPage({ mode }: { mode: "login" | "register" }) {
  const { t } = useTranslation();
  const { user, login, register } = useAuth();
  const [params] = useSearchParams();
  const navigate = useNavigate();
  const next = safeNext(params.get("next"));
  const isRegister = mode === "register";

  // what the user types in the form
  const [name, setName] = useState("");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState<unknown>(null);   // error from the server (wrong password...)
  const [busy, setBusy] = useState(false);              // true while waiting for the server

  // already logged in? go straight to the next page
  if (user) return <Navigate to={next} replace />;

  // When the form is sent: register or log in, then go to the next page.
  const submit = async (e: FormEvent) => {
    e.preventDefault();   // stop the browser from reloading the page
    setError(null);
    setBusy(true);
    try {
      if (isRegister) await register(name, email, password);
      else await login(email, password);
      navigate(next, { replace: true });
    } catch (err) {
      setError(err);
    } finally {
      setBusy(false);
    }
  };

  // link at the bottom: "No account? Register" / "Already have an account? Log in"
  const otherPage = isRegister ? "/login" : "/register";

  // the 3 reasons in the green panel: [icon, text]
  const perks: [string, string][] = [["farm", t("auth.perk1")], ["spark", t("auth.perk2")], ["eye", t("auth.perk3")]];

  return (
    <div className="max-w-5xl mx-auto grid overflow-hidden rounded-3xl shadow-lift lg:grid-cols-2 bg-white">
      {/* ---------- left: green panel */}
      <div className="bg-gradient-to-br from-brand-dark via-brand to-brand-mid text-white p-8 lg:p-10 flex flex-col justify-center">
        <span className="grid place-items-center h-14 w-14 rounded-2xl bg-white/15 ring-1 ring-white/25 mb-5"><Icon name="leaf" size={30} /></span>
        <h1 className="text-3xl font-bold">{t(isRegister ? "auth.registerTitle" : "auth.loginTitle")}</h1>
        <p className="text-white/80 mt-2">{t("auth.why")}</p>
        <ul className="mt-6 space-y-3">
          {perks.map(([icon, text], i) => (
            <li key={i} className="flex items-center gap-3"><span className="grid place-items-center h-9 w-9 rounded-xl bg-white/15"><Icon name={icon} /></span>{text}</li>
          ))}
        </ul>
      </div>

      {/* ---------- right: the form */}
      <form onSubmit={submit} className="p-8 lg:p-10 space-y-4">
        {/* name: only when registering */}
        {isRegister && (
          <label className="label">{t("auth.name")}
            <input required maxLength={80} value={name} onChange={(e) => setName(e.target.value)} className="input" autoComplete="name" />
          </label>
        )}
        <label className="label">{t("auth.email")}
          <input required type="email" value={email} onChange={(e) => setEmail(e.target.value)} dir="ltr" className="input" autoComplete="email" />
        </label>
        {/* password: at least 8 characters for a new account */}
        <label className="label">{t("auth.password")}
          <input required type="password" minLength={isRegister ? 8 : 1} value={password}
                 onChange={(e) => setPassword(e.target.value)} dir="ltr" className="input"
                 autoComplete={isRegister ? "new-password" : "current-password"} />
          {isRegister && <span className="text-xs text-black/50">{t("auth.passwordHint")}</span>}
        </label>

        {error != null && <ErrorBox error={error} />}

        <button type="submit" disabled={busy} className="btn-primary w-full py-3 text-base">
          {busy ? t("common.loading") : t(isRegister ? "auth.registerButton" : "auth.loginButton")}
        </button>
        <p className="text-sm text-center text-black/60">
          {t(isRegister ? "auth.haveAccount" : "auth.noAccount")}{" "}
          <Link className="text-brand font-semibold hover:underline" to={`${otherPage}?next=${encodeURIComponent(next)}`}>
            {t(isRegister ? "nav.login" : "nav.register")}
          </Link>
        </p>
      </form>
    </div>
  );
}
