import { useState } from "react";
import { api } from "../api/client";
import { OriginSelect, useHindcastOrigin } from "../components/OriginSelect";
import { PlotlyChart } from "../components/PlotlyChart";
import { EmptyState, ErrorState, LoadingState } from "../components/StateViews";
import { useApiQuery, useDebouncedValue } from "../hooks/useApi";

export function ScenarioPage({ dark }: { dark: boolean }) {
  const { weeks, origin, setOrigin } = useHindcastOrigin(12);
  const [tempDelta, setTempDelta] = useState<number>(1.5);
  const [rainScale, setRainScale] = useState<number>(1.5);
  const debouncedTemp = useDebouncedValue(tempDelta, 250);
  const debouncedRain = useDebouncedValue(rainScale, 250);

  const scen = useApiQuery(
    () =>
      !origin
        ? Promise.resolve(null)
        : api.postScenario({
            origin,
            horizon_weeks: 12,
            temp_delta_c: debouncedTemp,
            rain_scale: debouncedRain,
            capacity_per_week: 500,
          }),
    [origin, debouncedTemp, debouncedRain],
  );

  return (
    <div className="space-y-5">
      <header className="pb-1">
        <h1 className="page-title">Meteorological Sensitivity Scenario</h1>
        <p className="page-sub mt-1">
          Compare baseline simulation against perturbed temperature and rainfall forcing (debounced live ODE
          solve).
        </p>
      </header>

      <section className="grid grid-cols-1 md:grid-cols-3 gap-4 glass p-4 text-xs">
        <OriginSelect
          weeks={weeks}
          value={origin}
          onChange={setOrigin}
          label="Start week (model fitted up to here)"
          ariaLabel="Start week"
        />
        <label className="space-y-1 block">
          <span className="font-medium">
            Temperature Delta:{" "}
            <span className="font-mono">
              {tempDelta >= 0 ? `+${tempDelta.toFixed(1)}` : tempDelta.toFixed(1)} C
            </span>
          </span>
          <input
            aria-label="Temperature delta Celsius"
            type="range"
            min={-5}
            max={5}
            step={0.5}
            value={tempDelta}
            onChange={(e) => setTempDelta(Number(e.target.value))}
            className="range"
          />
        </label>

        <label className="space-y-1 block">
          <span className="font-medium">
            Rainfall Multiplier: <span className="font-mono">{rainScale.toFixed(2)}x</span>
          </span>
          <input
            aria-label="Rainfall multiplier"
            type="range"
            min={0}
            max={3}
            step={0.25}
            value={rainScale}
            onChange={(e) => setRainScale(Number(e.target.value))}
            className="range"
          />
        </label>
      </section>

      {scen.loading && <LoadingState label="Running scenario ODE simulation..." />}
      {scen.error && <ErrorState error={scen.error} onRetry={scen.reload} />}
      {!scen.loading && !scen.error && !scen.data && <EmptyState message="No scenario output." />}

      {scen.data && (
        <>
          <PlotlyChart
            dark={dark}
            data={[
              {
                x: scen.data.target_weeks,
                y: scen.data.baseline_cases,
                type: "scatter",
                mode: "lines+markers",
                name: "Baseline",
                line: { color: "#475569", width: 2 },
              },
              {
                x: scen.data.target_weeks,
                y: scen.data.scenario_cases,
                type: "scatter",
                mode: "lines+markers",
                name: "Scenario",
                line: { color: dark ? "#2dd4bf" : "#0d9488", width: 2.5 },
              },
            ]}
            layout={{
              title: { text: `Scenario Comparison from ${scen.data.origin}` },
              xaxis: { title: { text: "Week Start" } },
              yaxis: { title: { text: "Simulated Cases / Week" } },
            }}
          />

          <div className="grid grid-cols-1 md:grid-cols-3 gap-4 glass glass-interactive p-4 text-xs tabular-nums">
            <div>
              <div className="eyebrow">Peak Week Change</div>
              <div data-testid="scenario-peak-diff" className="font-mono text-base font-semibold">
                {scen.data.peak_week_diff >= 0 ? "+" : ""}
                {scen.data.peak_week_diff.toFixed(2)} w
              </div>
            </div>
            <div>
              <div className="eyebrow">Peak Cases Change</div>
              <div className="font-mono text-base font-semibold">
                {scen.data.peak_cases_diff >= 0 ? "+" : ""}
                {scen.data.peak_cases_diff.toFixed(1)}
              </div>
            </div>
            <div>
              <div className="eyebrow">Simpson Burden Change</div>
              <div data-testid="scenario-burden-diff" className="font-mono text-base font-semibold">
                {scen.data.burden_simpson_diff >= 0 ? "+" : ""}
                {scen.data.burden_simpson_diff.toFixed(1)} cases
              </div>
            </div>
          </div>
        </>
      )}
    </div>
  );
}
