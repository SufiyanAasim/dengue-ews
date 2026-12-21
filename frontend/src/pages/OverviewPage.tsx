import type { ReactNode } from "react";
import { Link } from "react-router-dom";
import { ArrowDownRight, ArrowRight, ArrowUpRight, Minus } from "lucide-react";
import { api } from "../api/client";
import { ForecastChart } from "../components/ForecastChart";
import { HistoricalNotice, PredictionProvenance, Section } from "../components/Provenance";
import { EmptyState, ErrorState, LoadingState } from "../components/StateViews";
import { useApiQuery } from "../hooks/useApi";
import {
  RISK_MEANING,
  asRiskLevel,
  buildObservations,
  buildPreparedness,
  dataFreshness,
  formatCases,
  formatWeek,
  latestChange,
  readForecast,
  readReliability,
  riskExplanation,
  seasonalAverage,
  trajectorySentence,
  type Observation,
  type RiskLevel,
} from "../lib/situation";

export const RISK_STYLE: Record<RiskLevel, { color: string; bg: string; border: string }> = {
  Low: { color: "var(--positive-solid)", bg: "var(--positive-soft-bg)", border: "var(--positive-border)" },
  Moderate: { color: "var(--warning-solid)", bg: "var(--warning-soft-bg)", border: "var(--warning-border)" },
  High: { color: "var(--warning-bright)", bg: "var(--warning-soft-bg)", border: "var(--warning-border)" },
  Critical: { color: "var(--critical-solid)", bg: "var(--critical-soft-bg)", border: "var(--critical-border)" },
};

function Figure({ label, value, note, testId }: { label: string; value: ReactNode; note?: ReactNode; testId?: string }) {
  return (
    <div className="min-w-0 px-4 py-3 first:pl-0" data-testid={testId}>
      <div className="text-[12px] font-medium text-ink-muted">{label}</div>
      <div className="mt-1 text-[1.55rem] font-semibold leading-tight tracking-tight text-ink tabular-nums">{value}</div>
      {note && <div className="mt-0.5 text-[12px] text-ink-soft">{note}</div>}
    </div>
  );
}

const TONE_ICON: Record<Observation["tone"], ReactNode> = {
  up: <ArrowUpRight aria-hidden="true" className="h-4 w-4 text-warning" />,
  down: <ArrowDownRight aria-hidden="true" className="h-4 w-4 text-positive" />,
  neutral: <Minus aria-hidden="true" className="h-4 w-4 text-ink-muted" />,
};

export function OverviewPage({ dark }: { dark: boolean }) {
  const regions = useApiQuery(() => api.getRegions(), []);
  const risk = useApiQuery(() => api.getCurrentRisk(), []);
  const latestFc = useApiQuery(() => api.getLatestForecast(), []);
  const cases = useApiQuery(() => api.getCases(), []);
  const weather = useApiQuery(() => api.getWeather(), []);
  const backtest = useApiQuery(() => api.getBacktestSummary(), []);

  if (regions.loading || risk.loading || latestFc.loading || cases.loading) {
    return <LoadingState label="Loading the latest dengue situation…" />;
  }
  for (const q of [regions, risk, latestFc, cases]) {
    if (q.error) return <ErrorState error={q.error} onRetry={q.reload} />;
  }

  const region = regions.data?.[0];
  const fc = latestFc.data;
  const riskData = risk.data;
  const caseRows = cases.data ?? [];
  if (!region || !fc || !riskData || !fc.forecast_origin) {
    return <EmptyState message="No stored forecast yet. Run `python -m dengue_ews.cli bootstrap` on the server." />;
  }

  const wk = latestChange(caseRows);
  const freshness = wk ? dataFreshness(wk.week) : null;
  const reading = readForecast(fc, wk?.cases ?? null);
  const level = asRiskLevel(riskData.risk_level);
  const reliability = readReliability(backtest.data);
  const season = wk ? seasonalAverage(caseRows, wk.week) : null;
  const observations = buildObservations({ cases: caseRows, weather: weather.data ?? [], forecast: reading });
  const preparedness = buildPreparedness({ level, forecast: reading, capacity: riskData.capacity_per_week });
  const style = level ? RISK_STYLE[level] : null;

  return (
    <div className="space-y-8">
      <header className="flex flex-wrap items-end justify-between gap-3">
        <div>
          <h1 className="text-[1.5rem] font-semibold tracking-tight text-ink">Dengue situation: {region.name}</h1>
          <p className="mt-1 text-[13px] text-ink-soft">
            Weekly confirmed dengue cases, national totals · latest reported week{" "}
            <strong className="font-semibold text-ink">{wk ? formatWeek(wk.week) : "—"}</strong>
          </p>
        </div>
        <Link to="/predictions" className="btn">
          Explore predictions <ArrowRight aria-hidden="true" className="btn-trail h-3.5 w-3.5" />
        </Link>
      </header>

      <HistoricalNotice status={freshness} />

      {/* Situation summary: the answer first, generated from the data and the stored forecast. */}
      <section aria-label="Situation summary" className="grid gap-4 lg:grid-cols-[1.6fr_1fr]">
        <div className="space-y-2 text-[15px] leading-relaxed text-ink" data-testid="situation-summary">
          {wk && (
            <p>
              In the week of {formatWeek(wk.week)}, {region.name.replace(" (National)", "")} reported{" "}
              <strong>{formatCases(wk.cases)}</strong> confirmed dengue cases
              {wk.change !== null &&
                (Math.abs(wk.change) <= 0.05
                  ? ", about the same as the week before."
                  : `, ${Math.abs(Math.round(wk.change * 100))}% ${wk.change > 0 ? "more" : "fewer"} than the week before.`)}
              {season &&
                ` For this time of year that is ${
                  wk.cases > season.average * 1.1 ? "above" : wk.cases < season.average * 0.9 ? "below" : "close to"
                } the ${season.years[0]}–${season.years[season.years.length - 1]} average of ${formatCases(season.average)}.`}
            </p>
          )}
          {reading && <p>{trajectorySentence(reading)}</p>}
        </div>

        {level && style && (
          <div
            className="rounded-lg border p-4"
            style={{ background: style.bg, borderColor: style.border }}
            data-testid="stat-risk"
          >
            <div className="text-[12px] font-medium text-ink-soft">Early-warning level</div>
            <div className="mt-1 flex items-baseline gap-2">
              <span className="text-[1.6rem] font-bold leading-none" style={{ color: style.color }}>
                {level}
              </span>
              <span className="text-[13px] font-semibold text-ink">{RISK_MEANING[level].action}</span>
            </div>
            <p className="mt-2 text-[12.5px] leading-relaxed text-ink-soft">{RISK_MEANING[level].summary}</p>
            <ul className="mt-2 space-y-0.5 text-[12.5px] text-ink">
              {riskExplanation(riskData, wk?.cases ?? null).map((t) => (
                <li key={t}>{t}</li>
              ))}
            </ul>
            <Link to="/warnings" className="mt-3 inline-flex text-[12.5px] font-medium text-ink underline-offset-2 hover:underline">
              Rule-based warning, not a clinical assessment · how it works
            </Link>
          </div>
        )}
      </section>

      <section aria-label="Key figures" className="grid grid-cols-2 divide-hair border-y border-hair sm:divide-x lg:grid-cols-4">
        <Figure
          testId="stat-last-week"
          label="Latest reported cases"
          value={wk ? formatCases(wk.cases) : "—"}
          note={wk ? `week of ${formatWeek(wk.week)}` : undefined}
        />
        <Figure
          testId="stat-change"
          label="Change from previous week"
          value={
            wk?.change != null ? `${wk.change >= 0 ? "+" : "−"}${Math.abs(Math.round(wk.change * 100))}%` : "—"
          }
          note={wk ? `${formatCases(wk.prevCases)} in the week of ${formatWeek(wk.prevWeek)}` : undefined}
        />
        <Figure
          testId="stat-next4"
          label="Expected cases, next 4 weeks"
          value={reading ? formatCases(reading.next4Total) : "—"}
          note={reading ? `${formatWeek(reading.next4From)} – ${formatWeek(reading.next4To)}` : undefined}
        />
        <Figure
          testId="stat-reliability"
          label="Forecast reliability"
          value={<span className="text-[1.15rem]">{reliability ? reliability.label.split(" (")[0] : "—"}</span>}
          note={
            <Link to="/methodology/backtesting" className="underline-offset-2 hover:underline">
              {reliability?.label.includes(" (") ? `${reliability.label.split(" (")[1].replace(")", "")}; ` : ""}
              tested on {reliability?.nOrigins ?? "—"} past forecasts
            </Link>
          }
        />
      </section>

      <Section
        id="chart-title"
        title="Reported and predicted weekly cases"
        description={`Solid line: cases reported up to ${formatWeek(fc.forecast_origin)}. Dashed line: the model's prediction for the following ${fc.forecasts.length} weeks, with the range of its past errors shaded.`}
      >
        <ForecastChart
          cases={caseRows}
          predicted={fc.forecasts.map((f) => ({
            week: f.week_start,
            cases: f.predicted_cases,
            lower: f.lower,
            upper: f.upper,
          }))}
          origin={fc.forecast_origin}
          capacity={riskData.capacity_per_week}
          dark={dark}
        />
      </Section>

      <div className="grid gap-8 lg:grid-cols-2">
        <Section id="obs-title" title="What the data shows">
          <ul className="space-y-2.5" data-testid="observations">
            {observations.map((o) => (
              <li key={o.id} className="flex gap-2.5 text-[13.5px] leading-relaxed text-ink">
                <span className="mt-0.5 shrink-0">{TONE_ICON[o.tone]}</span>
                <span>{o.text}</span>
              </li>
            ))}
          </ul>
        </Section>

        <Section
          id="geo-title"
          title="Geographical situation"
          description="Which areas the warning applies to."
        >
          <div className="rounded-lg border border-hair p-4 text-[13px]">
            <div className="flex items-center justify-between gap-3">
              <div>
                <div className="font-semibold text-ink">{region.name}</div>
                <div className="text-[12px] text-ink-muted">National weekly totals · forecast and warning available</div>
              </div>
              {level && style && (
                <span className="rounded px-2 py-0.5 text-[12px] font-semibold" style={{ color: style.color, background: style.bg }}>
                  {level}
                </span>
              )}
            </div>
            <p className="mt-3 leading-relaxed text-ink-soft">
              Provinces, cities and neighbourhoods are not covered: public weekly data for Sindh and Karachi spans
              fewer than three outbreak seasons, too few to fit or test a forecast. The system cannot say which part
              of the country needs attention.
            </p>
            <Link to="/risk-map" className="mt-2 inline-flex font-medium text-telemetry underline-offset-2 hover:underline">
              Coverage by area
            </Link>
          </div>
        </Section>
      </div>

      <Section
        id="prep-title"
        title="Preparedness considerations"
        description="Decision-support suggestions derived from the forecast. They are not medical or public-health instructions; local clinical and public-health judgement comes first."
      >
        <ul className="list-disc space-y-1.5 pl-5 text-[13.5px] leading-relaxed text-ink" data-testid="preparedness">
          {preparedness.map((p) => (
            <li key={p}>{p}</li>
          ))}
        </ul>
      </Section>

      <Section id="about-title" title="About this prediction">
        <PredictionProvenance
          regionName={region.name}
          latestWeek={wk?.week ?? null}
          origin={fc.forecast_origin}
          horizon={fc.forecasts.length}
          weatherMode={fc.weather_mode}
          reliability={reliability}
          runId={fc.run_id}
        />
      </Section>
    </div>
  );
}
