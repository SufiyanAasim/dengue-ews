import { useState } from "react";
import { api } from "../../api/client";
import { KatexBlock } from "../../components/KatexBlock";
import { PlotlyChart } from "../../components/PlotlyChart";
import { EmptyState, ErrorState, LoadingState } from "../../components/StateViews";
import { useApiQuery } from "../../hooks/useApi";
import { MethodIntro } from "../../components/MethodIntro";

export function MethodInterpolationPage({ dark }: { dark: boolean }) {
  const [rungeDeg, setRungeDeg] = useState(10);
  const res = useApiQuery(() => api.postMethodInterpolationDengue(rungeDeg), [rungeDeg]);

  return (
    <div className="space-y-5">
      <header className="pb-1">
        <h1 className="page-title">Method 1: Interpolation &amp; Runge Phenomenon</h1>
        <p className="page-sub mt-1">
          Real flagged gap filled by Linear and Newton Divided-Difference interpolation (degree &le; 3), plus
          high-degree Runge oscillation.
        </p>
      </header>

      <MethodIntro method="interpolation" />

      <KatexBlock
        tex={String.raw`P_n(x) = f[x_0] + \sum_{k=1}^{n} f[x_0,\dots,x_k] \prod_{j=0}^{k-1}(x - x_j)`}
      />

      <div className="glass p-4 text-xs">
        <label className="space-y-1 block max-w-xs">
          <span className="font-medium">
            Runge Polynomial Degree: <span className="font-mono">{rungeDeg}</span>
          </span>
          <input
            aria-label="Runge polynomial degree"
            type="range"
            min={4}
            max={16}
            step={2}
            value={rungeDeg}
            onChange={(e) => setRungeDeg(Number(e.target.value))}
            className="range"
          />
        </label>
      </div>

      {res.loading && <LoadingState label="Running interpolation method..." />}
      {res.error && <ErrorState error={res.error} onRetry={res.reload} />}
      {!res.loading && !res.error && !res.data && <EmptyState message="No interpolation result." />}

      {res.data && (
        <>
          <div className="grid grid-cols-1 md:grid-cols-3 gap-4 glass glass-interactive p-4 text-xs tabular-nums">
            <div>
              <div className="eyebrow">SciPy Linear Cross-Check</div>
              <div className="font-mono font-semibold">
                {res.data.scipy_linear_fill[0]?.toFixed(4)} (week 0)
              </div>
            </div>
            <div>
              <div className="eyebrow">Max |Linear - SciPy|</div>
              <div data-testid="scipy-diff" className="font-mono font-semibold">
                {res.data.max_abs_diff_vs_scipy.toExponential(3)}
              </div>
            </div>
            <div>
              <div className="eyebrow">Runge Max Error (deg {res.data.runge.degree})</div>
              <div className="font-mono font-semibold">{res.data.runge.max_abs_error.toFixed(4)}</div>
            </div>
          </div>

          <div className="grid grid-cols-1 gap-3 lg:grid-cols-[minmax(0,1.85fr)_minmax(0,1fr)]">
            <PlotlyChart
              dark={dark}
              data={[
                {
                  x: res.data.window_weeks,
                  y: res.data.linear_fill,
                  type: "scatter",
                  mode: "lines+markers",
                  name: "Linear Fill",
                  line: { color: dark ? "#2dd4bf" : "#0d9488" },
                },
                {
                  x: res.data.window_weeks,
                  y: res.data.newton_fill,
                  type: "scatter",
                  mode: "lines+markers",
                  name: "Newton Div-Diff Fill",
                  line: { color: "#d97706", dash: "dot" },
                },
              ]}
              layout={{
                title: { text: "Real Flagged Gap Window Fill" },
                xaxis: { title: { text: "Week Start" } },
                yaxis: { title: { text: "Cases" } },
              }}
            />
            <PlotlyChart
              dark={dark}
              data={[
                {
                  x: res.data.runge.x_dense,
                  y: res.data.runge.y_true,
                  type: "scatter",
                  mode: "lines",
                  name: "1 / (1 + 25 x^2)",
                  line: { color: "#475569" },
                },
                {
                  x: res.data.runge.x_dense,
                  y: res.data.runge.y_newton_poly,
                  type: "scatter",
                  mode: "lines",
                  name: `Newton Poly (deg ${res.data.runge.degree})`,
                  line: { color: dark ? "#f43f5e" : "#e11d48" },
                },
              ]}
              layout={{
                title: { text: "Runge Phenomenon on Equispaced Nodes" },
                xaxis: { title: { text: "x" } },
                yaxis: { title: { text: "f(x)" } },
              }}
            />
          </div>

          <div className="glass overflow-x-auto">
            <table className="data-table tabular-nums">
              <thead>
                <tr>
                  <th className="p-2">Week</th>
                  <th className="p-2">Interpolated?</th>
                  <th className="p-2">Linear</th>
                  <th className="p-2">Newton</th>
                  <th className="p-2">SciPy Linear</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-hair">
                {res.data.window_weeks.map((w, idx) => (
                  <tr key={w} data-testid="trace-row">
                    <td className="p-2 font-mono">{w}</td>
                    <td className="p-2">{res.data!.is_interpolated[idx] ? "Yes" : "No"}</td>
                    <td className="p-2 font-mono">{res.data!.linear_fill[idx].toFixed(2)}</td>
                    <td className="p-2 font-mono">{res.data!.newton_fill[idx].toFixed(2)}</td>
                    <td className="p-2 font-mono">{res.data!.scipy_linear_fill[idx].toFixed(2)}</td>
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
