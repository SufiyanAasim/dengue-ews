import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { api, type ForecastResponse } from "../../api/client";
import { ForecastChart } from "../../components/ForecastChart";
import { OriginSelect, observedWeeks } from "../../components/OriginSelect";
import { HistoricalNotice, PredictionProvenance, Section, WEATHER_ASSUMPTION } from "../../components/Provenance";
import { EmptyState, ErrorState, LoadingState } from "../../components/StateViews";
import { useApiQuery, useDebouncedValue } from "../../hooks/useApi";
import { useDataStatus } from "../../hooks/useDataStatus";
import { RISK_MEANING, asRiskLevel, formatCases, formatWeek, readReliability } from "../../lib/situation";
import { RISK_STYLE } from "../../lib/riskStyle";

type WeatherMode = "climatology" | "persistence" | "observed";

/** Peak in the same weekly terms as the chart; the exact Bisection root is in the technical details. */
function peakSentence(fc: ForecastResponse): string {
  const horizon = fc.target_weeks.length;
  if (fc.peak_status === "peak_beyond_horizon")
    return `Cases are still rising at the end of the ${horizon} weeks, so the peak would come later than this forecast can see.`;
  if (fc.peak_status === "already_past_peak") return "Cases fall from the start: the peak had already passed.";
  const i = fc.predicted_cases.reduce((best, v, k) => (v > fc.predicted_cases[best] ? k : best), 0);
  return `The highest predicted week is the week of ${formatWeek(fc.target_weeks[i])}, with about ${formatCases(
    fc.predicted_cases[i],
  )} cases.`;
}

function Figure({ label, value, note }: { label: string; value: string; note?: string }) {
  return (
    <div className="min-w-0 px-4 py-3 first:pl-0">
      <div className="text-[12px] font-medium text-ink-muted">{label}</div>
      <div className="mt-1 text-[1.35rem] font-semibold leading-tight text-ink tabular-nums">{value}</div>
      {note && <div className="mt-0.5 text-[12px] text-ink-soft">{note}</div>}
    </div>
  );
}

export function NationalForecastPage({ dark }: { dark: boolean }) {
  const [horizon, setHorizon] = useState<number>(12);
  const [weatherMode, setWeatherMode] = useState<WeatherMode>("climatology");
  const [capacity, setCapacity] = useState<number>(500);
  const [origin, setOrigin] = useState<string>("");
  const debouncedCapacity = useDebouncedValue(capacity, 300);
  const { status } = useDataStatus();

  const regions = useApiQuery(() => api.getRegions(), []);
  const cases = useApiQuery(() => api.getCases(), []);
  const backtest = useApiQuery(() => api.getBacktestSummary(), []);
  const risk = useApiQuery(() => api.getCurrentRisk(), []);
  const weeks = observedWeeks(cases.data);

  useEffect(() => {
    if (!origin && weeks.length > 0) setOrigin(weeks[0]);
  }, [origin, weeks]);

  const fc = useApiQuery(
    () =>
      origin
        ? api.postForecast({
            origin,
            horizon_weeks: horizon,
            weather_mode: weatherMode,
            capacity_per_week: Math.max(0, debouncedCapacity),
          })
        : Promise.resolve(null),
    [origin, horizon, weatherMode, debouncedCapacity],
  );

  if (cases.loading) return <LoadingState label="Loading weeks…" />;
  if (cases.error) return <ErrorState error={cases.error} onRetry={cases.reload} />;

  const caseRows = cases.data ?? [];
  const data = fc.data;
  const regionName = regions.data?.[0]?.name ?? "Pakistan (National)";
  const isLatest = origin !== "" && origin === weeks[0];
  const reliability = readReliability(backtest.data);
  const ruleCapacity = risk.data ? formatCases(risk.data.capacity_per_week) : "…";
  const level = data ? asRiskLevel(data.risk_level) : null;
  const total = data ? data.predicted_cases.reduce((s, v) => s + v, 0) : 0;

  // For past start weeks the outcome is known: how far off was this forecast?
  const actual = new Map(
    caseRows.filter((c) => c.reported_cases !== null && !c.is_interpolated).map((c) => [c.week_start, c.reported_cases as number]),
  );
  const pairs = data
    ? data.target_weeks.flatMap((w, i) => (actual.has(w) ? [[data.predicted_cases[i], actual.get(w) as number]] : []))
    : [];
  const mae = pairs.length > 0 ? pairs.reduce((s, [p, a]) => s + Math.abs(p - a), 0) / pairs.length : null;
  const actualTotal = pairs.length === data?.target_weeks.length ? pairs.reduce((s, [, a]) => s + a, 0) : null;

  return (
    <div className="space-y-8">
      <header className="flex flex-wrap items-end justify-between gap-3">
        <div>
          <h1 className="text-[1.5rem] font-semibold tracking-tight text-ink">Host–vector forecast, 2013–2017</h1>
          <p className="mt-1 max-w-3xl text-[13px] leading-relaxed text-ink-soft">
            The host–vector model run on weekly confirmed cases for {regionName}, 4 to 12 weeks after a start
            week. This is the historical study behind the numerical-methods pages, not the current forecast,
            which is under Predictions.
          </p>
        </div>
        {data?.is_hindcast && (
          <span className="rounded border border-[var(--warning-border)] bg-[var(--warning-soft-bg)] px-2 py-1 text-[12px] font-semibold text-warning">
            Hindcast (uses observed future weather)
          </span>
        )}
      </header>

      <HistoricalNotice status={status} />

      <section aria-label="Forecast settings" className="grid gap-4 rounded-lg border border-hair p-4 sm:grid-cols-2 lg:grid-cols-4">
        <OriginSelect weeks={weeks} value={origin} onChange={setOrigin} label="Start week (data up to)" />
        <label className="block space-y-1 text-xs">
          <span className="font-medium text-ink-soft">
            Forecast period: <span className="tabular-nums text-ink">{horizon} weeks</span>
          </span>
          <input
            aria-label="Forecast horizon weeks"
            type="range"
            min={4}
            max={12}
            step={1}
            value={horizon}
            onChange={(e) => setHorizon(Number(e.target.value))}
            className="range"
          />
        </label>
        <label className="block space-y-1 text-xs">
          <span className="font-medium text-ink-soft">Weather for future weeks</span>
          <select
            aria-label="Weather mode"
            value={weatherMode}
            onChange={(e) => setWeatherMode(e.target.value as WeatherMode)}
            className="field w-full text-xs focus-visible:outline-none"
          >
            <option value="climatology">10-year average (default)</option>
            <option value="persistence">Repeat the start week</option>
            <option value="observed">What actually happened (hindcast)</option>
          </select>
        </label>
        <label className="block space-y-1 text-xs">
          <span className="font-medium text-ink-soft">Planning capacity (cases per week)</span>
          <input
            aria-label="Hospital capacity cases per week"
            type="number"
            min={0}
            step={50}
            value={capacity}
            onChange={(e) => setCapacity(Number(e.target.value))}
            className="field w-full text-xs tabular-nums focus-visible:outline-none"
          />
        </label>
        <p className="text-xs text-ink-muted sm:col-span-2 lg:col-span-4">
          Future weeks use {WEATHER_ASSUMPTION[weatherMode]}. The planning capacity moves the red line and the
          weeks-above-capacity figure only: predicted cases do not depend on it, and the early-warning level
          always uses the system's fixed capacity of {ruleCapacity} cases a week.
        </p>
      </section>

      {fc.loading && <LoadingState label="Fitting the model to the 8 weeks before the start week and forecasting…" />}
      {fc.error && <ErrorState error={fc.error} onRetry={fc.reload} />}
      {!fc.loading && !fc.error && !data && <EmptyState message="Choose a start week." />}

      {data && !fc.loading && (
        <>
          <section aria-label="Prediction summary" className="space-y-2 text-[15px] leading-relaxed text-ink" data-testid="prediction-summary">
            <p>
              {isLatest ? "From the latest reported week" : `From the week of ${formatWeek(data.origin)}`}, the model
              expects about <strong>{formatCases(total)}</strong> confirmed cases in total over the next{" "}
              {data.target_weeks.length} weeks ({formatWeek(data.target_weeks[0])} –{" "}
              {formatWeek(data.target_weeks[data.target_weeks.length - 1])}). {peakSentence(data)}
            </p>
            {mae !== null && (
              <p className="text-[14px] text-ink-soft">
                What happened: {actualTotal !== null ? `${formatCases(actualTotal)} cases were reported over the same weeks; ` : ""}
                the forecast was off by about {formatCases(mae)} cases a week on average ({pairs.length} weeks
                compared).
              </p>
            )}
          </section>

          <section aria-label="Key outcomes" className="grid grid-cols-2 divide-hair border-y border-hair sm:divide-x lg:grid-cols-4">
            <Figure label={`Expected cases, ${data.target_weeks.length} weeks`} value={formatCases(total)} />
            <Figure
              label="Next week"
              value={formatCases(data.predicted_cases[0])}
              note={`week of ${formatWeek(data.target_weeks[0])}`}
            />
            <Figure
              label="Weeks above capacity"
              value={data.refined_weeks_above_capacity.toFixed(1)}
              note={`capacity ${formatCases(data.capacity_per_week)} cases/week`}
            />
            <div className="min-w-0 px-4 py-3">
              <div className="text-[12px] font-medium text-ink-muted">Early-warning level</div>
              <div
                className="mt-1 text-[1.35rem] font-semibold leading-tight"
                style={{ color: level ? RISK_STYLE[level].color : undefined }}
              >
                {data.risk_level}
              </div>
              {level && <div className="mt-0.5 text-[12px] text-ink-soft">{RISK_MEANING[level].action}</div>}
            </div>
          </section>

          <Section
            id="pred-chart"
            title={`Prediction from the week of ${formatWeek(data.origin)}`}
            description="Solid line: reported cases up to the start week. Dashed line: predicted cases. Diamonds: cases reported later, when the start week is in the past."
          >
            <ForecastChart
              cases={caseRows}
              predicted={data.target_weeks.map((w, i) => ({
                week: w,
                cases: data.predicted_cases[i],
                lower: data.error_bands[i]?.lower ?? null,
                upper: data.error_bands[i]?.upper ?? null,
              }))}
              origin={data.origin}
              capacity={data.capacity_per_week}
              dark={dark}
              predictedLabel={data.is_hindcast ? "Hindcast (observed weather)" : "Predicted cases"}
            />
          </Section>

          <Section
            id="reliability"
            title="How reliable is this?"
            description="The same forecast was run from past start weeks and compared with what was later reported."
          >
            {reliability ? (
              <ul className="list-disc space-y-1.5 pl-5 text-[13.5px] leading-relaxed text-ink">
                <li>
                  Overall result: <strong>{reliability.label.toLowerCase()}</strong> across {reliability.nOrigins ?? "—"} past
                  start weeks, judged against two simple rules (“next week = this week” and “same week last year”).
                </li>
                {reliability.holdoutBeatsPersistence === false && (
                  <li>
                    On seasons the model was not fitted to, it does not beat “next week = this week”. Treat the
                    predicted numbers as indicative, not exact.
                  </li>
                )}
                <li>
                  Errors are largest during outbreaks, which is why the shaded range can sit well above a small
                  prediction.
                </li>
              </ul>
            ) : (
              <p className="text-[13px] text-ink-soft">Back-test results are not available.</p>
            )}
            <p className="text-[13px]">
              <Link to="/methodology/backtesting" className="text-telemetry underline-offset-2 hover:underline">
                Back-test details
              </Link>
              {" · "}
              <Link to="/methodology/national/scenarios" className="text-telemetry underline-offset-2 hover:underline">
                What if the weather is warmer or wetter?
              </Link>
            </p>
          </Section>

          <Section id="pred-about" title="About this prediction">
            <PredictionProvenance
              regionName={regionName}
              latestWeek={status?.latestWeek ?? null}
              origin={data.origin}
              horizon={data.target_weeks.length}
              weatherMode={data.weather_mode}
              reliability={reliability}
            />
            <p className="text-[12.5px] text-ink-soft">
              This is a forecast of reported cases: the model is refitted to the 8 reported weeks before the start
              week. The solver and method pages under Data &amp; Methodology run the same equations to demonstrate
              the mathematics; those runs are not case predictions.
            </p>
          </Section>

          <details className="group rounded-lg border border-hair" data-testid="technical-details">
            <summary className="cursor-pointer select-none px-4 py-3 text-[13px] font-semibold text-ink">
              Technical details: calibration, peak root and burden integrals
            </summary>
            <div className="grid gap-6 border-t border-hair px-4 py-4 text-[12.5px] md:grid-cols-3">
              <div className="space-y-1">
                <div className="font-semibold text-ink">Calibration (Golden Section)</div>
                <div>
                  β₀ = <span className="font-mono">{data.beta0.toFixed(4)}</span>
                </div>
                <div>
                  κ̂ (reporting scale) = <span className="font-mono">{data.kappa_hat.toExponential(3)}</span>
                </div>
                <Link to="/methodology/methods/golden-section" className="text-telemetry hover:underline">
                  Method page
                </Link>
              </div>
              <div className="space-y-1">
                <div className="font-semibold text-ink">Peak (Bisection on d(incidence)/dt = 0)</div>
                <div data-testid="peak-status">{data.peak_status}</div>
                <div>
                  Week offset: <span data-testid="peak-week" className="font-mono">{data.primary_peak_week.toFixed(2)}</span>
                </div>
                <div>
                  Cases/week: <span data-testid="peak-cases" className="font-mono">{data.primary_peak_cases.toFixed(1)}</span>
                </div>
                <Link to="/methodology/methods/bisection-peak" className="text-telemetry hover:underline">
                  Method page
                </Link>
              </div>
              <div className="space-y-1">
                <div className="font-semibold text-ink">Burden over {data.target_weeks.length} weeks</div>
                <div>
                  Simpson 1/3 + 3/8: <span data-testid="burden-simpson" className="font-mono">{data.burden_simpson.toFixed(1)}</span>
                </div>
                <div>
                  Trapezoid: <span data-testid="burden-trap" className="font-mono">{data.burden_trapezoid.toFixed(1)}</span>
                </div>
                <div>
                  ODE cumulative: <span className="font-mono">{data.burden_ode_cumulative.toFixed(1)}</span>
                </div>
                <div>
                  Above capacity: <span className="font-mono">{data.refined_weeks_above_capacity.toFixed(2)}</span> weeks
                  (bisection-refined), {data.discrete_weeks_above_capacity} weekly points
                </div>
                <Link to="/methodology/methods/integration" className="text-telemetry hover:underline">
                  Method page
                </Link>
              </div>
              <div className="space-y-1 md:col-span-3">
                <div className="font-semibold text-ink">Warning rules that fired</div>
                <ul className="list-disc pl-5 font-mono text-[11.5px]">
                  {data.risk_reasons.map((r) => (
                    <li key={r}>{r}</li>
                  ))}
                </ul>
              </div>
              <div className="md:col-span-3">
                <div className="mb-1 font-semibold text-ink">Error range per week ahead</div>
                <div className="overflow-x-auto">
                  <table className="data-table tabular-nums">
                    <thead>
                      <tr>
                        <th>Weeks ahead</th>
                        <th className="text-right">Predicted</th>
                        <th className="text-right">Lower</th>
                        <th className="text-right">Upper</th>
                        <th className="text-right">Past errors used</th>
                      </tr>
                    </thead>
                    <tbody>
                      {data.error_bands.map((b, i) => (
                        <tr key={b.horizon}>
                          <td>{b.horizon}</td>
                          <td className="text-right">{formatCases(data.predicted_cases[i])}</td>
                          <td className="text-right">{b.lower !== null ? formatCases(b.lower) : "—"}</td>
                          <td className="text-right">{b.upper !== null ? formatCases(b.upper) : "—"}</td>
                          <td className="text-right">{b.n_samples}</td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              </div>
            </div>
          </details>
        </>
      )}
    </div>
  );
}
