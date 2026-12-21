import { useEffect, useMemo, useState } from "react";
import { api, type CaseRow } from "../api/client";
import { useApiQuery } from "../hooks/useApi";

/** Weeks with a real (not interpolated) case count, newest first. */
export function observedWeeks(cases: CaseRow[] | null | undefined, lookaheadWeeks = 0): string[] {
  const rows = cases ?? [];
  const lastWeek = rows.length > 0 ? rows[rows.length - 1].week_start : "";
  const limit = lastWeek
    ? new Date(Date.parse(lastWeek) - lookaheadWeeks * 7 * 86_400_000).toISOString().slice(0, 10)
    : "";
  return rows
    .filter((c) => c.reported_cases !== null && !c.is_interpolated)
    .map((c) => c.week_start)
    .filter((w) => !limit || w <= limit)
    .sort()
    .reverse();
}

/** For each year, the observed week three weeks before that year's largest weekly count. */
export function outbreakSuggestions(cases: CaseRow[] | null | undefined): string[] {
  const observed = (cases ?? []).filter((c) => c.reported_cases !== null && !c.is_interpolated);
  const byYear = new Map<string, CaseRow[]>();
  for (const c of observed) {
    const y = c.week_start.slice(0, 4);
    byYear.set(y, [...(byYear.get(y) ?? []), c]);
  }
  const out: string[] = [];
  for (const rows of byYear.values()) {
    const peakIdx = rows.reduce(
      (best, r, i) => ((r.reported_cases ?? 0) > (rows[best].reported_cases ?? 0) ? i : best),
      0,
    );
    if ((rows[peakIdx].reported_cases ?? 0) < 100) continue;
    out.push(rows[Math.max(0, peakIdx - 3)].week_start);
  }
  return out.sort();
}

/**
 * Start-week state for hindcast pages: defaults to the build-up of the first outbreak and only
 * offers weeks with `lookaheadWeeks` of observed weather after them.
 */
export function useHindcastOrigin(lookaheadWeeks: number) {
  const cases = useApiQuery(() => api.getCases(), []);
  const weeks = useMemo(() => observedWeeks(cases.data, lookaheadWeeks), [cases.data, lookaheadWeeks]);
  const suggestions = useMemo(
    () => outbreakSuggestions(cases.data).filter((w) => weeks.includes(w)),
    [cases.data, weeks],
  );
  const [origin, setOrigin] = useState<string>("");
  useEffect(() => {
    if (weeks.length === 0) return;
    if (!origin || !weeks.includes(origin)) setOrigin(suggestions[0] ?? weeks[weeks.length - 1]);
  }, [origin, weeks, suggestions]);
  return { cases, weeks, suggestions, origin, setOrigin };
}

export function OriginSelect({
  weeks,
  value,
  onChange,
  label = "Start week",
  ariaLabel = "Forecast origin",
}: {
  weeks: string[];
  value: string;
  onChange: (week: string) => void;
  label?: string;
  ariaLabel?: string;
}) {
  const byYear = new Map<string, string[]>();
  for (const w of weeks) {
    const y = w.slice(0, 4);
    byYear.set(y, [...(byYear.get(y) ?? []), w]);
  }
  return (
    <label className="text-xs space-y-1 block">
      <span className="font-medium text-ink-soft">{label}</span>
      <select
        aria-label={ariaLabel}
        value={value}
        onChange={(e) => onChange(e.target.value)}
        className="w-full field font-mono text-xs focus-visible:outline-none"
      >
        {[...byYear.entries()].map(([year, ws]) => (
          <optgroup key={year} label={year}>
            {ws.map((w) => (
              <option key={w} value={w}>
                {w}
              </option>
            ))}
          </optgroup>
        ))}
      </select>
    </label>
  );
}
