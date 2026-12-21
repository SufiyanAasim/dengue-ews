import { ApiError } from "../api/client";

export function LoadingState({ label = "Loading data from backend..." }: { label?: string }) {
  return (
    <div role="status" aria-live="polite" className="glass overflow-hidden px-4 py-5 text-sm text-ink-soft">
      <div className="flex items-center gap-3">
        <span aria-hidden="true" className="pulse-dot text-telemetry" />
        {label}
      </div>
      <div aria-hidden="true" className="mt-4 space-y-2">
        <div className="h-2 w-2/3 animate-pulse rounded bg-well" />
        <div className="h-2 w-1/2 animate-pulse rounded bg-well" />
      </div>
    </div>
  );
}

export function ErrorState({ error, onRetry }: { error: ApiError; onRetry?: () => void }) {
  return (
    <div role="alert" className="callout callout-critical text-sm">
      <div className="font-semibold text-ink">
        {error.title} {error.status > 0 ? `(HTTP ${error.status})` : ""}
      </div>
      <p className="mt-1">{error.detail}</p>
      {error.requestId && <p className="mt-1 font-mono text-xs opacity-75">Request ID: {error.requestId}</p>}
      {onRetry && (
        <button type="button" onClick={onRetry} className="btn mt-3">
          Retry
        </button>
      )}
    </div>
  );
}

export function EmptyState({ message }: { message: string }) {
  return <div className="glass px-4 py-6 text-sm text-ink-soft">{message}</div>;
}

/** The three kinds of evidence on the dashboard, so no figure is read as more than it is. */
export function EpistemicBar() {
  return (
    <div className="flex flex-wrap items-center gap-2 text-xs">
      <span className="eyebrow mr-1">Evidence classification</span>
      <span className="pill pill-solver">Mathematical Simulation (ODE SIR/SI)</span>
      <span className="pill pill-telemetry">Forecast with Measured Error (Back-Test Range)</span>
      <span className="pill pill-warning">Heuristic Warning (Rule-Based Risk)</span>
    </div>
  );
}

const RISK_PILL: Record<string, string> = {
  Low: "pill-positive",
  Moderate: "pill-warning",
  High: "pill-warning",
  Critical: "pill-critical",
};

export function RiskBadge({ level }: { level: string }) {
  return (
    <span className={`pill ${RISK_PILL[level] ?? ""} uppercase tracking-wide`}>
      <span aria-hidden="true" className="pulse-dot" />
      {level}
    </span>
  );
}
