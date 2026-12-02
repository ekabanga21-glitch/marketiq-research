import { useEffect, useState } from "react";
import { Link, Navigate } from "react-router-dom";
import { SignIn, SignUp } from "@clerk/react";
import { API } from "@/lib/api";
import { Lock, ShieldCheck } from "lucide-react";

function useOwnerSetupOpen() {
  const [open, setOpen] = useState(null);
  useEffect(() => {
    fetch(`${API}/auth/registration`).then((r) => r.json()).then((d) => setOpen(!!d.owner_setup_open)).catch(() => setOpen(false));
  }, []);
  return open;
}

function AuthLayout({ testId, eyebrow, note, children }) {
  return (
    <div className="flex min-h-screen bg-mq-bg text-mq-text" data-testid={testId}>
      <aside className="hidden w-[420px] shrink-0 flex-col justify-between border-r border-mq-line bg-mq-sidebar p-10 lg:flex">
        <div>
          <div className="flex items-center gap-2">
            <div className="flex h-7 w-7 items-center justify-center rounded-[3px] bg-mq-accent font-mono text-xs font-semibold text-white">IQ</div>
            <span className="text-lg font-semibold tracking-tight">MarketIQ</span>
          </div>
          <p className="mq-eyebrow mt-10">Private research terminal</p>
          <p className="mt-3 text-sm leading-relaxed text-mq-muted">
            Single-owner financial intelligence workspace. Every session is verified on the server against the configured owner identity.
          </p>
        </div>
        <ul className="space-y-3 text-xs text-mq-muted">
          <li className="flex items-center gap-2"><ShieldCheck className="h-4 w-4 text-mq-pos" aria-hidden="true" /> Owner-only access, enforced by the backend</li>
          <li className="flex items-center gap-2"><Lock className="h-4 w-4 text-mq-accent" aria-hidden="true" /> API keys stay server-side, never in the browser</li>
          <li className="font-mono text-[10px] uppercase tracking-[0.08em]">Informational use only · Not investment advice</li>
        </ul>
      </aside>
      <main className="flex flex-1 flex-col items-center justify-center gap-5 px-4 py-10">
        <div className="max-w-[400px] text-center">
          <p className="mq-eyebrow">{eyebrow}</p>
          <p className="mt-2 text-xs text-mq-muted" data-testid="auth-owner-notice">{note}</p>
        </div>
        {children}
      </main>
    </div>
  );
}

export function SignInPage() {
  const setupOpen = useOwnerSetupOpen();
  return (
    <AuthLayout testId="sign-in-page" eyebrow="Owner authentication"
      note="Registration is closed. Forgotten your password? Use “Forgot password” after entering your email.">
      <SignIn routing="path" path="/sign-in" />
      {setupOpen && (
        <Link to="/sign-up" className="text-xs text-mq-accent hover:underline" data-testid="owner-setup-link">
          First-time owner setup (owner account not created in this environment yet)
        </Link>
      )}
    </AuthLayout>
  );
}

// Available only until the owner account exists in the current environment (e.g. a fresh production deployment).
export function OwnerSetupPage() {
  const setupOpen = useOwnerSetupOpen();
  if (setupOpen === null) return null;
  if (!setupOpen) return <Navigate to="/sign-in" replace />;
  return (
    <AuthLayout testId="owner-setup-page" eyebrow="First-time owner setup"
      note="Only the configured owner email can register. This page closes automatically once the owner account exists.">
      <SignUp routing="path" path="/sign-up" signInUrl="/sign-in" />
    </AuthLayout>
  );
}
