import type { ReactNode } from "react";

type Tone = "default" | "good" | "warn" | "bad" | "solver";

const TONE_DOT: Record<Tone, string> = {
  default: "bg-[var(--text-muted)]",
  good: "bg-[var(--positive-solid)]",
  warn: "bg-[var(--warning-solid)]",
  bad: "bg-[var(--critical-solid)]",
  solver: "bg-[var(--solver-solid)]",
};

/** KPI card: eyebrow label, large mono figure, context line and optional micro chart. */
export function StatCard({
  label,
  value,
  hint,
  tone = "default",
  testId,
  children,
}: {
  label: string;
  value: ReactNode;
  hint?: ReactNode;
  tone?: Tone;
  testId?: string;
  children?: ReactNode;
}) {
  return (
    <div className="glass flex min-w-0 flex-col p-4" data-testid={testId}>
      <div className="relative flex items-center gap-2">
        <span aria-hidden="true" className={`h-1.5 w-1.5 rounded-full ${TONE_DOT[tone]}`} />
        <span className="eyebrow">{label}</span>
      </div>
      <div className="relative mt-2 text-[1.6rem] font-semibold leading-[1.15] tracking-[-0.02em] text-ink tabular-nums">
        {value}
      </div>
      {hint && <div className="relative mt-1.5 text-[11.5px] font-medium text-ink-soft">{hint}</div>}
      {children && <div className="relative mt-auto pt-3">{children}</div>}
    </div>
  );
}

export function PageHeader({
  title,
  subtitle,
  children,
}: {
  title: string;
  subtitle?: ReactNode;
  children?: ReactNode;
}) {
  return (
    <header className="flex flex-wrap items-end justify-between gap-x-6 gap-y-2 px-0.5 pb-1">
      <div className="min-w-0 max-w-4xl">
        <h1 className="page-title md:text-[1.35rem]">{title}</h1>
        {subtitle && <p className="page-sub mt-1">{subtitle}</p>}
      </div>
      {children}
    </header>
  );
}

export const fmtInt = (v: number | null | undefined): string =>
  v === null || v === undefined || !Number.isFinite(v) ? "—" : Math.round(v).toLocaleString("en-US");

export const fmtSigned = (v: number | null | undefined, digits = 3): string =>
  v === null || v === undefined || !Number.isFinite(v) ? "—" : `${v >= 0 ? "+" : ""}${v.toFixed(digits)}`;

export const fmtPct = (v: number | null | undefined): string =>
  v === null || v === undefined || !Number.isFinite(v) ? "—" : `${Math.round(v * 100)}%`;
