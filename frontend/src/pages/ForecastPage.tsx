import { useEffect, useState } from "react";
import type { Data } from "plotly.js";
import { api } from "../api/client";
import { OriginSelect, observedWeeks } from "../components/OriginSelect";
import { PlotlyChart } from "../components/PlotlyChart";
import { PageHeader, fmtInt } from "../components/StatCard";
import { EmptyState, ErrorState, LoadingState, RiskBadge } from "../components/StateViews";
import { useApiQuery, useDebouncedValue } from "../hooks/useApi";

type WeatherMode = "climatology" | "persistence" | "observed";

const WEATHER_HELP: Record<WeatherMode, string> = {
  climatology: "Future weeks use the average weather of the 10 previous years — a real forecast.",
  persistence: "The start week's weather is repeated for every future week.",
  observed:
    "Uses the weather that actually happened, which was not known at the start week. Use it to judge the model, not to plan.",
};

function peakText(status: string, week: number, horizon: number): string {
  if (status === "peak_beyond_horizon")
    return `Still rising at week ${horizon}: the peak is later than this forecast can see.`;
  if (status === "already_past_peak") return "Cases fall from the start: the peak has already passed.";
  return `Peak about ${week.toFixed(1)} weeks after the start week.`;
}

export function ForecastPage({ dark }: { dark: boolean }) {
  const [horizon, setHorizon] = useState<number>(12);
  const [weatherMode, setWeatherMode] = useState<WeatherMode>("climatology");
  const [capacity, setCapacity] = useState<number>(500);
  const [origin, setOrigin] = useState<string>("");
  const debouncedCapacity = useDebouncedValue(capacity, 300);

  const cases = useApiQuery(() => api.getCases(), []);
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

  const fcData = fc.data;
  const recentObserved = (cases.data ?? [])
    .filter((c) => c.week_start <= (fcData?.origin ?? origin) && c.reported_cases !== null)
    .slice(-20);
  const actualAfter = (cases.data ?? []).filter(
    (c) => fcData && fcData.target_weeks.includes(c.week_start) && c.reported_cases !== null,
  );
  const bands = fcData?.error_bands ?? [];
  const hasBands = bands.some((b) => b.lower !== null && b.upper !== null);
  const accent = dark ? "#2dd4bf" : "#0d9488";

  const traces: Data[] = [];
  if (fcData && hasBands) {
    traces.push({
      x: [...fcData.target_weeks, ...[...fcData.target_weeks].reverse()],
      y: [
        ...bands.map((b, i) => b.upper ?? fcData.predicted_cases[i]),
        ...[...bands].reverse().map((b, i) => b.lower ?? fcData.predicted_cases[bands.length - 1 - i]),
      ],
      fill: "toself",
      fillcolor: dark ? "rgba(45,212,191,0.15)" : "rgba(15,118,110,0.12)",
      line: { color: "transparent" },
      hoverinfo: "skip",
      type: "scatter",
      name: "Back-test error range",
    });
  }
  traces.push({
    x: recentObserved.map((r) => r.week_start),
    y: recentObserved.map((r) => r.reported_cases),
    type: "scatter",
    mode: "lines+markers",
    name: "Reported (up to start week)",
    line: { color: dark ? "#cbd5e1" : "#475569", width: 2 },
    marker: { size: 5 },
  });
  if (fcData) {
    traces.push({
      x: fcData.target_weeks,
      y: fcData.predicted_cases,
      type: "scatter",
      mode: "lines+markers",
      name: fcData.is_hindcast ? "Hindcast (observed weather)" : "Forecast",
      line: { color: accent, width: 2.5 },
      marker: { size: 5 },
    });
    if (actualAfter.length > 0) {
      traces.push({
        x: actualAfter.map((r) => r.week_start),
        y: actualAfter.map((r) => r.reported_cases),
        type: "scatter",
        mode: "markers",
        name: "What actually happened",
        marker: { color: dark ? "#fbbf24" : "#b45309", size: 7, symbol: "diamond" },
      });
    }
  }

  return (
    <div className="space-y-5">
      <PageHeader
        title="Interactive Forecast & Burden"
        subtitle="Pick a start week and see the next 4–12 weeks: the expected cases, when they peak, the total burden and how long hospitals would be above capacity."
      >
        {fcData?.is_hindcast && (
          <span className="pill pill-warning mt-2 uppercase">Hindcast (Uses Observed Future Weather)</span>
        )}
      </PageHeader>

      <section className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4 glass p-4">
        <OriginSelect weeks={weeks} value={origin} onChange={setOrigin} />

        <label className="text-xs space-y-1 block">
          <span className="font-medium text-ink-soft">
            Horizon: <span className="font-mono">{horizon} weeks</span>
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

        <label className="text-xs space-y-1 block">
          <span className="font-medium text-ink-soft">Weather assumption</span>
          <select
            aria-label="Weather mode"
            value={weatherMode}
            onChange={(e) => setWeatherMode(e.target.value as WeatherMode)}
            className="w-full field text-xs focus-visible:outline-none"
          >
            <option value="climatology">10-year average</option>
            <option value="persistence">Repeat start week</option>
            <option value="observed">Observed weather (hindcast)</option>
          </select>
        </label>

        <label className="text-xs space-y-1 block">
          <span className="font-medium text-ink-soft">Hospital capacity (cases/week)</span>
          <input
            aria-label="Hospital capacity cases per week"
            type="number"
            min={0}
            step={50}
            value={capacity}
            onChange={(e) => setCapacity(Number(e.target.value))}
            className="w-full border border-hair-strong bg-transparent px-2.5 py-1.5 font-mono text-xs focus-visible:outline-none"
          />
        </label>
        <p className="sm:col-span-2 lg:col-span-4 text-xs text-ink-muted">{WEATHER_HELP[weatherMode]}</p>
      </section>

      {fc.loading && <LoadingState label="Calibrating on the last 8 weeks and forecasting…" />}
      {fc.error && <ErrorState error={fc.error} onRetry={fc.reload} />}
      {!fc.loading && !fc.error && !fcData && <EmptyState message="Choose a start week." />}

      {fcData && !fc.loading && (
        <>
          <PlotlyChart
            dark={dark}
            data={traces}
            height={400}
            layout={{
              title: { text: `Forecast from the week of ${fcData.origin}` },
              xaxis: { title: { text: "Week" } },
              yaxis: { title: { text: "Reported cases per week" }, rangemode: "tozero" },
              shapes: [
                {
                  type: "line",
                  xref: "paper",
                  yref: "y",
                  x0: 0,
                  x1: 1,
                  y0: fcData.capacity_per_week,
                  y1: fcData.capacity_per_week,
                  line: { color: dark ? "#f43f5e" : "#e11d48", width: 1.5, dash: "dot" },
                },
                {
                  type: "line",
                  xref: "x",
                  yref: "paper",
                  x0: fcData.origin,
                  x1: fcData.origin,
                  y0: 0,
                  y1: 1,
                  line: { color: dark ? "#64748b" : "#94a3b8", width: 1, dash: "dash" },
                },
              ],
            }}
          />
          <p className="text-xs text-ink-soft">
            The shaded band is the 10th–90th percentile of past forecast errors at the same horizon, using
            only forecasts made before this start week. Because past errors were large during outbreaks, the
            band can sit above a small forecast. Red dotted line: capacity.
          </p>

          <section className="grid grid-cols-1 md:grid-cols-3 gap-4 text-sm">
            <div className="glass p-4 space-y-1">
              <div className="text-[11px] font-semibold uppercase tracking-wide text-ink-muted">
                Peak (Bisection)
              </div>
              <div className="text-xs text-ink-soft" data-testid="peak-status">
                {peakText(fcData.peak_status, fcData.primary_peak_week, fcData.target_weeks.length)}
              </div>
              <div className="text-xs">
                Week offset:{" "}
                <span data-testid="peak-week" className="font-mono font-semibold tabular-nums">
                  {fcData.primary_peak_week.toFixed(2)}
                </span>{" "}
                · cases/week:{" "}
                <span data-testid="peak-cases" className="font-mono font-semibold tabular-nums">
                  {fcData.primary_peak_cases.toFixed(1)}
                </span>
              </div>
            </div>

            <div className="glass p-4 space-y-1 text-xs">
              <div className="text-[11px] font-semibold uppercase tracking-wide text-ink-muted">
                Burden over {fcData.target_weeks.length} weeks
              </div>
              <div>
                Simpson 1/3 + 3/8:{" "}
                <span data-testid="burden-simpson" className="font-mono font-semibold tabular-nums">
                  {fcData.burden_simpson.toFixed(1)}
                </span>{" "}
                cases
              </div>
              <div>
                Trapezoid:{" "}
                <span data-testid="burden-trap" className="font-mono tabular-nums">
                  {fcData.burden_trapezoid.toFixed(1)}
                </span>{" "}
                · ODE total:{" "}
                <span className="font-mono tabular-nums">{fcData.burden_ode_cumulative.toFixed(1)}</span>
              </div>
              <div>
                Time above capacity:{" "}
                <span className="font-mono tabular-nums">
                  {fcData.refined_weeks_above_capacity.toFixed(2)} weeks
                </span>{" "}
                ({fcData.discrete_weeks_above_capacity} weekly points incl. start)
              </div>
            </div>

            <div className="glass p-4 space-y-1 text-xs">
              <div className="flex items-center justify-between">
                <span className="text-[11px] font-semibold uppercase tracking-wide text-ink-muted">
                  Heuristic risk
                </span>
                <RiskBadge level={fcData.risk_level} />
              </div>
              <ul className="list-disc pl-4 text-ink-soft">
                {fcData.risk_reasons.length > 0 ? (
                  fcData.risk_reasons.map((r, i) => <li key={i}>{r}</li>)
                ) : (
                  <li>No warning rule fired.</li>
                )}
              </ul>
              <div className="eyebrow">
                Fitted β₀ = <span className="font-mono">{fcData.beta0.toFixed(4)}</span> · next week{" "}
                {fmtInt(fcData.predicted_cases[0])} cases
              </div>
            </div>
          </section>
        </>
      )}
    </div>
  );
}
