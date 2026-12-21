import { useEffect, useState } from "react";
import { api } from "../api/client";
import { PlotlyChart } from "../components/PlotlyChart";
import { EmptyState, ErrorState, LoadingState } from "../components/StateViews";
import { useApiQuery } from "../hooks/useApi";

export function ComparePage({ dark }: { dark: boolean }) {
  const origins = useApiQuery(() => api.getBacktestOrigins(), []);
  const [selectedOrigin, setSelectedOrigin] = useState<string>("");
  const [weatherMode, setWeatherMode] = useState<string>("climatology");

  useEffect(() => {
    if (origins.data && origins.data.length > 0 && !selectedOrigin) {
      setSelectedOrigin(origins.data[0].origin);
    }
  }, [origins.data, selectedOrigin]);

  const cmp = useApiQuery(
    () => (selectedOrigin ? api.getBacktestCompare(selectedOrigin, weatherMode) : Promise.resolve(null)),
    [selectedOrigin, weatherMode],
  );

  if (origins.loading) return <LoadingState label="Loading back-test origins..." />;
  if (origins.error) return <ErrorState error={origins.error} onRetry={origins.reload} />;

  const originList = origins.data ?? [];
  if (originList.length === 0) {
    return <EmptyState message="No back-test origins available." />;
  }

  return (
    <div className="space-y-5">
      <header className="pb-1">
        <h1 className="page-title">Forecast vs Actual (Strict No-Look-Ahead)</h1>
        <p className="page-sub mt-1">
          Select a past origin to compare the causal model forecast against realized cases and both baselines.
        </p>
      </header>

      <section className="flex flex-wrap gap-4 glass p-4 text-xs">
        <label className="space-y-1">
          <span className="block font-medium text-ink-soft">Past Origin</span>
          <select
            aria-label="Past forecast origin"
            value={selectedOrigin}
            onChange={(e) => setSelectedOrigin(e.target.value)}
            className="field font-mono"
          >
            {originList.map((o) => (
              <option key={o.origin} value={o.origin}>
                {o.season} — {o.origin}
              </option>
            ))}
          </select>
        </label>

        <label className="space-y-1">
          <span className="block font-medium text-ink-soft">Weather Mode</span>
          <select
            aria-label="Comparison weather mode"
            value={weatherMode}
            onChange={(e) => setWeatherMode(e.target.value)}
            className="field"
          >
            <option value="climatology">Climatology (Headline)</option>
            <option value="persistence">Persistence</option>
            <option value="observed">Observed (Hindcast)</option>
          </select>
        </label>
      </section>

      {cmp.loading && <LoadingState label="Computing causal comparison..." />}
      {cmp.error && <ErrorState error={cmp.error} onRetry={cmp.reload} />}

      {cmp.data && (
        <>
          <PlotlyChart
            dark={dark}
            data={[
              {
                x: cmp.data.target_weeks,
                y: cmp.data.actual_cases,
                type: "scatter",
                mode: "lines+markers",
                name: "Actual Observed",
                line: { color: "#0f172a", width: 2.5 },
              },
              {
                x: cmp.data.target_weeks,
                y: cmp.data.predicted_cases,
                type: "scatter",
                mode: "lines+markers",
                name: cmp.data.is_hindcast ? "Model (Hindcast)" : `Model (${cmp.data.weather_mode})`,
                line: { color: dark ? "#2dd4bf" : "#0d9488", width: 2.5 },
              },
              {
                x: cmp.data.target_weeks,
                y: cmp.data.persistence,
                type: "scatter",
                mode: "lines",
                name: "Persistence Baseline",
                line: { color: "#64748b", dash: "dash" },
              },
              {
                x: cmp.data.target_weeks,
                y: cmp.data.seasonal_naive,
                type: "scatter",
                mode: "lines",
                name: "Seasonal Naive Baseline",
                line: { color: "#d97706", dash: "dot" },
              },
            ]}
            layout={{
              title: { text: `Origin ${cmp.data.origin} — Forecast vs Actual` },
              xaxis: { title: { text: "Target Week" } },
              yaxis: { title: { text: "Reported Cases / Week" } },
            }}
          />

          <div className="grid grid-cols-3 gap-4 glass glass-interactive p-4 text-xs tabular-nums">
            <div>
              <div className="eyebrow">MAE</div>
              <div className="font-mono text-base font-semibold">
                {cmp.data.mae !== null ? cmp.data.mae.toFixed(2) : "N/A"}
              </div>
            </div>
            <div>
              <div className="eyebrow">RMSE</div>
              <div className="font-mono text-base font-semibold">
                {cmp.data.rmse !== null ? cmp.data.rmse.toFixed(2) : "N/A"}
              </div>
            </div>
            <div>
              <div className="eyebrow">Mean Rel Error (actual &gt;= 5)</div>
              <div className="font-mono text-base font-semibold">
                {cmp.data.mean_relative_error_ge5 !== null
                  ? `${(cmp.data.mean_relative_error_ge5 * 100).toFixed(1)}%`
                  : "N/A"}
              </div>
            </div>
          </div>
        </>
      )}
    </div>
  );
}
