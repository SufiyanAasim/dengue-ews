import { useState } from "react";
import { api } from "../../api/client";
import { OriginSelect, useHindcastOrigin } from "../../components/OriginSelect";
import { KatexBlock } from "../../components/KatexBlock";
import { PlotlyChart } from "../../components/PlotlyChart";
import { EmptyState, ErrorState, LoadingState } from "../../components/StateViews";
import { useApiQuery } from "../../hooks/useApi";
import { MethodIntro } from "../../components/MethodIntro";

export function MethodOdePage({ dark }: { dark: boolean }) {
  const { weeks, origin, setOrigin } = useHindcastOrigin(20);
  const [horizon, setHorizon] = useState(12);
  const res = useApiQuery(
    () => (origin ? api.postMethodOdeCompare({ origin, horizon_weeks: horizon }) : Promise.resolve(null)),
    [origin, horizon],
  );

  return (
    <div className="space-y-5">
      <header className="pb-1">
        <h1 className="page-title">Method 2: Euler vs Classical RK4</h1>
        <p className="page-sub mt-1">
          Step-size convergence study on the dengue SIR/SI ODE against SciPy DOP853 (rtol = 1e-10).
        </p>
      </header>

      <MethodIntro method="ode" />

      <KatexBlock
        tex={String.raw`y_{n+1} = y_n + \frac{h}{6}(k_1 + 2k_2 + 2k_3 + k_4), \quad \text{local error } \mathcal{O}(h^5),\ \text{global } \mathcal{O}(h^4)`}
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
            Horizon (weeks): <span className="font-mono">{horizon}w</span>
          </span>
          <input
            aria-label="ODE comparison horizon"
            type="range"
            min={6}
            max={20}
            step={2}
            value={horizon}
            onChange={(e) => setHorizon(Number(e.target.value))}
            className="range"
          />
        </label>
      </div>

      {res.loading && <LoadingState label="Running Euler vs RK4 solver study..." />}
      {res.error && <ErrorState error={res.error} onRetry={res.reload} />}
      {!res.loading && !res.error && !res.data && <EmptyState message="No ODE comparison." />}

      {res.data && (
        <>
          <div className="grid grid-cols-1 md:grid-cols-3 gap-4 glass glass-interactive p-4 text-xs tabular-nums">
            <div>
              <div className="eyebrow">Euler Observed Order</div>
              <div className="font-mono font-semibold">{res.data.euler_observed_order.toFixed(3)}</div>
            </div>
            <div>
              <div className="eyebrow">RK4 Observed Order</div>
              <div className="font-mono font-semibold">{res.data.rk4_observed_order.toFixed(3)}</div>
            </div>
            <div>
              <div className="eyebrow">Finest RK4 Diff vs SciPy DOP853</div>
              <div data-testid="scipy-diff" className="font-mono font-semibold">
                {res.data.rk4_finest_abs_diff_vs_scipy.toExponential(3)}
              </div>
            </div>
          </div>

          <div className="grid grid-cols-1 gap-3 lg:grid-cols-[minmax(0,1.85fr)_minmax(0,1fr)]">
            <PlotlyChart
              dark={dark}
              data={[
                {
                  x: res.data.euler.map((r) => r.h),
                  y: res.data.euler.map((r) => r.max_abs_error),
                  type: "scatter",
                  mode: "lines+markers",
                  name: "Euler",
                  line: { color: "#d97706" },
                },
                {
                  x: res.data.rk4.map((r) => r.h),
                  y: res.data.rk4.map((r) => r.max_abs_error),
                  type: "scatter",
                  mode: "lines+markers",
                  name: "RK4",
                  line: { color: dark ? "#2dd4bf" : "#0d9488" },
                },
              ]}
              layout={{
                title: { text: "Log-Log Max Error vs Step Size h" },
                xaxis: { title: { text: "h (weeks)" }, type: "log" },
                yaxis: { title: { text: "Max Abs Error" }, type: "log" },
              }}
            />
            <PlotlyChart
              dark={dark}
              data={[
                {
                  x: res.data.euler.map((r) => r.n_evals),
                  y: res.data.euler.map((r) => r.max_abs_error),
                  type: "scatter",
                  mode: "lines+markers",
                  name: "Euler",
                  line: { color: "#d97706" },
                },
                {
                  x: res.data.rk4.map((r) => r.n_evals),
                  y: res.data.rk4.map((r) => r.max_abs_error),
                  type: "scatter",
                  mode: "lines+markers",
                  name: "RK4",
                  line: { color: dark ? "#2dd4bf" : "#0d9488" },
                },
              ]}
              layout={{
                title: { text: "Error vs RHS Evaluations" },
                xaxis: { title: { text: "RHS Evaluations" }, type: "log" },
                yaxis: { title: { text: "Max Abs Error" }, type: "log" },
              }}
            />
          </div>

          <div className="glass overflow-x-auto">
            <table className="data-table tabular-nums">
              <thead>
                <tr>
                  <th className="p-2">h (weeks)</th>
                  <th className="p-2">Euler Evals</th>
                  <th className="p-2">Euler Max Err</th>
                  <th className="p-2">RK4 Evals</th>
                  <th className="p-2">RK4 Max Err</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-hair">
                {res.data.rk4.map((r, i) => (
                  <tr key={r.h} data-testid="trace-row">
                    <td className="p-2 font-mono">{r.h}</td>
                    <td className="p-2 font-mono">{res.data!.euler[i].n_evals}</td>
                    <td className="p-2 font-mono">{res.data!.euler[i].max_abs_error.toExponential(3)}</td>
                    <td className="p-2 font-mono">{r.n_evals}</td>
                    <td className="p-2 font-mono">{r.max_abs_error.toExponential(3)}</td>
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
