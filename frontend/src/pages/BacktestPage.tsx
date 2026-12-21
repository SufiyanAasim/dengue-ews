import { api } from "../api/client";
import { PlotlyChart } from "../components/PlotlyChart";
import { PageHeader, StatCard, fmtPct, fmtSigned } from "../components/StatCard";
import { EmptyState, ErrorState, LoadingState } from "../components/StateViews";
import { useApiQuery } from "../hooks/useApi";

export function BacktestPage({ dark }: { dark: boolean }) {
  const summary = useApiQuery(() => api.getBacktestSummary(), []);

  if (summary.loading) return <LoadingState label="Loading chronological back-test results..." />;
  if (summary.error) return <ErrorState error={summary.error} onRetry={summary.reload} />;

  const bt = summary.data;
  if (!bt) return <EmptyState message="No back-test summary available." />;

  const verdict = bt.params.verdict;
  const timeline = bt.params.risk_timeline ?? {};
  const climRows = bt.per_season_horizon.filter((r) => r.mode === "climatology");
  const ph = verdict?.per_horizon ?? [];
  const avg = (k: "mean_skill_vs_persistence" | "mean_skill_vs_seasonal_naive") =>
    ph.length ? ph.reduce((s, r) => s + r[k], 0) / ph.length : null;
  const ws = bt.warning_skill ?? {};
  const holdout = bt.season_holdout;

  return (
    <div className="space-y-5">
      <PageHeader
        title="Chronological Back-Test & Skill Evaluation"
        subtitle={
          <>
            Every past week from 2013 to 2017 is treated as "today": the model is fitted only on data up to
            that week and its forecast is compared with what happened and with two simple baselines. Skill
            above 0 means fewer errors than the baseline. Run <span className="font-mono">{bt.run_id}</span>.
          </>
        }
      />

      <section className="grid grid-cols-1 sm:grid-cols-2 xl:grid-cols-4 gap-3" aria-label="Headline skill">
        <StatCard
          label="Skill vs persistence"
          tone={(avg("mean_skill_vs_persistence") ?? 0) > 0 ? "good" : "warn"}
          value={fmtSigned(avg("mean_skill_vs_persistence"))}
          hint="Baseline: next weeks equal this week"
        />
        <StatCard
          label="Skill vs seasonal naive"
          tone={(avg("mean_skill_vs_seasonal_naive") ?? 0) > 0 ? "good" : "warn"}
          value={fmtSigned(avg("mean_skill_vs_seasonal_naive"))}
          hint="Baseline: same week last year"
        />
        <StatCard
          label="Warnings that came true (4 weeks)"
          value={fmtPct(ws["4"]?.precision)}
          hint={
            ws["4"] ? `${ws["4"].hits} of ${ws["4"].hits + ws["4"].false_alarms} High/Critical warnings` : "—"
          }
        />
        <StatCard
          label="Capacity weeks warned of"
          value={fmtPct(ws["4"]?.recall)}
          hint={
            ws["4"]
              ? `${ws["4"].hits} of ${ws["4"].hits + ws["4"].misses} times capacity was reached within 4 weeks`
              : "—"
          }
        />
      </section>

      {verdict && (
        <section className="callout callout-telemetry !p-4 space-y-1">
          <div className="text-xs font-semibold uppercase tracking-wide text-ink-muted">
            Backend-Generated Verdict: <span className="font-mono text-ink">{verdict.verdict_label}</span>
          </div>
          <p data-testid="verdict-text" className="text-sm">
            {verdict.summary_text}
          </p>
        </section>
      )}

      {verdict && verdict.per_horizon.length > 0 && (
        <PlotlyChart
          dark={dark}
          data={[
            {
              x: verdict.per_horizon.map((h) => h.horizon),
              y: verdict.per_horizon.map((h) => h.mean_skill_vs_persistence),
              type: "bar",
              name: "Mean Skill vs Persistence",
              marker: { color: dark ? "#2dd4bf" : "#0d9488" },
            },
            {
              x: verdict.per_horizon.map((h) => h.horizon),
              y: verdict.per_horizon.map((h) => h.mean_skill_vs_seasonal_naive),
              type: "bar",
              name: "Mean Skill vs Seasonal Naive",
              marker: { color: "#d97706" },
            },
          ]}
          layout={{
            title: {
              text: "Mean skill by forecast horizon (10-year average weather; above 0 beats the baseline)",
            },
            barmode: "group",
            xaxis: { title: { text: "Horizon (weeks)" } },
            yaxis: { title: { text: "Skill = 1 − MAE model / MAE baseline" }, zeroline: true },
          }}
        />
      )}

      {holdout && (
        <section className="callout callout-warning !p-4 text-sm space-y-2">
          <div className="font-semibold">Out-of-sample check (leave one season out)</div>
          <p className="text-xs text-ink-soft">
            The calibration settings above were chosen on these same seasons. Choosing them again with each
            season held out gives a mean skill of{" "}
            <span className="font-mono">{fmtSigned(holdout.mean_skill_vs_persistence)}</span> vs persistence
            and <span className="font-mono">{fmtSigned(holdout.mean_skill_vs_seasonal_naive)}</span> vs
            seasonal naive: the model clearly beats last year's pattern but only matches persistence on unseen
            seasons.
          </p>
          <div className="flex flex-wrap gap-2 text-xs">
            {holdout.per_season.map((r) => (
              <span key={r.season} className="pill pill-warning font-mono">
                {r.season}: {fmtSigned(r.skill_vs_persistence)} / {fmtSigned(r.skill_vs_seasonal_naive)}
              </span>
            ))}
          </div>
        </section>
      )}

      {Object.keys(ws).length > 0 && (
        <section className="space-y-2">
          <h2 className="text-sm font-semibold">
            Early-warning skill (High or Critical warning vs a week above capacity)
          </h2>
          <div className="glass overflow-x-auto">
            <table className="data-table tabular-nums" data-testid="warning-skill">
              <thead>
                <tr>
                  <th className="p-2.5">Look-ahead</th>
                  <th className="p-2.5">Hits</th>
                  <th className="p-2.5">False alarms</th>
                  <th className="p-2.5">Misses</th>
                  <th className="p-2.5">Correct quiet</th>
                  <th className="p-2.5">Precision</th>
                  <th className="p-2.5">Recall</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-hair">
                {Object.values(ws).map((w) => (
                  <tr key={w.window_weeks}>
                    <td className="p-2.5 font-mono">{w.window_weeks} weeks</td>
                    <td className="p-2.5">{w.hits}</td>
                    <td className="p-2.5">{w.false_alarms}</td>
                    <td className="p-2.5">{w.misses}</td>
                    <td className="p-2.5">{w.correct_negatives}</td>
                    <td className="p-2.5">{fmtPct(w.precision)}</td>
                    <td className="p-2.5">{fmtPct(w.recall)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </section>
      )}

      <section className="space-y-2">
        <h2 className="text-sm font-semibold">Early-Warning Risk Timeline (Heuristic, D12)</h2>
        <div className="glass overflow-x-auto">
          <table className="data-table tabular-nums">
            <thead>
              <tr>
                <th className="p-2.5">Season</th>
                <th className="p-2.5">Actual Peak</th>
                <th className="p-2.5">First Moderate</th>
                <th className="p-2.5">First High</th>
                <th className="p-2.5">First Critical</th>
                <th className="p-2.5">False Alarms</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-hair">
              {Object.entries(timeline).map(([yr, tl]) => (
                <tr key={yr}>
                  <td className="p-2.5 font-mono">{yr}</td>
                  <td className="p-2.5 font-mono">
                    {tl.actual_peak_week} ({tl.actual_peak_cases})
                  </td>
                  <td className="p-2.5 font-mono">{tl.first_fired.Moderate ?? "Never"}</td>
                  <td className="p-2.5 font-mono">{tl.first_fired.High ?? "Never"}</td>
                  <td className="p-2.5 font-mono">{tl.first_fired.Critical ?? "Never"}</td>
                  <td className="p-2.5">{tl.false_alarms_high_or_critical}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </section>

      <section className="space-y-2">
        <h2 className="text-sm font-semibold">Climatology Errors by Season &amp; Horizon (1, 4, 8, 12w)</h2>
        <div className="glass overflow-x-auto">
          <table className="data-table tabular-nums">
            <thead>
              <tr>
                <th className="p-2.5">Season</th>
                <th className="p-2.5">Horizon</th>
                <th className="p-2.5">MAE</th>
                <th className="p-2.5">RMSE</th>
                <th className="p-2.5">Skill vs Persist</th>
                <th className="p-2.5">Skill vs SeasNaive</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-hair">
              {climRows
                .filter((r) => [1, 4, 8, 12].includes(r.horizon))
                .map((r) => (
                  <tr key={`${r.season}-${r.horizon}`}>
                    <td className="p-2.5 font-mono">{r.season}</td>
                    <td className="p-2.5 font-mono">{r.horizon}w</td>
                    <td className="p-2.5">{r.mae.toFixed(1)}</td>
                    <td className="p-2.5">{r.rmse.toFixed(1)}</td>
                    <td className="p-2.5">{r.skill_vs_persistence.toFixed(3)}</td>
                    <td className="p-2.5">{r.skill_vs_seasonal_naive.toFixed(3)}</td>
                  </tr>
                ))}
            </tbody>
          </table>
        </div>
      </section>
    </div>
  );
}
