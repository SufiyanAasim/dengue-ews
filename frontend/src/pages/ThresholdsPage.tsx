import { useEffect, useMemo, useState } from "react";
import type { Shape } from "plotly.js";
import { api } from "../api/client";
import { OriginSelect, observedWeeks, outbreakSuggestions } from "../components/OriginSelect";
import { PlotlyChart } from "../components/PlotlyChart";
import { PageHeader, StatCard } from "../components/StatCard";
import { EmptyState, ErrorState, LoadingState } from "../components/StateViews";
import { useApiQuery } from "../hooks/useApi";

export function ThresholdsPage({ dark }: { dark: boolean }) {
  const weather = useApiQuery(() => api.getWeather(), []);
  const cases = useApiQuery(() => api.getCases(), []);
  const weeks = observedWeeks(cases.data);
  const suggestions = useMemo(() => outbreakSuggestions(cases.data), [cases.data]);
  const [origin, setOrigin] = useState<string>("");

  useEffect(() => {
    if (!origin && weeks.length > 0) setOrigin(weeks[0]);
  }, [origin, weeks]);

  // beta0 is fitted on the 8 weeks up to the chosen week (same calibration as the forecast).
  const fit = useApiQuery(
    () =>
      origin
        ? api.postForecast({
            origin,
            horizon_weeks: 4,
            weather_mode: "climatology",
            capacity_per_week: 500,
          })
        : Promise.resolve(null),
    [origin],
  );
  const beta0 = fit.data?.beta0;
  const curve = useApiQuery(
    () => (beta0 !== undefined ? api.postMethodThresholdsDemo({ beta0, tol: 1e-6 }) : Promise.resolve(null)),
    [beta0],
  );

  if (weather.loading || cases.loading) return <LoadingState label="Loading weather…" />;
  if (weather.error) return <ErrorState error={weather.error} onRetry={weather.reload} />;
  if (cases.error) return <ErrorState error={cases.error} onRetry={cases.reload} />;

  const wRows = weather.data ?? [];
  const t = curve.data;
  const hasBand = !!t && t.t_low_c !== null && t.t_high_c !== null;
  const accent = dark ? "#2dd4bf" : "#0d9488";

  const bandShapes: Partial<Shape>[] = hasBand
    ? [
        {
          type: "rect",
          xref: "paper",
          yref: "y",
          x0: 0,
          x1: 1,
          y0: t.t_low_c ?? 0,
          y1: t.t_high_c ?? 0,
          fillcolor: dark ? "rgba(45, 212, 191, 0.14)" : "rgba(15, 118, 110, 0.12)",
          line: { width: 0 },
        },
      ]
    : [];
  const weeksInBand = hasBand
    ? wRows.filter((w) => w.avg_temp >= (t.t_low_c ?? 0) && w.avg_temp <= (t.t_high_c ?? 0)).length
    : 0;

  return (
    <div className="space-y-5">
      <PageHeader
        title="Critical Temperature Thresholds (R₀² = 1)"
        subtitle="Dengue can only grow when the basic reproduction number R₀ is above 1. R₀ depends on temperature through mosquito biting, survival and incubation, so there is a temperature band where outbreaks can grow. Newton–Raphson finds its edges."
      />

      <section className="grid grid-cols-1 md:grid-cols-3 gap-4 glass p-4">
        <OriginSelect
          weeks={weeks}
          value={origin}
          onChange={setOrigin}
          label="Calibrate transmission at week"
          ariaLabel="Calibration week"
        />
        <div className="md:col-span-2 text-xs text-ink-soft space-y-2">
          <p>
            The transmission scale β₀ is fitted to the 8 weeks up to this week, exactly as the forecast does.
            Late in a season it is small and R₀ stays below 1 at every temperature.
          </p>
          {suggestions.length > 0 && (
            <div className="flex flex-wrap items-center gap-2">
              <span>Try an outbreak build-up:</span>
              {suggestions.map((w) => (
                <button
                  key={w}
                  type="button"
                  onClick={() => setOrigin(w)}
                  className="border border-hair-strong px-2 py-0.5 font-mono bg-hover focus-visible:outline-none"
                >
                  {w}
                </button>
              ))}
            </div>
          )}
        </div>
      </section>

      {(fit.loading || curve.loading) && <LoadingState label="Calibrating and solving R₀²(T) = 1…" />}
      {fit.error && <ErrorState error={fit.error} onRetry={fit.reload} />}
      {curve.error && <ErrorState error={curve.error} onRetry={curve.reload} />}
      {!fit.loading && !curve.loading && !t && !fit.error && !curve.error && (
        <EmptyState message="Choose a week." />
      )}

      {t && !curve.loading && !fit.loading && (
        <>
          <section className="grid grid-cols-2 lg:grid-cols-4 gap-3" aria-label="Threshold results">
            <StatCard
              label="Status"
              tone={hasBand ? "warn" : "good"}
              value={
                <span className="text-base">
                  {hasBand ? "Transmission possible" : "No sustained transmission"}
                </span>
              }
              hint={`max R₀² = ${t.max_r0_squared.toFixed(3)} · β₀ = ${beta0?.toFixed(4)}`}
            />
            <StatCard
              label="Optimum T (Golden Section)"
              value={`${t.t_opt_c.toFixed(2)} °C`}
              hint="Temperature where R₀² is largest"
            />
            <StatCard
              label="Lower threshold"
              value={t.t_low_c !== null ? `${t.t_low_c.toFixed(2)} °C` : "—"}
              hint={
                t.lower
                  ? `Newton ${t.lower.newton_trace.length} vs Bisection ${t.lower.bisection_trace.length} iterations`
                  : "No root: R₀² < 1 everywhere"
              }
            />
            <StatCard
              label="Upper threshold"
              value={t.t_high_c !== null ? `${t.t_high_c.toFixed(2)} °C` : "—"}
              hint={
                t.upper
                  ? `Newton ${t.upper.newton_trace.length} vs Bisection ${t.upper.bisection_trace.length} iterations`
                  : "No root: R₀² < 1 everywhere"
              }
            />
          </section>

          <div className="grid grid-cols-1 xl:grid-cols-2 gap-4">
            <PlotlyChart
              dark={dark}
              height={340}
              data={[
                {
                  x: t.temps,
                  y: t.r0_squared_minus_1.map((v) => v + 1),
                  type: "scatter",
                  mode: "lines",
                  name: "R₀²(T)",
                  line: { color: accent, width: 2.5 },
                },
                ...(hasBand
                  ? [
                      {
                        x: [t.t_low_c ?? 0, t.t_high_c ?? 0],
                        y: [1, 1],
                        type: "scatter" as const,
                        mode: "markers" as const,
                        name: "Thresholds (R₀² = 1)",
                        marker: { color: dark ? "#f43f5e" : "#e11d48", size: 9 },
                      },
                    ]
                  : []),
              ]}
              layout={{
                title: { text: "R₀² against temperature" },
                xaxis: { title: { text: "Temperature (°C)" } },
                yaxis: { title: { text: "R₀²" }, rangemode: "tozero" },
                shapes: [
                  {
                    type: "line",
                    xref: "paper",
                    x0: 0,
                    x1: 1,
                    y0: 1,
                    y1: 1,
                    line: { color: dark ? "#f43f5e" : "#e11d48", width: 1.2, dash: "dot" },
                  },
                ],
              }}
            />
            <PlotlyChart
              dark={dark}
              height={340}
              data={[
                {
                  x: wRows.map((w) => w.week_start),
                  y: wRows.map((w) => w.avg_temp),
                  type: "scatter",
                  mode: "lines",
                  name: "Weekly mean temperature",
                  line: { color: accent, width: 1.6 },
                },
              ]}
              layout={{
                title: {
                  text: hasBand
                    ? `Karachi weekly temperature · ${weeksInBand} of ${wRows.length} weeks inside the band`
                    : "Karachi weekly temperature",
                },
                shapes: bandShapes,
                showlegend: false,
                xaxis: { title: { text: "Week" } },
                yaxis: { title: { text: "Temperature (°C)" } },
              }}
            />
          </div>
        </>
      )}

      <aside className="callout text-xs text-ink-soft">
        <strong>Scale Dependence Note:</strong> the thresholds depend on the fitted transmission scale β₀ as
        well as the Mordecai et al. (2017) thermal traits, so they move from week to week. They show where
        growth is possible under the model, not a guaranteed outbreak.
      </aside>
    </div>
  );
}
