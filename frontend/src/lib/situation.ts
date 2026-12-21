/**
 * Plain-language reading of the stored data and forecast.
 *
 * Everything here is derived from API responses: no figure or sentence is fixed in advance.
 * When the data cannot support a statement the function returns null or leaves it out.
 */
import type {
  BacktestSummaryResponse,
  CaseRow,
  CurrentRiskResponse,
  LatestForecastResponse,
  WeatherRow,
} from "../api/client";

export type Trajectory = "rise-then-fall" | "rising" | "falling" | "stable";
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

const yearOf = (iso: string) => Number(iso.slice(0, 4));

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

export interface WeekChange {
  week: string;
  cases: number;
  prevWeek: string;
  prevCases: number;
  /** Relative change, e.g. -0.12 for a 12% fall. Null when the previous week had no cases. */
  change: number | null;
}

export function latestChange(cases: CaseRow[]): WeekChange | null {
  const obs = observedRows(cases);
  if (obs.length < 2) return null;
  const last = obs[obs.length - 1];
  const prev = obs[obs.length - 2];
  return {
    week: last.week,
    cases: last.cases,
    prevWeek: prev.week,
    prevCases: prev.cases,
    change: prev.cases > 0 ? last.cases / prev.cases - 1 : null,
  };
}

/** Last four reported weeks against the four before them (all eight must be reported). */
export function fourWeekChange(cases: CaseRow[]): { recent: number; before: number; change: number } | null {
  const byWeek = new Map(observedRows(cases).map((r) => [r.week, r.cases]));
  const all = [...cases].sort((a, b) => a.week_start.localeCompare(b.week_start));
  const last8 = all.slice(-8).map((c) => byWeek.get(c.week_start));
  if (last8.length < 8 || last8.some((v) => v === undefined)) return null;
  const before = (last8.slice(0, 4) as number[]).reduce((s, v) => s + v, 0);
  const recent = (last8.slice(4) as number[]).reduce((s, v) => s + v, 0);
  if (before <= 0) return null;
  return { recent, before, change: recent / before - 1 };
}

/** Average reported cases for the same week of the year (±1 week) in earlier years. */
export function seasonalAverage(
  cases: CaseRow[],
  week: string,
): { average: number; years: number[] } | null {
  const target = isoWeek(week);
  const year = yearOf(week);
  const perYear = new Map<number, number[]>();
  for (const r of observedRows(cases)) {
    const y = yearOf(r.week);
    if (y >= year) continue;
    if (Math.abs(isoWeek(r.week) - target) <= 1) perYear.set(y, [...(perYear.get(y) ?? []), r.cases]);
  }
  const years = [...perYear.keys()].sort();
  if (years.length < 2) return null;
  const means = years.map((y) => {
    const v = perYear.get(y) as number[];
    return v.reduce((s, x) => s + x, 0) / v.length;
  });
  return { average: means.reduce((s, x) => s + x, 0) / means.length, years };
}

/** Temperature of a week against the same week of the year in the ten years before it. */
export function temperatureAnomaly(
  weather: WeatherRow[],
  week: string,
): { temp: number; normal: number; diff: number; years: number } | null {
  const row = weather.find((w) => w.week_start === week);
  if (!row) return null;
  const target = isoWeek(week);
  const year = yearOf(week);
  const past = weather.filter(
    (w) => yearOf(w.week_start) < year && yearOf(w.week_start) >= year - 10 && isoWeek(w.week_start) === target,
  );
  if (past.length < 3) return null;
  const normal = past.reduce((s, w) => s + w.avg_temp, 0) / past.length;
  return { temp: row.avg_temp, normal, diff: row.avg_temp - normal, years: past.length };
}

export interface ForecastReading {
  first: { week: string; cases: number };
  last: { week: string; cases: number };
  peak: { week: string; cases: number; index: number };
  next4Total: number;
  next4From: string;
  next4To: string;
  trajectory: Trajectory;
  horizon: number;
}

export function readForecast(fc: LatestForecastResponse, latestCases: number | null): ForecastReading | null {
  const f = fc.forecasts;
  if (f.length === 0) return null;
  let peakIndex = 0;
  f.forEach((p, i) => {
    if (p.predicted_cases > f[peakIndex].predicted_cases) peakIndex = i;
  });
  const first = f[0];
  const last = f[f.length - 1];
  const base = latestCases ?? first.predicted_cases;
  const peak = f[peakIndex].predicted_cases;
  let trajectory: Trajectory;
  if (peak > base * 1.1 && peakIndex < f.length - 1 && last.predicted_cases < peak * 0.9) {
    trajectory = "rise-then-fall";
  } else if (last.predicted_cases > base * 1.1) {
    trajectory = "rising";
  } else if (last.predicted_cases < base * 0.9) {
    trajectory = "falling";
  } else {
    trajectory = "stable";
  }
  const next4 = f.slice(0, 4);
  return {
    first: { week: first.week_start, cases: first.predicted_cases },
    last: { week: last.week_start, cases: last.predicted_cases },
    peak: { week: f[peakIndex].week_start, cases: peak, index: peakIndex },
    next4Total: next4.reduce((s, p) => s + p.predicted_cases, 0),
    next4From: next4[0].week_start,
    next4To: next4[next4.length - 1].week_start,
    trajectory,
    horizon: f.length,
  };
}

export function trajectorySentence(r: ForecastReading): string {
  const peak = `about ${formatCases(r.peak.cases)} cases in the week of ${formatWeek(r.peak.week)}`;
  const end = `about ${formatCases(r.last.cases)} a week by ${formatWeek(r.last.week)}`;
  switch (r.trajectory) {
    case "rise-then-fall":
      return `The model expects a rise to ${peak}, followed by a decline to ${end}.`;
    case "rising":
      return `The model expects cases to keep rising over the next ${r.horizon} weeks, reaching ${end}.`;
    case "falling":
      return `The model expects cases to fall over the next ${r.horizon} weeks, to ${end}.`;
    default:
      return `The model expects cases to stay at about their current level over the next ${r.horizon} weeks.`;
  }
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

/** Why the current level fired, in words, from the figures the API returns. */
export function riskExplanation(risk: CurrentRiskResponse, latestCases: number | null): string[] {
  const out: string[] = [];
  const peak =
    risk.peak_capacity_ratio !== null ? risk.peak_capacity_ratio * risk.capacity_per_week : null;
  if (peak !== null && risk.growth_ratio !== null && latestCases !== null) {
    out.push(
      `The highest predicted week (about ${formatCases(peak)} cases) is ${risk.growth_ratio.toFixed(1)} times the latest reported week (${formatCases(latestCases)}).`,
    );
  }
  if (risk.peak_capacity_ratio !== null) {
    out.push(
      `That peak is ${Math.round(risk.peak_capacity_ratio * 100)}% of the planning capacity of ${formatCases(risk.capacity_per_week)} cases a week.`,
    );
  }
  return out;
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

export interface Observation {
  id: string;
  text: string;
  tone: "up" | "down" | "neutral";
}

const pct = (v: number) => `${Math.abs(Math.round(v * 100))}%`;

export function buildObservations(args: {
  cases: CaseRow[];
  weather: WeatherRow[];
  forecast: ForecastReading | null;
}): Observation[] {
  const out: Observation[] = [];
  const wk = latestChange(args.cases);
  if (wk && wk.change !== null) {
    out.push({
      id: "week",
      tone: wk.change > 0.05 ? "up" : wk.change < -0.05 ? "down" : "neutral",
      text:
        Math.abs(wk.change) <= 0.05
          ? `Reported cases were about the same as the week before (${formatCases(wk.prevCases)} → ${formatCases(wk.cases)}).`
          : `Reported cases ${wk.change > 0 ? "rose" : "fell"} ${pct(wk.change)} compared with the week before (${formatCases(wk.prevCases)} → ${formatCases(wk.cases)}).`,
    });
  }
  const four = fourWeekChange(args.cases);
  if (four) {
    out.push({
      id: "four",
      tone: four.change > 0.05 ? "up" : four.change < -0.05 ? "down" : "neutral",
      text: `The last four weeks had ${formatCases(four.recent)} cases in total, ${
        Math.abs(four.change) <= 0.05 ? "about the same as" : `${pct(four.change)} ${four.change > 0 ? "more than" : "fewer than"}`
      } the four weeks before (${formatCases(four.before)}).`,
    });
  }
  if (wk) {
    const s = seasonalAverage(args.cases, wk.week);
    if (s) {
      const ratio = s.average > 0 ? wk.cases / s.average - 1 : null;
      if (ratio !== null)
        out.push({
          id: "season",
          tone: ratio > 0.1 ? "up" : ratio < -0.1 ? "down" : "neutral",
          text: `For this time of year, ${formatCases(wk.cases)} cases is ${
            Math.abs(ratio) <= 0.1 ? "close to" : ratio > 0 ? "above" : "below"
          } the ${s.years[0]}–${s.years[s.years.length - 1]} average of ${formatCases(s.average)}.`,
        });
    }
    const t = temperatureAnomaly(args.weather, wk.week);
    if (t) {
      out.push({
        id: "temp",
        tone: "neutral",
        text: `Karachi averaged ${t.temp.toFixed(1)} °C that week, ${
          Math.abs(t.diff) < 0.5 ? "close to" : `${Math.abs(t.diff).toFixed(1)} °C ${t.diff > 0 ? "above" : "below"}`
        } its usual ${t.normal.toFixed(1)} °C for the time of year. The model links mosquito transmission to temperature.`,
      });
    }
  }
  if (args.forecast) {
    out.push({
      id: "forecast",
      tone:
        args.forecast.trajectory === "rising" || args.forecast.trajectory === "rise-then-fall"
          ? "up"
          : args.forecast.trajectory === "falling"
            ? "down"
            : "neutral",
      text: trajectorySentence(args.forecast),
    });
  }
  return out;
}

export function buildPreparedness(args: {
  level: RiskLevel | null;
  forecast: ForecastReading | null;
  capacity: number;
}): string[] {
  const { level, forecast, capacity } = args;
  const out: string[] = [];
  const overCap = forecast && forecast.peak.cases >= capacity;
  if (level === "Critical" || overCap) {
    out.push(
      `Predicted cases reach the planning capacity of ${formatCases(capacity)} a week${
        forecast ? ` around ${formatWeek(forecast.peak.week)}` : ""
      }. Review surge plans: staff rosters, bed availability, and stocks of dengue tests and supplies.`,
    );
  } else if (level === "High") {
    out.push(
      `A rise is expected${
        forecast ? `, peaking at about ${formatCases(forecast.peak.cases)} cases in the week of ${formatWeek(forecast.peak.week)}` : ""
      }. Hospitals may want to review staffing and dengue-related supplies for the coming weeks.`,
    );
  } else if (level === "Moderate") {
    out.push(
      "Watch the next weekly reports closely, and check that staff and supplies could be increased if reports keep rising.",
    );
  } else if (level === "Low") {
    out.push("No increase in preparedness is indicated; continue routine surveillance.");
  }
  if (forecast && forecast.trajectory === "rise-then-fall") {
    out.push(
      `The model expects cases to decline after ${formatWeek(forecast.peak.week)}; extra measures can be scaled back if reports confirm the decline.`,
    );
  }
  out.push(
    "Keep weekly case reporting up to date: the forecast is refitted to the most recent 8 weeks, so new reports change it.",
  );
  return out;
}
