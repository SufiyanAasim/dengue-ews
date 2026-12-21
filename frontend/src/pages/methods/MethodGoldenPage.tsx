import { useEffect, useState } from "react";
import { api } from "../../api/client";
import { OriginSelect, useHindcastOrigin } from "../../components/OriginSelect";
import { KatexBlock } from "../../components/KatexBlock";
import { PlayControls } from "../../components/PlayControls";
import { PlotlyChart } from "../../components/PlotlyChart";
import { EmptyState, ErrorState, LoadingState } from "../../components/StateViews";
import { useApiQuery } from "../../hooks/useApi";
import { MethodIntro } from "../../components/MethodIntro";

export function MethodGoldenPage({ dark }: { dark: boolean }) {
  const { weeks, origin, setOrigin } = useHindcastOrigin(0);
  const [tol, setTol] = useState(1e-4);
  const [step, setStep] = useState(0);
  const [playing, setPlaying] = useState(false);

  const res = useApiQuery(
    () => (origin ? api.postMethodGoldenDengue({ train_end: origin, tol }) : Promise.resolve(null)),
    [origin, tol],
  );

  useEffect(() => {
    setStep(0);
    setPlaying(false);
  }, [res.data]);

  const trace = res.data?.trace ?? [];
  const activeRow = trace[Math.min(step, Math.max(0, trace.length - 1))];

  return (
    <div className="space-y-5">
      <header className="pb-1">
        <h1 className="page-title">Method 3: Golden Section Search Calibration</h1>
        <p className="page-sub mt-1">
          Coarse unimodality scan followed by Golden Section Search on log(beta0) minimizing SSE.
        </p>
      </header>

      <MethodIntro method="golden" />

      <KatexBlock
        tex={String.raw`\phi = \frac{\sqrt{5}-1}{2} \approx 0.618034, \quad c = b - \phi(b-a), \quad d = a + \phi(b-a)`}
      />

      <div className="flex flex-wrap items-end gap-4 glass p-4 text-xs">
        <div className="w-48">
          <OriginSelect
            weeks={weeks}
            value={origin}
            onChange={setOrigin}
            label="Fit the 8 weeks up to"
            ariaLabel="Start week"
          />
        </div>
        <label className="space-y-1">
          <span className="block font-medium">Tolerance</span>
          <select
            aria-label="Golden Section tolerance"
            value={tol}
            onChange={(e) => setTol(Number(e.target.value))}
            className="field font-mono"
          >
            <option value={1e-2}>1e-2</option>
            <option value={1e-3}>1e-3</option>
            <option value={1e-4}>1e-4</option>
          </select>
        </label>
        {trace.length > 0 && (
          <PlayControls
            step={step}
            maxStep={trace.length - 1}
            playing={playing}
            onStepChange={setStep}
            onTogglePlay={() => setPlaying((p) => !p)}
          />
        )}
      </div>

      {res.loading && <LoadingState label="Running Golden Section calibration..." />}
      {res.error && <ErrorState error={res.error} onRetry={res.reload} />}
      {!res.loading && !res.error && !res.data && <EmptyState message="No calibration trace." />}

      {res.data && (
        <>
          <div className="grid grid-cols-2 md:grid-cols-4 gap-4 glass glass-interactive p-4 text-xs tabular-nums">
            <div>
              <div className="eyebrow">Coarse Scan Unimodal?</div>
              <div className="font-mono font-semibold">
                {res.data.is_unimodal ? "Yes" : `No (${res.data.n_local_minima} minima)`}
              </div>
            </div>
            <div>
              <div className="eyebrow">Optimal beta0</div>
              <div className="font-mono font-semibold">{res.data.beta0_opt.toFixed(6)}</div>
            </div>
            <div>
              <div className="eyebrow">Total Evaluations</div>
              <div className="font-mono font-semibold">{res.data.n_evals}</div>
            </div>
            <div>
              <div className="eyebrow">|beta0 - Coarse Grid Min|</div>
              <div data-testid="scipy-diff" className="font-mono font-semibold">
                {res.data.abs_diff_vs_grid.toExponential(3)}
              </div>
            </div>
          </div>

          <PlotlyChart
            dark={dark}
            data={[
              {
                x: res.data.coarse_beta0,
                y: res.data.coarse_sse,
                type: "scatter",
                mode: "lines+markers",
                name: "E(beta0) Profile",
                line: { color: dark ? "#2dd4bf" : "#0d9488" },
              },
              ...(activeRow
                ? [
                    {
                      x: [activeRow.c, activeRow.d],
                      y: [activeRow.error_c, activeRow.error_d],
                      type: "scatter" as const,
                      mode: "markers" as const,
                      name: `Iter ${activeRow.iteration} (c, d)`,
                      marker: { size: 10, color: dark ? "#f43f5e" : "#e11d48" },
                    },
                  ]
                : []),
            ]}
            layout={{
              title: { text: "Objective E(beta0) & Active Bracket [a, b]" },
              xaxis: { title: { text: "beta0" }, type: "log" },
              yaxis: { title: { text: "SSE" } },
              shapes: activeRow
                ? [
                    {
                      type: "rect",
                      xref: "x",
                      yref: "paper",
                      x0: activeRow.a,
                      x1: activeRow.b,
                      y0: 0,
                      y1: 1,
                      fillcolor: "rgba(217, 119, 6, 0.14)",
                      line: { width: 1, color: "#d97706" },
                    },
                  ]
                : [],
            }}
          />

          <div className="glass overflow-x-auto">
            <table className="data-table tabular-nums">
              <thead>
                <tr>
                  <th className="p-2">Iter</th>
                  <th className="p-2">a</th>
                  <th className="p-2">b</th>
                  <th className="p-2">c</th>
                  <th className="p-2">d</th>
                  <th className="p-2">E(c)</th>
                  <th className="p-2">E(d)</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-hair">
                {trace.map((r, idx) => (
                  <tr
                    key={r.iteration}
                    data-testid="trace-row"
                    data-active={idx === step}
                    onMouseEnter={() => {
                      setPlaying(false);
                      setStep(idx);
                    }}
                    className={idx === step ? "font-semibold" : ""}
                  >
                    <td className="p-2 font-mono">{r.iteration}</td>
                    <td className="p-2 font-mono">{r.a.toFixed(4)}</td>
                    <td className="p-2 font-mono">{r.b.toFixed(4)}</td>
                    <td className="p-2 font-mono">{r.c.toFixed(4)}</td>
                    <td className="p-2 font-mono">{r.d.toFixed(4)}</td>
                    <td className="p-2 font-mono">{r.error_c.toFixed(1)}</td>
                    <td className="p-2 font-mono">{r.error_d.toFixed(1)}</td>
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
