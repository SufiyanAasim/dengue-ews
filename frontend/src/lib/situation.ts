/**
 * Plain-language reading of the stored data and forecast.
 *
 * Everything here is derived from API responses: no figure or sentence is fixed in advance.
 * When the data cannot support a statement the function returns null or leaves it out.
 */
import type { BacktestSummaryResponse, CaseRow } from "../api/client";

export type RiskLevel = "Low" | "Moderate" | "High" | "Critical";

/** Data older than this is treated as historical, not current surveillance. */
export const STALE_AFTER_DAYS = 60;

const DAY_MS = 86_400_000;

export function formatWeek(iso: string): string {
  return new Date(`${iso}T00:00:00Z`).toLocaleDateString("en-GB", {
    day: "numeric",
    month: "short",
    year: "numeric",
    timeZone: "UTC",
  });
}

export function formatCases(v: number): string {
  return Math.round(v).toLocaleString("en-US");
}

/** ISO-8601 week number of a YYYY-MM-DD date. */
export function isoWeek(iso: string): number {
  const d = new Date(`${iso}T00:00:00Z`);
  const day = d.getUTCDay() || 7;
  d.setUTCDate(d.getUTCDate() + 4 - day);
  const yearStart = new Date(Date.UTC(d.getUTCFullYear(), 0, 1));
  return Math.ceil(((d.getTime() - yearStart.getTime()) / DAY_MS + 1) / 7);
}

/** Weeks with a reported (not gap-filled) count, oldest first. */
export function observedRows(cases: CaseRow[]): Array<{ week: string; cases: number }> {
  return cases
    .filter((c) => c.reported_cases !== null && !c.is_interpolated)
    .map((c) => ({ week: c.week_start, cases: c.reported_cases as number }))
    .sort((a, b) => a.week.localeCompare(b.week));
}

export interface DataFreshness {
  latestWeek: string;
  ageDays: number;
  historical: boolean;
  /** "about 9 years" style age, for sentences. */
  ageText: string;
}

export function dataFreshness(latestWeek: string, now: Date = new Date()): DataFreshness {
  const ageDays = Math.max(0, Math.floor((now.getTime() - Date.parse(`${latestWeek}T00:00:00Z`)) / DAY_MS));
  const years = ageDays / 365.25;
  const ageText =
    years >= 1.5
      ? `about ${Math.round(years)} years`
      : ageDays >= 60
        ? `about ${Math.round(ageDays / 30.4)} months`
        : `${ageDays} days`;
  return { latestWeek, ageDays, historical: ageDays > STALE_AFTER_DAYS, ageText };
}

export const RISK_MEANING: Record<RiskLevel, { summary: string; action: string }> = {
  Low: {
    summary:
      "No warning rule is met: predicted cases stay well below the planning capacity and are not growing quickly.",
    action: "Routine surveillance.",
  },
  Moderate: {
    summary:
      "Cases are expected to grow by 15% or more while the temperature allows transmission, or to reach at least a fifth of the planning capacity.",
    action: "Watch closely.",
  },
  High: {
    summary:
      "Cases are expected to rise to 1.5 times the latest week (and at least 100 a week), or to reach half of the planning capacity while the temperature allows transmission.",
    action: "Prepare.",
  },
  Critical: {
    summary:
      "Predicted cases reach the planning capacity and are still growing by 25% or more, or cases are already at capacity.",
    action: "Act on surge plans.",
  },
};

export function asRiskLevel(level: string): RiskLevel | null {
  return level === "Low" || level === "Moderate" || level === "High" || level === "Critical" ? level : null;
}

export interface Reliability {
  label: string;
  verdict: string;
  nOrigins: number | null;
  holdoutBeatsPersistence: boolean | null;
  warning4: { hits: number; warnings: number; events: number } | null;
}

export function readReliability(bt: BacktestSummaryResponse | null | undefined): Reliability | null {
  const verdict = bt?.params.verdict;
  if (!bt || !verdict) return null;
  const label = verdict.verdict_label;
  const w = bt.warning_skill?.["4"];
  return {
    label: label.charAt(0).toUpperCase() + label.slice(1),
    verdict: verdict.summary_text,
    nOrigins: bt.params.n_origins ?? null,
    holdoutBeatsPersistence: bt.season_holdout ? bt.season_holdout.mean_skill_vs_persistence > 0.02 : null,
    warning4: w ? { hits: w.hits, warnings: w.hits + w.false_alarms, events: w.hits + w.misses } : null,
  };
}
