import type { ReactNode } from "react";
import { Link } from "react-router-dom";
import type { CaseRow, Level, OutlookResponse, ReferenceRegion, RegionCode, RegionalForecastPoint, WarningState } from "../api/client";
import { LEVEL_COLOR, WARNING_COLOR, WARNING_LABEL, referenceSentences, seasonLabel, weekEnd } from "../lib/regional";
import { formatCases, formatWeek } from "../lib/situation";
import type { PredictedPoint } from "./ForecastChart";

export const FORECAST_REGIONS: Array<{ code: RegionCode; name: string }> = [
  { code: "sindh", name: "Sindh" },
  { code: "kp", name: "Khyber Pakhtunkhwa" },
  { code: "balochistan", name: "Balochistan" },
  { code: "islamabad", name: "Islamabad" },
];
export const ALL_REGIONS: Array<{ code: RegionCode; name: string }> = [
  ...FORECAST_REGIONS,
  { code: "punjab", name: "Punjab" },
];

/** Region from the address, or the given default when it is missing or not one of `options`. */
export function regionFrom(
  value: string | null,
  options: Array<{ code: RegionCode }>,
  fallback: RegionCode = "sindh",
): RegionCode {
  return options.find((o) => o.code === value)?.code ?? fallback;
}

export function RegionTabs({
  value,
  onChange,
  options = FORECAST_REGIONS,
}: {
  value: RegionCode;
  onChange: (code: RegionCode) => void;
  options?: Array<{ code: RegionCode; name: string }>;
}) {
  return (
    <div role="radiogroup" aria-label="Province" className="flex w-fit max-w-full flex-wrap rounded-md border border-hair-strong p-0.5">
      {options.map((o) => (
        <button
          key={o.code}
          type="button"
          role="radio"
          aria-checked={value === o.code}
          onClick={() => onChange(o.code)}
          className={`rounded px-3 py-1 text-[12.5px] font-medium ${
            value === o.code ? "bg-[var(--telemetry-soft-bg)] text-ink" : "text-ink-muted hover:text-ink"
          }`}
        >
          {o.name}
        </button>
      ))}
    </div>
  );
}

function Tag({ color, children }: { color: string; children: ReactNode }) {
  return (
    <span className="inline-flex items-center gap-1.5 whitespace-nowrap text-[12.5px] font-semibold" style={{ color }}>
      <span aria-hidden="true" className="h-2 w-2 rounded-full" style={{ background: color }} />
      {children}
    </span>
  );
}

export const LevelTag = ({ level }: { level: Level }) => <Tag color={LEVEL_COLOR[level]}>{level}</Tag>;
export const WarningTag = ({ state }: { state: WarningState }) => (
  <Tag color={WARNING_COLOR[state]}>{WARNING_LABEL[state]}</Tag>
);

export function Figures({ items }: { items: Array<{ label: string; value: ReactNode; note?: ReactNode; testId?: string }> }) {
  return (
    <section aria-label="Key figures" className="grid grid-cols-2 divide-hair border-y border-hair sm:divide-x lg:grid-cols-4">
      {items.map((f) => (
        <div key={f.label} className="min-w-0 px-4 py-3 first:pl-0 max-lg:odd:pl-0" data-testid={f.testId}>
          <div className="text-[12px] font-medium text-ink-muted">{f.label}</div>
          <div className="mt-1 text-[1.35rem] font-semibold leading-tight text-ink tabular-nums">{f.value}</div>
          {f.note && <div className="mt-0.5 text-[12px] text-ink-soft">{f.note}</div>}
        </div>
      ))}
    </section>
  );
}

/** Shown wherever a trial forecast appears. */
export function TrialNote({ name }: { name: string }) {
  return (
    <p className="callout callout-warning max-w-4xl text-[13px] leading-relaxed" data-testid="trial-note">
      <strong>Trial forecast.</strong> {name} reports very few cases, most weeks none. When past weeks were replayed,
      simply expecting no cases was closer than this forecast. Rely on the reported counts.
    </p>
  );
}

/** A region without a forecast: what is known, and its last full season in the same weeks. */
export function ReferenceDetail({ r }: { r: ReferenceRegion }) {
  const season = r.last_season;
  return (
    <div className="space-y-4" data-testid={`reference-${r.region}`}>
      <div className="max-w-3xl space-y-2 text-[15px] leading-relaxed text-ink">
        {referenceSentences(r).map((s) => (
          <p key={s}>{s}</p>
        ))}
      </div>
      {season && (
        <div className="w-fit max-w-full overflow-x-auto rounded-lg border border-hair">
          <table className="data-table tabular-nums" data-testid="reference-table">
            <thead>
              <tr>
                <th>Coming week</th>
                <th>Same week in {seasonLabel(season.weeks)}</th>
                <th className="text-right">Suspected cases reported then</th>
              </tr>
            </thead>
            <tbody>
              {season.weeks.map((w) => (
                <tr key={w.week_start}>
                  <td>{formatWeek(w.week_start)}</td>
                  <td>{formatWeek(w.reported_in)}</td>
                  <td className="text-right font-medium text-ink">{formatCases(w.cases)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
      <p className="text-[13px]">
        <Link to={`/trends?region=${r.region}`} className="text-telemetry underline-offset-2 hover:underline">
          All reported weeks of {r.name}
        </Link>
      </p>
    </div>
  );
}

/** How old the newest bulletin is, and what that means for the forecast weeks. */
export function BulletinNotice({ outlook }: { outlook: OutlookResponse }) {
  const days = outlook.days_since_week_end;
  const passed = Math.floor(days / 7);
  return (
    <p className={`callout text-[13px] ${days > 60 ? "callout-warning" : ""}`} data-testid="bulletin-notice">
      The newest NIH bulletin in the system covers the week ending <strong>{formatWeek(weekEnd(outlook.latest_week))}</strong>
      , {days} days ago.
      {passed > 0 &&
        ` The first ${passed === 1 ? "forecast week has" : `${passed} forecast weeks have`} already passed, but no reported figures for ${
          passed === 1 ? "it" : "them"
        } have been loaded yet.`}{" "}
      Counts are suspected cases, not confirmed infections.{" "}
      <Link to="/methodology/data-sources" className="font-medium underline-offset-2 hover:underline">
        About the data
      </Link>
    </p>
  );
}

/** Regional counts in the shape the shared forecast chart expects. */
export function toCaseRows(points: Array<{ week_start: string; cases: number | null }>): CaseRow[] {
  return points.map((p) => ({
    week_start: p.week_start,
    reported_cases: p.cases,
    is_interpolated: false,
    case_definition: "Suspected",
    source_id: "nih_idsr",
  }));
}

export function toPredicted(points: RegionalForecastPoint[]): PredictedPoint[] {
  return points.map((p) => ({ week: p.week_start, cases: p.cases, lower: p.lower, upper: p.upper }));
}
