/**
 * Sentences and labels for the provincial forecasts. Every figure comes from the API response.
 */
import type { Level, OutlookResponse, RegionOutlook, WarningState } from "../api/client";
import { formatCases, formatWeek } from "./situation";

export const LEVELS: Level[] = ["Normal", "Elevated", "High", "Critical"];

export const LEVEL_COLOR: Record<Level, string> = {
  Normal: "var(--positive-solid)",
  Elevated: "var(--level-elevated)",
  High: "var(--level-high)",
  Critical: "var(--critical-solid)",
};

export const WARNING_LABEL: Record<WarningState, string> = {
  none: "No warning",
  watch: "Watch",
  warning: "Warning",
};

export const WARNING_COLOR: Record<WarningState, string> = {
  none: "var(--positive-solid)",
  watch: "var(--warning-solid)",
  warning: "var(--critical-solid)",
};

/** Last day (Sunday) of the week that starts on `week`. */
export function weekEnd(week: string): string {
  return new Date(Date.parse(`${week}T00:00:00Z`) + 6 * 86_400_000).toISOString().slice(0, 10);
}

export function changeText(current: number, previous: number | null): string {
  if (previous === null) return "";
  if (Math.max(current, previous) < 10)
    return current === previous ? "as in the week before" : `compared with ${formatCases(previous)} the week before`;
  if (previous === 0) return "up from none the week before";
  const pct = Math.round((current / previous - 1) * 100);
  if (Math.abs(pct) <= 5) return `about the same as the week before (${formatCases(previous)})`;
  return `${Math.abs(pct)}% ${pct > 0 ? "more" : "fewer"} than the week before (${formatCases(previous)})`;
}

/** ", 20% more than ...", or nothing when the week before was not reported. */
export function withChange(r: RegionOutlook): string {
  const text = changeText(r.current_cases, r.previous_cases);
  return text && `, ${text}`;
}

export function nowSentence(r: RegionOutlook): string {
  return `${r.name} reported ${formatCases(r.current_cases)} suspected dengue ${
    r.current_cases === 1 ? "case" : "cases"
  } in the week of ${formatWeek(r.origin)}${withChange(r)}.`;
}

export function seasonSentence(r: RegionOutlook): string | null {
  const { mean, years } = r.same_season;
  if (mean === null || years < 2) return null;
  const relation =
    r.current_cases > mean * 1.1 ? "above" : r.current_cases < mean * 0.9 ? "below" : "close to";
  return `That is ${relation} the average of ${formatCases(mean)} for this time of year in the previous ${years} years.`;
}

export function forecastSentence(r: RegionOutlook): string {
  const p = r.forecast[Math.min(3, r.forecast.length - 1)];
  const verb = { increasing: "rise", decreasing: "fall", stable: "stay near their current level" }[r.trend];
  const range =
    p.lower !== null && p.upper !== null ? ` (likely range ${formatCases(p.lower)} to ${formatCases(p.upper)})` : "";
  return `Cases are expected to ${verb}: about ${formatCases(p.cases)} in the week of ${formatWeek(p.week_start)}${range}.`;
}

export function timingSentence(r: RegionOutlook): string {
  if (r.first_week_high) {
    const end = r.peak_week ? `, with the peak expected around the week of ${formatWeek(r.peak_week)}` : "";
    return r.current_level === "High" || r.current_level === "Critical"
      ? `Cases are already at the ${r.current_level} level${end}.`
      : `The High level (${formatCases(r.limits.High)} cases a week) is expected to be reached in the week of ${formatWeek(
          r.first_week_high,
        )}${end}.`;
  }
  if (r.warning === "watch")
    return `The expected path stays below the High level (${formatCases(
      r.limits.High,
    )} cases a week), but the upper end of the range reaches it within four weeks.`;
  return `The High level (${formatCases(r.limits.High)} cases a week) is not expected within the next ${
    r.forecast.length
  } weeks.`;
}

export function preparedness(r: RegionOutlook): string[] {
  const steps = stepsFor(r);
  if (r.warning !== "warning" && (r.current_level === "High" || r.current_level === "Critical"))
    steps.unshift("Reported cases are still high. Keep current measures in place until new bulletins confirm the expected fall.");
  return steps;
}

function stepsFor(r: RegionOutlook): string[] {
  if (r.warning === "warning")
    return [
      `Hospitals and district health offices in ${r.name} may want to check beds, staff and dengue test stocks for the next four weeks.`,
      "Mosquito-control teams can be directed to the districts with the most recent cases.",
      "Compare each new bulletin with the forecast range; cases above it mean the situation is worse than expected.",
    ];
  if (r.warning === "watch")
    return [
      "Follow the next bulletins closely: a week above the forecast range would be an early sign of a rise.",
      "Check that extra staff and test kits could be made available if reports go up.",
    ];
  return ["No extra measures are indicated by the forecast. Continue routine reporting and mosquito control."];
}

/** Regions ordered by how much attention they need. */
export function byUrgency(outlook: OutlookResponse): RegionOutlook[] {
  const rank: Record<WarningState, number> = { warning: 2, watch: 1, none: 0 };
  return [...outlook.regions].sort(
    (a, b) =>
      rank[b.warning] - rank[a.warning] ||
      LEVELS.indexOf(b.current_level) - LEVELS.indexOf(a.current_level) ||
      b.current_cases - a.current_cases,
  );
}

export function headline(outlook: OutlookResponse): string {
  const named = (state: WarningState) => outlook.regions.filter((r) => r.warning === state).map((r) => r.name);
  const join = (names: string[]) =>
    names.length < 2 ? names.join("") : `${names.slice(0, -1).join(", ")} and ${names[names.length - 1]}`;
  const parts = [];
  const high = outlook.regions
    .filter((r) => r.warning !== "warning" && (r.current_level === "High" || r.current_level === "Critical"))
    .map((r) => r.name);
  const warned = named("warning");
  const watched = named("watch");
  if (warned.length) parts.push(`Outbreak warning for ${join(warned)}.`);
  if (high.length) parts.push(`Cases are still high in ${join(high)}.`);
  if (watched.length) parts.push(`Watch for ${join(watched)}.`);
  return parts.length ? parts.join(" ") : "No outbreak warning for any forecast province.";
}
