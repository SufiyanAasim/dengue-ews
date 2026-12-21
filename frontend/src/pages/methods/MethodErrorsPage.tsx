import { useEffect, useState } from "react";
import { api } from "../../api/client";
import { KatexBlock } from "../../components/KatexBlock";
import { PlotlyChart } from "../../components/PlotlyChart";
import { EmptyState, ErrorState, LoadingState } from "../../components/StateViews";
import { useApiQuery } from "../../hooks/useApi";
import { MethodIntro } from "../../components/MethodIntro";

export function MethodErrorsPage({ dark }: { dark: boolean }) {
  const origins = useApiQuery(() => api.getBacktestOrigins(), []);
  const [selectedOrigin, setSelectedOrigin] = useState("");

  useEffect(() => {
    if (origins.data && origins.data.length > 0 && !selectedOrigin) {
      setSelectedOrigin(origins.data[0].origin);
    }
  }, [origins.data, selectedOrigin]);

  const worked = useApiQuery(
    () => (selectedOrigin ? api.getMethodErrorsWorked(selectedOrigin, "climatology") : Promise.resolve(null)),
    [selectedOrigin],
  );

  if (origins.loading) return <LoadingState label="Loading origins..." />;
  if (origins.error) return <ErrorState error={origins.error} onRetry={origins.reload} />;

  return (
    <div className="space-y-5">
      <header className="pb-1">
        <h1 className="page-title">Method 7: Error Analysis (Worked Back-Test Arithmetic)</h1>
        <p className="page-sub mt-1">
          MAE, RMSE, and Relative Error (where actual &ge; 5 cases per D11) for a chosen origin.
        </p>
      </header>

      <MethodIntro method="errors" />

      <KatexBlock
        tex={String.raw`\mathrm{MAE} = \frac{1}{n}\sum |y_i - \hat{y}_i|, \quad \mathrm{RMSE} = \sqrt{\frac{1}{n}\sum (y_i - \hat{y}_i)^2}`}
      />

      <div className="glass p-4 text-xs">
        <label className="space-y-1 block max-w-xs">
          <span className="font-medium">Back-Test Origin</span>
          <select
            aria-label="Error analysis origin"
            value={selectedOrigin}
            onChange={(e) => setSelectedOrigin(e.target.value)}
            className="w-full field font-mono"
          >
            {(origins.data ?? []).map((o) => (
              <option key={o.origin} value={o.origin}>
                {o.season} — {o.origin}
              </option>
            ))}
          </select>
        </label>
      </div>

      {worked.loading && <LoadingState label="Computing worked error table..." />}
      {worked.error && <ErrorState error={worked.error} onRetry={worked.reload} />}
      {!worked.loading && !worked.error && !worked.data && <EmptyState message="No error rows." />}

      {worked.data && (
        <>
          <div className="grid grid-cols-1 md:grid-cols-3 gap-4 glass glass-interactive p-4 text-xs tabular-nums">
            <div>
              <div className="eyebrow">MAE</div>
              <div className="font-mono font-semibold">
                {worked.data.mae !== null ? worked.data.mae.toFixed(2) : "N/A"}
              </div>
            </div>
            <div>
              <div className="eyebrow">RMSE</div>
              <div className="font-mono font-semibold">
                {worked.data.rmse !== null ? worked.data.rmse.toFixed(2) : "N/A"}
              </div>
            </div>
            <div>
              <div className="eyebrow">Mean Rel Error (&ge; 5)</div>
              <div className="font-mono font-semibold">
                {worked.data.mean_relative_error_ge5 !== null
                  ? `${(worked.data.mean_relative_error_ge5 * 100).toFixed(1)}%`
                  : "N/A"}
              </div>
            </div>
          </div>

          <PlotlyChart
            dark={dark}
            data={[
              {
                x: worked.data.rows.map((r) => r.target_week),
                y: worked.data.rows.map((r) => r.abs_error),
                type: "bar",
                name: "|Actual - Predicted|",
                marker: { color: dark ? "#2dd4bf" : "#0d9488" },
              },
            ]}
            layout={{
              title: { text: `Per-Horizon Absolute Errors from ${worked.data.origin}` },
              xaxis: { title: { text: "Target Week" } },
              yaxis: { title: { text: "Absolute Error (cases)" } },
            }}
          />

          <div className="glass overflow-x-auto">
            <table className="data-table tabular-nums">
              <thead>
                <tr>
                  <th className="p-2">h</th>
                  <th className="p-2">Target Week</th>
                  <th className="p-2">Actual</th>
                  <th className="p-2">Predicted</th>
                  <th className="p-2">|e|</th>
                  <th className="p-2">e^2</th>
                  <th className="p-2">Rel Err (&ge; 5)</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-hair">
                {worked.data.rows.map((r) => (
                  <tr key={r.horizon} data-testid="trace-row">
                    <td className="p-2 font-mono">{r.horizon}</td>
                    <td className="p-2 font-mono">{r.target_week}</td>
                    <td className="p-2 font-mono">{r.actual !== null ? r.actual.toFixed(1) : "N/A"}</td>
                    <td className="p-2 font-mono">{r.predicted.toFixed(1)}</td>
                    <td className="p-2 font-mono">{r.abs_error !== null ? r.abs_error.toFixed(2) : "N/A"}</td>
                    <td className="p-2 font-mono">{r.sq_error !== null ? r.sq_error.toFixed(1) : "N/A"}</td>
                    <td className="p-2 font-mono">
                      {r.rel_error_ge5 !== null ? `${(r.rel_error_ge5 * 100).toFixed(1)}%` : "Excluded (<5)"}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </>
      )}
    </div>
  );
}
