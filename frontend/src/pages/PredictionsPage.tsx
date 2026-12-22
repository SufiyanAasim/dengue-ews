import { useState } from "react";
import { Link, useSearchParams } from "react-router-dom";
import { Play } from "lucide-react";
import { ApiError, api, type RegionalForecastResponse } from "../api/client";
import { ForecastChart } from "../components/ForecastChart";
import { OriginSelect } from "../components/OriginSelect";
import { Section } from "../components/Provenance";
import {
  BulletinNotice,
  ALL_REGIONS,
  Figures,
  LevelTag,
  ReferenceDetail,
  RegionTabs,
  TrialNote,
  WarningTag,
  regionFrom,
  toCaseRows,
  toPredicted,
} from "../components/Regional";
import { EmptyState, ErrorState, LoadingState } from "../components/StateViews";
import { useApiQuery } from "../hooks/useApi";
import { forecastSentence, nowSentence, timingSentence } from "../lib/regional";
import { formatCases, formatWeek } from "../lib/situation";

const HORIZONS = [1, 4, 8, 12];
/** Errors below 10 cases keep one decimal, or the columns would look equal. */
const caseError = (v: number) => (v < 10 ? v.toFixed(1) : formatCases(v));
const GROUPS = ["1-4", "5-8", "9-12"] as const;

export function PredictionsPage({ dark }: { dark: boolean }) {
  const [params, setParams] = useSearchParams();
  const region = regionFrom(params.get("region"), ALL_REGIONS);
  const [origin, setOrigin] = useState("");
  const [horizon, setHorizon] = useState(12);
  const [run, setRun] = useState<{ key: string; result: RegionalForecastResponse } | null>(null);
  const [running, setRunning] = useState(false);
  const [error, setError] = useState<ApiError | null>(null);

  const outlook = useApiQuery(() => api.getOutlook(), []);
  const series = useApiQuery(() => api.getSeries(region), [region]);
  const evaluation = useApiQuery(() => (region === "punjab" ? Promise.resolve(null) : api.getEvaluation(region)), [region]);

  const latest = outlook.data?.regions.find((r) => r.region === region);
  const start = origin || latest?.origin || "";
  const key = `${region}|${start}|${horizon}`;

  // The stored outlook is the forecast from the latest week; anything else needs a run.
  const result = run?.key === key ? run.result : null;
  const shown = result ?? (latest && start === latest.origin ? { ...latest, forecast: latest.forecast.slice(0, horizon) } : null);

  const runForecast = async () => {
    setRunning(true);
    setError(null);
    try {
      const res = await api.runRegionalForecast({ region, origin: start || undefined, horizon_weeks: horizon });
      setRun({ key, result: res });
    } catch (e) {
      setError(e instanceof ApiError ? e : new ApiError(500, "Error", "The forecast could not be run."));
    } finally {
      setRunning(false);
    }
  };

  if (outlook.loading || series.loading) return <LoadingState label="Loading forecasts…" />;
  for (const q of [outlook, series]) if (q.error) return <ErrorState error={q.error} onRetry={q.reload} />;
  const reference = outlook.data?.reference.find((r) => r.region === region);
  const tabs = (
    <RegionTabs
      value={region}
      options={ALL_REGIONS}
      onChange={(c) => {
        setParams({ region: c }, { replace: true });
        setOrigin("");
        setError(null);
      }}
    />
  );
  if (outlook.data && reference)
    return (
      <div className="space-y-8">
        <header>
          <h1 className="text-[1.5rem] font-semibold tracking-tight text-ink">Predictions</h1>
          <p className="mt-1 max-w-3xl text-[13px] leading-relaxed text-ink-soft">
            There is no forecast for {reference.name}. This is what its reports can support.
          </p>
        </header>
        <BulletinNotice outlook={outlook.data} />
        {tabs}
        <Section id="reference" title={`${reference.name}: the same weeks in its last reported season`}>
          <ReferenceDetail r={reference} />
        </Section>
      </div>
    );
  if (!outlook.data || !series.data || !latest) return <EmptyState message="No regional data loaded yet." />;

  const weeks = evaluation.data ? series.data.weeks.filter((w) => w >= evaluation.data!.first_origin).reverse() : [latest.origin];
  const history = toCaseRows(series.data.weeks.map((w, i) => ({ week_start: w, cases: series.data!.cases[i] })));
  const known = shown?.forecast.filter((p) => p.reported !== null) ?? [];
  const inside = known.filter((p) => p.lower !== null && p.upper !== null && p.reported! >= p.lower && p.reported! <= p.upper);
  const scores = evaluation.data?.all;

  return (
    <div className="space-y-8">
      <header>
        <h1 className="text-[1.5rem] font-semibold tracking-tight text-ink">Predictions</h1>
        <p className="mt-1 max-w-3xl text-[13px] leading-relaxed text-ink-soft">
          Expected weekly suspected dengue cases for one province. Run the forecast from the latest week, or from
          an earlier week to compare it with what was reported afterwards.
        </p>
      </header>

      <BulletinNotice outlook={outlook.data} />

      <section aria-label="Forecast settings" className="space-y-4 rounded-lg border border-hair p-4">
        {tabs}
        <div className="grid items-end gap-4 sm:grid-cols-3">
          <OriginSelect weeks={weeks} value={start} onChange={setOrigin} label="Start week (data up to)" />
          <label className="block space-y-1 text-xs">
            <span className="font-medium text-ink-soft">Weeks ahead</span>
            <select
              aria-label="Weeks ahead"
              value={horizon}
              onChange={(e) => setHorizon(Number(e.target.value))}
              className="field w-full text-xs focus-visible:outline-none"
            >
              {HORIZONS.map((h) => (
                <option key={h} value={h}>
                  {h === 1 ? "1 week" : `${h} weeks`}
                </option>
              ))}
            </select>
          </label>
          <button type="button" className="btn btn-primary justify-center" onClick={runForecast} disabled={running}>
            <Play aria-hidden="true" className="h-3.5 w-3.5" />
            {running ? "Running…" : "Run forecast"}
          </button>
        </div>
        {result && (
          <p className="text-[12.5px] text-ink-soft" role="status" data-testid="run-status">
            Model fitted on the {result.training_weeks} weeks up to {formatWeek(result.origin)}; later weeks were not used.
          </p>
        )}
      </section>

      {latest.basis === "trial" && <TrialNote name={latest.name} />}
      {error && <ErrorState error={error} onRetry={runForecast} />}
      {!shown && !error && (
        <EmptyState message={`Press “Run forecast” to fit the model on the weeks up to ${formatWeek(start)}.`} />
      )}

      {shown && (
        <>
          <section
            aria-label="Forecast summary"
            className="max-w-3xl space-y-2 text-[15px] leading-relaxed text-ink"
            data-testid="prediction-summary"
          >
            <p>{nowSentence(shown)}</p>
            <p>
              {forecastSentence(shown)} {timingSentence(shown)}
            </p>
            {known.length > 0 && (
              <p className="text-[14px] text-ink-soft" data-testid="what-happened">
                What happened: {inside.length} of {known.length} reported weeks fell inside the range. The forecast was
                off by {formatCases(known.reduce((s, p) => s + Math.abs(p.cases - p.reported!), 0) / known.length)} cases
                a week on average.
              </p>
            )}
          </section>

          <Figures
            items={[
              {
                label: "Next week",
                value: formatCases(shown.forecast[0].cases),
                note: `week of ${formatWeek(shown.forecast[0].week_start)}`,
              },
              {
                label: `Total over ${shown.forecast.length === 1 ? "1 week" : `${shown.forecast.length} weeks`}`,
                value: formatCases(shown.forecast.reduce((s, p) => s + p.cases, 0)),
              },
              { label: "Direction", value: <span className="capitalize">{shown.trend}</span>, note: "next 4 weeks against the start week" },
              {
                label: "Outbreak outlook",
                value: <WarningTag state={shown.warning} />,
                note: (
                  <>
                    now <LevelTag level={shown.current_level} />
                  </>
                ),
              },
            ]}
          />

          <Section
            id="chart"
            title={`Forecast from the week of ${formatWeek(shown.origin)}`}
            description="Solid line: reported up to the start week. Dashed line: forecast. Diamonds: reported later. Red line: the High level known at the start week."
          >
            <ForecastChart
              cases={history}
              predicted={toPredicted(shown.forecast)}
              origin={shown.origin}
              capacity={shown.limits.High}
              capacityLabel="High level"
              defaultRange="52"
              dark={dark}
            />
          </Section>

          <Section id="weeks" title="Week by week">
            <div className="overflow-x-auto rounded-lg border border-hair">
              <table className="data-table tabular-nums" data-testid="forecast-table">
                <thead>
                  <tr>
                    <th>Week of</th>
                    <th className="text-right">Weeks ahead</th>
                    <th className="text-right">Expected</th>
                    <th className="text-right">Range</th>
                    <th className="text-right">Reported</th>
                  </tr>
                </thead>
                <tbody>
                  {shown.forecast.map((p) => (
                    <tr key={p.week_start}>
                      <td>{formatWeek(p.week_start)}</td>
                      <td className="text-right">{p.weeks_ahead}</td>
                      <td className="text-right font-medium text-ink">{formatCases(p.cases)}</td>
                      <td className="text-right">
                        {p.lower !== null && p.upper !== null
                          ? `${formatCases(p.lower)} – ${formatCases(p.upper)}`
                          : "too few past errors"}
                      </td>
                      <td className="text-right">{p.reported === null ? "—" : formatCases(p.reported)}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </Section>
        </>
      )}

      {scores && evaluation.data && (
        <Section
          id="reliability"
          title="How reliable is this?"
          description={`Average error of past forecasts for ${latest.name}, in cases a week, against two simple rules: “no change” and “same as last year”.`}
        >
          <div className="overflow-x-auto rounded-lg border border-hair">
            <table className="data-table tabular-nums">
              <thead>
                <tr>
                  <th>Weeks ahead</th>
                  <th className="text-right">This forecast</th>
                  <th className="text-right">No change</th>
                  <th className="text-right">Same week last year</th>
                  {latest.basis === "trial" && <th className="text-right">Expecting no cases</th>}
                  <th className="text-right">Weeks inside the range</th>
                </tr>
              </thead>
              <tbody>
                {GROUPS.map((g) => (
                  <tr key={g}>
                    <td>{g.replace("-", "–")}</td>
                    <td className="text-right">{caseError(scores[g].seasonal_growth.mae)}</td>
                    <td className="text-right">{caseError(scores[g].persistence.mae)}</td>
                    <td className="text-right">{caseError(scores[g].seasonal_naive.mae)}</td>
                    {latest.basis === "trial" && (
                      <td className="text-right">{caseError(evaluation.data!.always_zero_mae[g])}</td>
                    )}
                    <td className="text-right">
                      {evaluation.data!.coverage[g].coverage === null
                        ? "—"
                        : `${Math.round(evaluation.data!.coverage[g].coverage! * 100)}%`}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          <p className="max-w-3xl text-[13px] leading-relaxed text-ink-soft">
            {GROUPS.some((g) => scores[g].seasonal_naive.mae < scores[g].seasonal_growth.mae) &&
              `For ${latest.name}, last year's count for the same week was the better guide at ${GROUPS.filter(
                (g) => scores[g].seasonal_naive.mae < scores[g].seasonal_growth.mae,
              )
                .map((g) => g.replace("-", "–"))
                .join(" and ")} weeks ahead. `}
            During outbreaks the forecast has usually been too low: in weeks at the High level it was{" "}
            {formatCases(Math.abs(evaluation.data.outbreak_weeks.seasonal_growth.bias))} cases a week{" "}
            {evaluation.data.outbreak_weeks.seasonal_growth.bias < 0 ? "below" : "above"} the reported count on
            average. Read the upper end of the range, not only the middle.{" "}
            <Link to={`/methodology/validation?region=${region}`} className="text-telemetry underline-offset-2 hover:underline">
              Full validation
            </Link>
          </p>
        </Section>
      )}
    </div>
  );
}
