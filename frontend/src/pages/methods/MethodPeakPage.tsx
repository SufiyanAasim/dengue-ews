import { useState } from "react";
import { api, type PeakBisectionResponse } from "../../api/client";
import { OriginSelect, useHindcastOrigin } from "../../components/OriginSelect";
import { KatexBlock } from "../../components/KatexBlock";
import { PlotlyChart } from "../../components/PlotlyChart";
import { StatCard, fmtInt } from "../../components/StatCard";
import { EmptyState, ErrorState, LoadingState } from "../../components/StateViews";
import { useApiQuery } from "../../hooks/useApi";
import { MethodIntro } from "../../components/MethodIntro";

export function MethodPeakPage({ dark }: { dark: boolean }) {
  const { weeks, origin, setOrigin } = useHindcastOrigin(20);
  const [tol, setTol] = useState(1e-5);
  const res = useApiQuery(
    () => (origin ? api.postMethodPeakBisection({ origin, horizon_weeks: 20, tol }) : Promise.resolve(null)),
    [origin, tol],
  );

  return (
    <div className="space-y-5">
      <header className="pb-1">
        <h1 className="page-title">Method 5: Bisection for Outbreak Peak</h1>
        <p className="page-sub mt-1">
          Locating the fractional peak week as the root of d(incidence)/dt = 0 by Bisection.
        </p>
      </header>

      <MethodIntro method="bisection" />

      <KatexBlock
        tex={String.raw`m_k = \frac{a_k + b_k}{2}, \quad \left|m_k - t^*\right| \le \frac{b_0 - a_0}{2^{k+1}}`}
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
          <span className="font-medium">Tolerance (weeks)</span>
          <select
            aria-label="Peak bisection tolerance"
            value={tol}
            onChange={(e) => setTol(Number(e.target.value))}
            className="field font-mono"
          >
            <option value={1e-3}>1e-3</option>
            <option value={1e-5}>1e-5</option>
            <option value={1e-7}>1e-7</option>
          </select>
        </label>
      </div>

      {res.loading && <LoadingState label="Running Bisection peak detector..." />}
      {res.error && <ErrorState error={res.error} onRetry={res.reload} />}
      {!res.loading && !res.error && !res.data && <EmptyState message="No peak bisection result." />}

      {res.data && <PeakResult data={res.data} dark={dark} />}
    </div>
  );
}

function PeakResult({ data, dark }: { data: PeakBisectionResponse; dark: boolean }) {
  // The weekly weather is piecewise constant, so d(incidence)/dt can jump at a week boundary.
  // When the incidence peak sits exactly on such a boundary there is no smooth sign change
  // for Bisection; the infectious-prevalence peak (dI/dt = 0, continuous) is bisected instead.
  const usePrev = data.trace.length === 0 && (data.prevalence?.trace.length ?? 0) > 0;
  const trace = usePrev ? data.prevalence.trace : data.trace;
  const bisected = usePrev ? data.prevalence.peak_week : data.peak_week;
  const scipy = usePrev ? data.prevalence.scipy_brentq_peak_week : data.scipy_brentq_peak_week;
  const diff = usePrev ? data.prevalence.abs_diff_vs_scipy : data.abs_diff_vs_scipy;
  const accent = dark ? "#2dd4bf" : "#0d9488";
  const [hoverIt, setHoverIt] = useState<number | null>(null);
  const hoverRow = hoverIt === null ? undefined : trace[hoverIt];

  return (
    <>
      <section className="grid grid-cols-2 lg:grid-cols-4 gap-3" aria-label="Peak results">
        <StatCard
          label="Incidence peak"
          value={`week ${data.peak_week.toFixed(2)}`}
          hint={`${fmtInt(data.peak_cases)} reported cases per week${data.peak_at_knot ? " · on a week boundary" : ""}`}
        />
        <StatCard
          label={usePrev ? "Bisection root (dI/dt = 0)" : "Bisection root"}
          value={`${bisected.toFixed(6)} w`}
          hint={`${trace.length} iterations`}
        />
        <StatCard label="SciPy brentq root" value={`${scipy.toFixed(6)} w`} hint="Reference solver" />
        <StatCard
          label="|Bisection − SciPy|"
          value={<span data-testid="scipy-diff">{diff.toExponential(3)}</span>}
          hint="Agreement of the two root finders"
        />
      </section>

      {usePrev && (
        <aside className="callout callout-warning text-xs text-ink-soft">
          <strong>Why the prevalence peak:</strong> weekly weather is held constant within each week, so the
          slope of incidence jumps at week boundaries. Here the incidence peak falls exactly on a boundary
          (week {data.peak_week.toFixed(0)}), where the slope changes sign by a jump instead of crossing zero,
          so it is reported directly. The number of people currently infectious changes smoothly, and its peak
          (dI/dt = 0) is found by Bisection below.
        </aside>
      )}

      <PlotlyChart
        dark={dark}
        data={[
          {
            x: data.t_grid,
            y: data.incidence,
            type: "scatter",
            mode: "lines",
            name: "Incidence (cases/week)",
            line: { color: accent, width: 2.2 },
          },
          {
            x: data.t_grid,
            y: data.slope,
            type: "scatter",
            mode: "lines",
            name: "Slope d(incidence)/dt",
            yaxis: "y2",
            line: { color: "#d97706", dash: "dot" },
          },
        ]}
        layout={{
          title: {
            text: "Incidence and its slope; the peak is where the slope reaches 0",
          },
          xaxis: { title: { text: "Weeks after the start week" } },
          yaxis: { title: { text: "Cases per week" } },
          yaxis2: {
            title: { text: "Slope" },
            overlaying: "y",
            showgrid: false,
            side: "right",
            zeroline: true,
          },
          shapes: [
            ...(hoverRow
              ? [
                  {
                    type: "rect" as const,
                    x0: hoverRow.week_low,
                    x1: hoverRow.week_high,
                    yref: "paper" as const,
                    y0: 0,
                    y1: 1,
                    fillcolor: dark ? "rgba(56,189,248,0.16)" : "rgba(2,132,199,0.12)",
                    line: { color: dark ? "#38bdf8" : "#0284c7", width: 1 },
                  },
                ]
              : []),
            {
              type: "line",
              x0: data.peak_week,
              x1: data.peak_week,
              yref: "paper",
              y0: 0,
              y1: 1,
              line: { color: dark ? "#f43f5e" : "#e11d48", width: 1.2, dash: "dash" },
            },
          ],
        }}
      />

      <section className="space-y-2">
        <h2 className="text-sm font-semibold">
          Bisection steps {usePrev ? "on dI/dt" : "on d(incidence)/dt"}
          <span className="ml-2 text-xs font-normal text-ink-muted">
            hover a row to shade its bracket on the chart
          </span>
        </h2>
        <div className="glass overflow-x-auto">
          <table className="data-table tabular-nums">
            <thead>
              <tr>
                <th className="p-2">Iteration</th>
                <th className="p-2">Week low</th>
                <th className="p-2">Week high</th>
                <th className="p-2">Midpoint</th>
                <th className="p-2">Slope at midpoint</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-hair">
              {trace.map((r, idx) => (
                <tr
                  key={r.iteration}
                  data-testid="trace-row"
                  data-active={hoverIt === idx}
                  onMouseEnter={() => setHoverIt(idx)}
                  onMouseLeave={() => setHoverIt(null)}
                >
                  <td className="p-2 font-mono">{r.iteration}</td>
                  <td className="p-2 font-mono">{r.week_low.toFixed(5)}</td>
                  <td className="p-2 font-mono">{r.week_high.toFixed(5)}</td>
                  <td className="p-2 font-mono">{r.mid.toFixed(5)}</td>
                  <td className="p-2 font-mono">{r.slope.toExponential(3)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </section>
    </>
  );
}
