import { Link } from "react-router-dom";
import { api } from "../api/client";
import { HistoricalNotice, Section } from "../components/Provenance";
import { EmptyState, ErrorState, LoadingState } from "../components/StateViews";
import { useApiQuery } from "../hooks/useApi";
import { useDataStatus } from "../hooks/useDataStatus";
import {
  RISK_MEANING,
  asRiskLevel,
  buildPreparedness,
  formatCases,
  formatWeek,
  latestChange,
  readForecast,
  riskExplanation,
  type RiskLevel,
} from "../lib/situation";
import { RISK_STYLE } from "./OverviewPage";

const LEVELS: RiskLevel[] = ["Low", "Moderate", "High", "Critical"];

export function WarningsPage() {
  const risk = useApiQuery(() => api.getCurrentRisk(), []);
  const latestFc = useApiQuery(() => api.getLatestForecast(), []);
  const cases = useApiQuery(() => api.getCases(), []);
  const backtest = useApiQuery(() => api.getBacktestSummary(), []);
  const { status } = useDataStatus();

  if (risk.loading || latestFc.loading || cases.loading) return <LoadingState label="Loading the warning…" />;
  for (const q of [risk, latestFc, cases]) if (q.error) return <ErrorState error={q.error} onRetry={q.reload} />;
  if (!risk.data || !latestFc.data) return <EmptyState message="No stored forecast or warning yet." />;

  const r = risk.data;
  const wk = latestChange(cases.data ?? []);
  const reading = readForecast(latestFc.data, wk?.cases ?? null);
  const level = asRiskLevel(r.risk_level);
  const style = level ? RISK_STYLE[level] : null;
  const preparedness = buildPreparedness({ level, forecast: reading, capacity: r.capacity_per_week });
  const skill = backtest.data?.warning_skill ?? null;
  const timeline = backtest.data?.params.risk_timeline ?? null;
  const cap = formatCases(r.capacity_per_week);

  return (
    <div className="space-y-8">
      <header>
        <h1 className="text-[1.5rem] font-semibold tracking-tight text-ink">Early Warnings</h1>
        <p className="mt-1 max-w-3xl text-[13px] leading-relaxed text-ink-soft">
          A four-level warning computed from the forecast with fixed, published rules. It is a planning signal,
          not a clinical or epidemiological assessment.
        </p>
      </header>

      <HistoricalNotice status={status} />

      {level && style && (
        <section
          aria-label="Current warning"
          className="rounded-lg border p-5"
          style={{ background: style.bg, borderColor: style.border }}
          data-testid="current-warning"
        >
          <div className="text-[12px] font-medium text-ink-soft">
            Warning from the forecast made with data up to {r.forecast_origin ? formatWeek(r.forecast_origin) : "—"}
          </div>
          <div className="mt-1 flex flex-wrap items-baseline gap-3">
            <span className="text-[2rem] font-bold leading-none" style={{ color: style.color }}>
              {level}
            </span>
            <span className="text-[15px] font-semibold text-ink">{RISK_MEANING[level].action}</span>
          </div>
          <p className="mt-3 max-w-3xl text-[13.5px] leading-relaxed text-ink">{RISK_MEANING[level].summary}</p>
          <ul className="mt-2 list-disc space-y-0.5 pl-5 text-[13.5px] text-ink">
            {riskExplanation(r, wk?.cases ?? null).map((t) => (
              <li key={t}>{t}</li>
            ))}
          </ul>
          <details className="mt-3 text-[12px]">
            <summary className="cursor-pointer text-ink-soft">Rule text</summary>
            <ul className="mt-1 font-mono text-[11.5px] text-ink-soft">
              {r.reasons.map((t) => (
                <li key={t}>{t}</li>
              ))}
            </ul>
          </details>
        </section>
      )}

      <Section
        id="levels"
        title="What each level means"
        description={`“Planning capacity” is ${cap} reported cases a week across the country, a fixed planning figure, not a measured hospital capacity. “Temperature allows transmission” means Karachi's temperature is inside the band where the model's R₀ exceeds 1.`}
      >
        <div className="overflow-x-auto rounded-lg border border-hair">
          <table className="data-table">
            <thead>
              <tr>
                <th>Level</th>
                <th>When it is issued</th>
                <th>Suggested stance</th>
              </tr>
            </thead>
            <tbody>
              {LEVELS.map((l) => (
                <tr key={l} aria-current={l === level ? "true" : undefined} className={l === level ? "font-medium" : ""}>
                  <td>
                    <span className="font-semibold" style={{ color: RISK_STYLE[l].color }}>
                      {l}
                    </span>
                    {l === level && <span className="ml-2 text-[11px] text-ink-muted">current</span>}
                  </td>
                  <td className="text-ink">{RISK_MEANING[l].summary}</td>
                  <td className="text-ink">{RISK_MEANING[l].action}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </Section>

      <Section
        id="track-record"
        title="How often were past warnings right?"
        description={`Each past start week's warning was checked against what was reported afterwards. A warning (High or Critical) counts as right if at least one week within the window reached ${cap} cases.`}
      >
        {skill ? (
          <div className="overflow-x-auto rounded-lg border border-hair">
            <table className="data-table tabular-nums" data-testid="warning-track-record">
              <thead>
                <tr>
                  <th>Look-ahead</th>
                  <th>Warnings followed by a week at capacity</th>
                  <th>Weeks at capacity that had a warning first</th>
                  <th className="text-right">Not checkable</th>
                </tr>
              </thead>
              <tbody>
                {Object.values(skill)
                  .sort((a, b) => a.window_weeks - b.window_weeks)
                  .map((s) => (
                    <tr key={s.window_weeks}>
                      <td>{s.window_weeks} weeks</td>
                      <td>
                        {s.hits} of {s.hits + s.false_alarms}
                        {s.precision !== null && <span className="text-ink-muted"> ({Math.round(s.precision * 100)}%)</span>}
                      </td>
                      <td>
                        {s.hits} of {s.hits + s.misses}
                        {s.recall !== null && <span className="text-ink-muted"> ({Math.round(s.recall * 100)}%)</span>}
                      </td>
                      <td className="text-right">{s.skipped_no_data}</td>
                    </tr>
                  ))}
              </tbody>
            </table>
          </div>
        ) : (
          <p className="text-[13px] text-ink-soft">Back-test results are not available.</p>
        )}
        {skill?.["4"] && (
          <p className="max-w-3xl text-[13px] leading-relaxed text-ink-soft">
            In plain terms: most High or Critical warnings were followed by a very busy week within a month, but
            about {Math.round((1 - (skill["4"].recall ?? 0)) * 100)}% of start weeks that led into such a week had
            no warning. A missing warning is not evidence that cases will stay low.
          </p>
        )}
      </Section>

      {timeline && (
        <Section
          id="lead-time"
          title="How early did warnings come in each season?"
          description="For each back-tested season: the first week a High warning was issued, and how many weeks that was before the season's peak."
        >
          <div className="overflow-x-auto rounded-lg border border-hair">
            <table className="data-table tabular-nums">
              <thead>
                <tr>
                  <th>Season</th>
                  <th>Peak week</th>
                  <th className="text-right">Peak cases</th>
                  <th>First High warning</th>
                  <th className="text-right">Weeks before peak</th>
                  <th className="text-right">False alarms</th>
                </tr>
              </thead>
              <tbody>
                {Object.entries(timeline)
                  .sort(([a], [b]) => a.localeCompare(b))
                  .map(([season, t]) => (
                    <tr key={season}>
                      <td>{season}</td>
                      <td>{formatWeek(t.actual_peak_week)}</td>
                      <td className="text-right">{formatCases(t.actual_peak_cases)}</td>
                      <td>{t.first_fired.High ? formatWeek(t.first_fired.High) : "never"}</td>
                      <td className="text-right">{t.lead_to_peak_weeks.High ?? "—"}</td>
                      <td className="text-right">{t.false_alarms_high_or_critical}</td>
                    </tr>
                  ))}
              </tbody>
            </table>
          </div>
        </Section>
      )}

      <Section
        id="preparedness"
        title="Preparedness considerations"
        description="Decision-support suggestions from the current forecast, not medical or public-health instructions."
      >
        <ul className="list-disc space-y-1.5 pl-5 text-[13.5px] leading-relaxed text-ink">
          {preparedness.map((p) => (
            <li key={p}>{p}</li>
          ))}
        </ul>
        <p className="text-[13px]">
          <Link to="/predictions" className="text-telemetry underline-offset-2 hover:underline">
            See the forecast behind this warning
          </Link>
        </p>
      </Section>
    </div>
  );
}
