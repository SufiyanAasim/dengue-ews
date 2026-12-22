import { useSearchParams } from "react-router-dom";
import { api, type ScoreTable } from "../../api/client";
import { Section } from "../../components/Provenance";
import { FORECAST_REGIONS, LevelTag, RegionTabs, WarningTag, regionFrom } from "../../components/Regional";
import { ErrorState, LoadingState } from "../../components/StateViews";
import { useApiQuery } from "../../hooks/useApi";
import { formatCases, formatWeek } from "../../lib/situation";

const GROUPS = ["1-4", "5-8", "9-12"] as const;
const signed = (v: number) => `${v >= 0 ? "+" : "−"}${Math.abs(Math.round(v * 100))}%`;

function Scores({ table, models, testId }: { table: ScoreTable; models: Record<string, string>; testId?: string }) {
  return (
    <div className="overflow-x-auto rounded-lg border border-hair">
      <table className="data-table tabular-nums" data-testid={testId}>
        <thead>
          <tr>
            <th>Weeks ahead</th>
            <th>Model</th>
            <th className="text-right">Weeks</th>
            <th className="text-right">MAE</th>
            <th className="text-right">RMSE</th>
            <th className="text-right">sMAPE</th>
            <th className="text-right">Bias</th>
            <th className="text-right">Skill (MAE)</th>
            <th className="text-right">Skill (log)</th>
          </tr>
        </thead>
        <tbody>
          {GROUPS.flatMap((g) =>
            Object.entries(models)
              .filter(([m]) => m in table[g])
              .map(([m, label]) => {
                const s = table[g][m];
                return (
                  <tr key={`${g}-${m}`} className={m === "seasonal_growth" ? "font-medium" : ""}>
                    <td>{g.replace("-", "–")}</td>
                    <td className="text-ink">{label}</td>
                    <td className="text-right">{s.n}</td>
                    <td className="text-right">{s.mae.toFixed(1)}</td>
                    <td className="text-right">{s.rmse.toFixed(1)}</td>
                    <td className="text-right">{s.smape.toFixed(0)}%</td>
                    <td className="text-right">{s.bias.toFixed(1)}</td>
                    <td className="text-right">{signed(s.mae_skill)}</td>
                    <td className="text-right">{signed(s.log_skill)}</td>
                  </tr>
                );
              }),
          )}
        </tbody>
      </table>
    </div>
  );
}

export function ValidationPage() {
  const [params, setParams] = useSearchParams();
  const region = regionFrom(params.get("region"), FORECAST_REGIONS);
  const query = useApiQuery(() => api.getEvaluation(region), [region]);

  const header = (
    <>
      <header>
        <h1 className="text-[1.5rem] font-semibold tracking-tight text-ink">Forecast Validation</h1>
        <p className="mt-1 max-w-3xl text-[13px] leading-relaxed text-ink-soft">
          The provincial forecast replayed week by week. Each past forecast was fitted only on weeks that had been
          reported by then, and compared with what came afterwards.
        </p>
      </header>
      <RegionTabs value={region} onChange={(r) => setParams({ region: r }, { replace: true })} />
    </>
  );
  if (query.error) return <div className="space-y-8">{header}<ErrorState error={query.error} onRetry={query.reload} /></div>;
  if (query.loading || !query.data) return <div className="space-y-8">{header}<LoadingState label="Loading validation…" /></div>;
  const e = query.data;

  return (
    <div className="space-y-8">
      {header}

      <Section id="model" title="The model">
        <div className="max-w-3xl space-y-2 text-[13.5px] leading-relaxed text-ink">
          <p>
            For each number of weeks ahead, a ridge regression predicts the growth of log(1 + cases) from the current
            level, growth over the last 1, 2 and 4 weeks, the distance from the nine-week average, and the change in
            the time of year. The normal equations are solved with the project's own Gaussian elimination.
          </p>
          <p>
            The range is the 10th to 90th percentile of the errors of earlier forecasts at the same distance, so it is
            measured, not assumed.
          </p>
        </div>
      </Section>

      <Section
        id="choice"
        title="Choosing the model"
        description={`Average improvement over “no change” in log error, Sindh, Khyber Pakhtunkhwa and Balochistan together, forecasts made and checked before ${formatWeek(e.test_start)}.`}
      >
        <div className="w-fit max-w-full overflow-x-auto rounded-lg border border-hair">
          <table className="data-table tabular-nums" data-testid="model-choice">
            <tbody>
              {Object.entries(e.models).map(([m, label]) => (
                <tr key={m}>
                  <td className="text-ink">
                    {label}
                    {m === e.selected && <span className="ml-2 text-[11px] font-semibold text-positive">used</span>}
                  </td>
                  <td className="text-right">{(e.validation_mean_log_skill[m] * 100).toFixed(1)}%</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
        <p className="max-w-3xl text-[13px] text-ink-soft">
          Past weather gives practically the same result, so the simpler model is used.
        </p>
      </Section>

      <Section
        id="changes"
        title="Changes that were tried"
        description="Forecasts have been too low in outbreaks, so seven versions were compared. A change had to gain at least one point in log error on the earlier weeks, in two of three provinces, without a larger error in cases."
      >
        <div className="w-fit max-w-full overflow-x-auto rounded-lg border border-hair">
          <table className="data-table tabular-nums" data-testid="candidate-table">
            <thead>
              <tr>
                <th>Version</th>
                <th className="text-right">Log skill, earlier weeks</th>
                <th className="text-right">MAE skill, earlier weeks</th>
                <th className="text-right">Log skill, test season</th>
              </tr>
            </thead>
            <tbody>
              {Object.entries(e.candidates.labels).map(([m, label]) => {
                const s = e.candidates.scores[m];
                return (
                  <tr key={m}>
                    <td className="text-ink">
                      {label}
                      {m === e.candidates.chosen_model && (
                        <span className="ml-2 text-[11px] font-semibold text-positive">used</span>
                      )}
                    </td>
                    <td className="text-right">{(s.validation.log_skill * 100).toFixed(1)}%</td>
                    <td className="text-right">{(s.validation.mae_skill * 100).toFixed(1)}%</td>
                    <td className="text-right">{(s.test.log_skill * 100).toFixed(1)}%</td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        </div>
        <p className="max-w-3xl text-[13px] text-ink-soft">
          No change passed, so the model stayed as it was. The test-season column played no part in the choice. The
          “alert” signal was chosen the same way.
        </p>
      </Section>

      <Section
        id="test"
        title={`Test season, from ${formatWeek(e.test_start)}`}
        description="These weeks were not used to choose the model, but they were looked at while it was being developed, so this is not a fully blind test. Positive skill means smaller errors than “no change”."
      >
        <Scores table={e.test} models={e.models} testId="test-scores" />
      </Section>

      <Section id="validation" title="Earlier weeks (used to choose the model)">
        <Scores table={e.validation} models={e.models} />
      </Section>

      {e.host_vector && (
        <Section
          id="hv"
          title="Against the host–vector model"
          description="The project's mechanistic model on the same province and weeks."
        >
          <Scores
            table={e.host_vector.all}
            models={{ seasonal_growth: "Seasonal growth regression", host_vector: "Host–vector model", persistence: "No change (last value)" }}
          />
        </Section>
      )}

      <Section id="weak" title="Where it is weak">
        <ul className="max-w-3xl list-disc space-y-1.5 pl-5 text-[13.5px] leading-relaxed text-ink">
          <li>
            In weeks at the High level the forecast was off by {formatCases(e.outbreak_weeks.seasonal_growth.mae)} cases
            a week, with an average bias of {e.outbreak_weeks.seasonal_growth.bias.toFixed(0)}.
          </li>
          <li>
            The {Math.round(e.interval * 100)}% range held{" "}
            {GROUPS.map((g) => `${e.coverage[g].coverage === null ? "—" : Math.round(e.coverage[g].coverage! * 100)}%`).join(", ")}{" "}
            of reported weeks at 1–4, 5–8 and 9–12 weeks ahead.
          </li>
          <li>The series covers four seasons, and only {e.warnings.outbreak_starts.length} outbreak {e.warnings.outbreak_starts.length === 1 ? "start falls" : "starts fall"} in the period where warnings could be checked.</li>
        </ul>
      </Section>

      <Section id="history" title="Every past warning" description="Newest first. “Highest week after” is the largest count in the four weeks that followed.">
        <div className="max-h-[480px] overflow-auto rounded-lg border border-hair">
          <table className="data-table tabular-nums" data-testid="warning-history">
            <thead>
              <tr>
                <th>Week of</th>
                <th>Level then</th>
                <th>Signal</th>
                <th className="text-right">High limit</th>
                <th className="text-right">Highest week after</th>
                <th>High reached</th>
              </tr>
            </thead>
            <tbody>
              {[...e.warning_history].reverse().map((w) => (
                <tr key={w.week_start}>
                  <td>{formatWeek(w.week_start)}</td>
                  <td>
                    <LevelTag level={w.current_level} />
                  </td>
                  <td>
                    <WarningTag state={w.warning} />
                  </td>
                  <td className="text-right">{formatCases(w.high_limit)}</td>
                  <td className="text-right">{w.peak_next_4 === null ? "—" : formatCases(w.peak_next_4)}</td>
                  <td>{w.high_reached === null ? "not known yet" : w.high_reached ? "yes" : "no"}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </Section>
    </div>
  );
}
