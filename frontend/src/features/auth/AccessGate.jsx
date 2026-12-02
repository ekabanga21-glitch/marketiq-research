import { useClerk } from "@clerk/react";
import { ShieldAlert, Loader2 } from "lucide-react";
import { Button } from "@/components/ui/button";
import { useWorkspace } from "@/context/WorkspaceContext";
import { errorMessage } from "@/lib/api";

function Centered({ children, testId }) {
  return <div className="flex min-h-screen items-center justify-center bg-mq-bg px-4 text-mq-text" data-testid={testId}>{children}</div>;
}

export default function AccessGate({ children }) {
  const { me } = useWorkspace();
  const { signOut } = useClerk();

  if (me.isLoading) {
    return (
      <Centered testId="access-verifying">
        <div className="flex items-center gap-2 font-mono text-xs uppercase tracking-[0.08em] text-mq-muted">
          <Loader2 className="h-4 w-4 animate-spin" aria-hidden="true" /> Verifying owner identity
        </div>
      </Centered>
    );
  }

  if (me.isError) {
    const denied = me.error?.response?.status === 403;
    return (
      <Centered testId={denied ? "access-denied" : "access-error"}>
        <div className="mq-panel max-w-md p-6">
          <ShieldAlert className="h-6 w-6 text-mq-neg" aria-hidden="true" />
          <h1 className="mt-3 text-lg font-semibold">{denied ? "Access denied" : "Unable to verify access"}</h1>
          <p className="mt-2 text-sm text-mq-muted">
            {denied ? "MarketIQ is a private, single-owner workspace. This account is not authorized." : errorMessage(me.error)}
          </p>
          <div className="mt-5 flex gap-2">
            <Button data-testid="access-sign-out-button" variant="secondary" onClick={() => signOut()}>Sign out</Button>
            {!denied && <Button data-testid="access-retry-button" onClick={() => me.refetch()}>Retry</Button>}
          </div>
        </div>
      </Centered>
    );
  }

  return children;
}
