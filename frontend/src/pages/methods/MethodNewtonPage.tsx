import { useState } from "react";
import { api } from "../../api/client";
import { OriginSelect, useHindcastOrigin } from "../../components/OriginSelect";
import { KatexBlock } from "../../components/KatexBlock";
import { PlotlyChart } from "../../components/PlotlyChart";
import { EmptyState, ErrorState, LoadingState } from "../../components/StateViews";
import { useApiQuery } from "../../hooks/useApi";
import { MethodIntro } from "../../components/MethodIntro";

export function MethodNewtonPage({ dark }: { dark: boolean }) {
  const [side, setSide] = useState<"lower" | "upper">("lower");
  const [tol, setTol] = useState(1e-6);
  const [hoverIt, setHoverIt] = useState<number | null>(null);
  const { weeks, origin, setOrigin } = useHindcastOrigin(4);
  // R0^2(T) - 1 only has roots when transmission is strong enough, so beta0 is fitted at a
  // chosen week (default: the 2013 outbreak build-up) instead of the late-season latest fit.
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
  const res = useApiQuery(
    () => (beta0 !== undefined ? api.postMethodThresholdsDemo({ beta0, tol }) : Promise.resolve(null)),
    [beta0, tol],
  );

  const detail = res.data ? (side === "lower" ? res.data.lower : res.data.upper) : null;

  return (
    <div className="space-y-5">
      <header className="pb-1">
        <h1 className="page-title">Method 4: Newton-Raphson vs Bisection on R0^2(T) - 1 = 0</h1>
        <p className="page-sub mt-1">
          Quadratic convergence of Newton-Raphson compared against Bisection and SciPy brentq.
        </p>
      </header>

      <MethodIntro method="newton" />

      <KatexBlock tex={String.raw`T_{k+1} = T_k - \frac{R_0^2(T_k) - 1}{\frac{d}{dT} R_0^2(T_k)}`} />

      <div className="flex flex-wrap items-end gap-4 glass p-4 text-xs">
        <div className="w-56">
          <OriginSelect
            weeks={weeks}
            value={origin}
            onChange={setOrigin}
            label="Fit transmission β₀ at week"
            ariaLabel="Calibration week"
          />
        </div>
        <label className="space-y-1">
          <span className="block font-medium">Root Branch</span>
          <select
            aria-label="Root branch"
            value={side}
            onChange={(e) => setSide(e.target.value as "lower" | "upper")}
            className="field"
          >
            <option value="lower">Lower Root (T_low)</option>
            <option value="upper">Upper Root (T_high)</option>
          </select>
        </label>
        <label className="space-y-1">
          <span className="block font-medium">Tolerance</span>
          <select
            aria-label="Newton tolerance"
            value={tol}
            onChange={(e) => setTol(Number(e.target.value))}
            className="field font-mono"
          >
            <option value={1e-4}>1e-4</option>
            <option value={1e-6}>1e-6</option>
            <option value={1e-8}>1e-8</option>
          </select>
        </label>
      </div>

      {(fit.loading || res.loading) && <LoadingState label="Running Newton-Raphson & Bisection..." />}
      {fit.error && <ErrorState error={fit.error} onRetry={fit.reload} />}
      {res.error && <ErrorState error={res.error} onRetry={res.reload} />}
      {!fit.loading && !res.loading && !res.error && res.data && !detail && (
        <EmptyState
          message={`No root: with β₀ = ${beta0?.toFixed(4)} the largest R₀² is ${res.data.max_r0_squared.toFixed(3)}, below 1 at every temperature. Pick a week earlier in an outbreak.`}
        />
      )}

      {res.data && detail && (
        <>
          <div className="grid grid-cols-1 md:grid-cols-3 gap-4 glass glass-interactive p-4 text-xs tabular-nums">
            <div>
              <div className="eyebrow">Newton Root ({side})</div>
              <div className="font-mono font-semibold">{detail.newton_root.toFixed(6)} C</div>
            </div>
            <div>
              <div className="eyebrow">SciPy brentq Root</div>
              <div className="font-mono font-semibold">{detail.scipy_brentq_root.toFixed(6)} C</div>
            </div>
            <div>
              <div className="eyebrow">|Newton - SciPy|</div>
              <div data-testid="scipy-diff" className="font-mono font-semibold">
                {detail.abs_diff_vs_scipy.toExponential(3)}
              </div>
            </div>
          </div>

          <div className="grid grid-cols-1 gap-3 lg:grid-cols-[minmax(0,1.85fr)_minmax(0,1fr)]">
            <PlotlyChart
              dark={dark}
              data={[
                {
                  x: res.data.temps,
                  y: res.data.r0_squared_minus_1,
                  type: "scatter",
                  mode: "lines",
                  name: "R0^2(T) - 1",
                  line: { color: dark ? "#2dd4bf" : "#0d9488" },
                },
                {
                  x: detail.newton_trace.map((r) => r.x),
                  y: detail.newton_trace.map((r) => r.fx),
                  type: "scatter",
                  mode: "markers",
                  name: "Newton Iterates",
                  marker: { size: 8, color: dark ? "#f43f5e" : "#e11d48" },
                },
              ]}
              layout={{
                title: { text: "R0^2(T) - 1 & Newton Iterates (hover a table row for its tangent)" },
                shapes: (() => {
                  const r = hoverIt === null ? undefined : detail.newton_trace[hoverIt];
                  if (!r) return [];
                  const span = 1.5;
                  return [
                    {
                      type: "line" as const,
                      x0: r.x - span,
                      x1: r.x + span,
                      y0: r.fx - r.dfx * span,
                      y1: r.fx + r.dfx * span,
                      line: { color: dark ? "#38bdf8" : "#0284c7", width: 2, dash: "dash" as const },
                    },
                    {
                      type: "line" as const,
                      x0: r.x,
                      x1: r.x,
                      yref: "paper" as const,
                      y0: 0,
                      y1: 1,
                      line: { color: dark ? "#f59e0b" : "#d97706", width: 1, dash: "dot" as const },
                    },
                  ];
                })(),
                xaxis: { title: { text: "Temperature (C)" } },
                yaxis: { title: { text: "R0^2(T) - 1" } },
              }}
            />
            <PlotlyChart
              dark={dark}
              data={[
                {
                  x: detail.newton_trace.map((r) => r.iteration),
                  y: detail.newton_trace.map((r) => Math.max(Math.abs(r.fx), 1e-16)),
                  type: "scatter",
                  mode: "lines+markers",
                  name: "Newton-Raphson",
                  line: { color: dark ? "#f43f5e" : "#e11d48" },
                },
                {
                  x: detail.bisection_trace.map((r) => r.iteration),
                  y: detail.bisection_trace.map((r) => Math.max(Math.abs(r.f_mid), 1e-16)),
                  type: "scatter",
                  mode: "lines+markers",
                  name: "Bisection",
                  line: { color: dark ? "#2dd4bf" : "#0d9488" },
                },
              ]}
              layout={{
                title: { text: "Log Residual |f(T_k)|: Newton vs Bisection" },
                xaxis: { title: { text: "Iteration" } },
                yaxis: { title: { text: "|Residual|" }, type: "log" },
              }}
            />
          </div>

          <div className="glass overflow-x-auto">
            <table className="data-table tabular-nums">
              <thead>
                <tr>
                  <th className="p-2">Iter</th>
                  <th className="p-2">T_k (C)</th>
                  <th className="p-2">f(T_k)</th>
                  <th className="p-2">f'(T_k)</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-hair">
                {detail.newton_trace.map((r, idx) => (
                  <tr
                    key={r.iteration}
                    data-testid="trace-row"
                    data-active={hoverIt === idx}
                    onMouseEnter={() => setHoverIt(idx)}
                    onMouseLeave={() => setHoverIt(null)}
                  >
                    <td className="p-2 font-mono">{r.iteration}</td>
                    <td className="p-2 font-mono">{r.x.toFixed(6)}</td>
                    <td className="p-2 font-mono">{r.fx.toExponential(3)}</td>
                    <td className="p-2 font-mono">{r.dfx.toFixed(4)}</td>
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
