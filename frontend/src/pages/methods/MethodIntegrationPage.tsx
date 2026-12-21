import { useState } from "react";
import { api } from "../../api/client";
import { OriginSelect, useHindcastOrigin } from "../../components/OriginSelect";
import { KatexBlock } from "../../components/KatexBlock";
import { PlotlyChart } from "../../components/PlotlyChart";
import { EmptyState, ErrorState, LoadingState } from "../../components/StateViews";
import { useApiQuery } from "../../hooks/useApi";
import { MethodIntro } from "../../components/MethodIntro";

export function MethodIntegrationPage({ dark }: { dark: boolean }) {
  const { weeks, origin, setOrigin } = useHindcastOrigin(20);
  const [horizon, setHorizon] = useState(12);
  const res = useApiQuery(
    () =>
      origin
        ? api.postMethodIntegrationDengue({
            origin,
            horizon_weeks: horizon,
            capacity_per_week: 500,
          })
        : Promise.resolve(null),
    [origin, horizon],
  );

  return (
    <div className="space-y-5">
      <header className="pb-1">
        <h1 className="page-title">Method 6: Numerical Integration (Trapezoid &amp; Simpson 1/3 + 3/8)</h1>
        <p className="page-sub mt-1">
          Outbreak burden quadrature compared with ODE cumulative incidence and SciPy integrate.
        </p>
      </header>

      <MethodIntro method="integration" />

      <KatexBlock
        tex={String.raw`\int_a^b f(t)\,dt \approx \frac{h}{3}\left[f_0 + 4\sum_{\text{odd}} f_i + 2\sum_{\text{even}} f_i + f_n\right] \quad (+ \tfrac{3h}{8}\text{ on last 3 intervals if } n \text{ odd})`}
      />

      <div className="grid grid-cols-1 md:grid-cols-3 gap-4 items-end glass p-4 text-xs">
        <OriginSelect
          weeks={weeks}
          value={origin}
          onChange={setOrigin}
          label="Start week (model fitted up to here)"
          ariaLabel="Start week"
        />
        <label className="space-y-1 block max-w-xs">
          <span className="font-medium">
            Integration Horizon (weeks): <span className="font-mono">{horizon}w</span>
          </span>
          <input
            aria-label="Integration horizon weeks"
            type="range"
            min={5}
            max={20}
            step={1}
            value={horizon}
            onChange={(e) => setHorizon(Number(e.target.value))}
            className="range"
          />
        </label>
      </div>

      {res.loading && <LoadingState label="Running quadrature comparison..." />}
      {res.error && <ErrorState error={res.error} onRetry={res.reload} />}
      {!res.loading && !res.error && !res.data && <EmptyState message="No integration result." />}

      {res.data && (
        <>
          <div className="grid grid-cols-2 md:grid-cols-4 gap-4 glass glass-interactive p-4 text-xs tabular-nums">
            <div>
              <div className="eyebrow">Simpson 1/3 + 3/8</div>
              <div className="font-mono font-semibold">{res.data.simpson_total.toFixed(2)}</div>
            </div>
            <div>
              <div className="eyebrow">ODE Cumulative C</div>
              <div className="font-mono font-semibold">{res.data.ode_cumulative_total.toFixed(2)}</div>
            </div>
            <div>
              <div className="eyebrow">SciPy Simpson</div>
              <div className="font-mono font-semibold">{res.data.scipy_simpson.toFixed(2)}</div>
            </div>
            <div>
              <div className="eyebrow">|Trapezoid - SciPy|</div>
              <div data-testid="scipy-diff" className="font-mono font-semibold">
                {res.data.abs_diff_trapezoid.toExponential(3)}
              </div>
            </div>
          </div>

          <div className="grid grid-cols-1 gap-3 lg:grid-cols-[minmax(0,1.85fr)_minmax(0,1fr)]">
            <PlotlyChart
              dark={dark}
              data={[
                {
                  x: res.data.t_weekly,
                  y: res.data.weekly_incidence,
                  type: "scatter",
                  mode: "lines+markers",
                  fill: "tozeroy",
                  name: "Weekly Incidence",
                  line: { color: dark ? "#2dd4bf" : "#0d9488" },
                },
              ]}
              layout={{
                title: { text: "Integrated Incidence Curve" },
                xaxis: { title: { text: "Week" } },
                yaxis: { title: { text: "Cases / Week" } },
              }}
            />
            <PlotlyChart
              dark={dark}
              data={[
                {
                  x: res.data.convergence.map((c) => c.n_intervals),
                  y: res.data.convergence.map((c) => Math.max(c.trapezoid_abs_err, 1e-12)),
                  type: "scatter",
                  mode: "lines+markers",
                  name: "Trapezoid |Err|",
                  line: { color: "#d97706" },
                },
                {
                  x: res.data.convergence.map((c) => c.n_intervals),
                  y: res.data.convergence.map((c) => Math.max(c.simpson_abs_err, 1e-12)),
                  type: "scatter",
                  mode: "lines+markers",
                  name: "Simpson |Err|",
                  line: { color: dark ? "#2dd4bf" : "#0d9488" },
                },
              ]}
              layout={{
                title: { text: "Quadrature Error vs Interval Count n" },
                xaxis: { title: { text: "Intervals n" }, type: "log" },
                yaxis: { title: { text: "|Quadrature - ODE C|" }, type: "log" },
              }}
            />
          </div>

          <div className="glass overflow-x-auto">
            <table className="data-table tabular-nums">
              <thead>
                <tr>
                  <th className="p-2">Intervals (n)</th>
                  <th className="p-2">Trapezoid |Err|</th>
                  <th className="p-2">Simpson |Err|</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-hair">
                {res.data.convergence.map((c) => (
                  <tr key={c.n_intervals} data-testid="trace-row">
                    <td className="p-2 font-mono">{c.n_intervals}</td>
                    <td className="p-2 font-mono">{c.trapezoid_abs_err.toFixed(4)}</td>
                    <td className="p-2 font-mono">{c.simpson_abs_err.toFixed(4)}</td>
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
