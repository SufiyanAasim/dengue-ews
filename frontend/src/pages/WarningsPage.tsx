import { Link } from "react-router-dom";
import { api, type Confusion, type RegionOutlook } from "../api/client";
import { Section } from "../components/Provenance";
import { BulletinNotice, FORECAST_REGIONS, LevelTag, TrialNote, WarningTag } from "../components/Regional";
import { EmptyState, ErrorState, LoadingState } from "../components/StateViews";
import { useApiQuery } from "../hooks/useApi";
import {
  LEVELS,
  WARNING_COLOR,
  byUrgency,
  forecastSentence,
  headline,
  preparedness,
  referenceSentences,
  timingSentence,
  withChange,
} from "../lib/regional";
import { formatCases, formatWeek } from "../lib/situation";

const pct = (v: number | null) => (v === null ? "—" : `${Math.round(v * 100)}%`);

function reliabilityText(name: string, c: Confusion): string {
  const made = c.hits + c.false_alarms;
  return `In the back-test, ${c.hits} of ${made} weeks with an alert or warning for ${name} were followed by a High week within four weeks. ${
    c.misses === 0 ? "No High week came without one" : `${c.misses} weeks before a High week had at most a watch`
  }.`;
}

function WarningCard({ r, record }: { r: RegionOutlook; record: Confusion | undefined }) {
  const rows: Array<[string, string]> = [
    [
      "What changed",
      `${formatCases(r.current_cases)} suspected cases in the week of ${formatWeek(r.origin)}${withChange(r)}.`,
    ],
    ["What is expected", forecastSentence(r)],
    ["When", timingSentence(r)],
    [
      "Why",
      `Recent case growth and the usual course of the season. ${
        r.same_season.mean !== null
          ? `The average for this time of year is ${formatCases(r.same_season.mean)}.`
          : ""
      } Weather is not part of the rule, because it did not improve past forecasts.`,
    ],
  ];
  if (record) rows.push(["How reliable", reliabilityText(r.name, record)]);
  return (
    <article
      className="rounded-lg border border-hair border-l-4 p-5"
      style={{ borderLeftColor: WARNING_COLOR[r.warning] }}
      data-testid={`warning-${r.region}`}
    >
      <div className="flex flex-wrap items-center gap-x-5 gap-y-1">
        <h2 className="text-[16px] font-semibold text-ink">{r.name}</h2>
        <WarningTag state={r.warning} />
        <span className="text-[12.5px] text-ink-soft">
          Level now: <LevelTag level={r.current_level} />
        </span>
      </div>
      {r.basis === "trial" && (
        <div className="mt-3">
          <TrialNote name={r.name} />
        </div>
      )}
      <dl className="mt-3 max-w-4xl text-[13.5px] leading-relaxed">
        {rows.map(([k, v]) => (
          <div key={k} className="grid gap-x-3 border-t border-hair py-2 sm:grid-cols-[9.5rem_1fr]">
            <dt className="text-ink-muted">{k}</dt>
            <dd className="text-ink">{v}</dd>
          </div>
        ))}
        <div className="grid gap-x-3 border-t border-hair py-2 sm:grid-cols-[9.5rem_1fr]">
          <dt className="text-ink-muted">To consider</dt>
          <dd className="text-ink">
            <ul className="list-disc space-y-1 pl-4">
              {preparedness(r).map((p) => (
                <li key={p}>{p}</li>
              ))}
            </ul>
          </dd>
        </div>
      </dl>
    </article>
  );
}

export function WarningsPage() {
  const outlook = useApiQuery(() => api.getOutlook(), []);
  const evals = useApiQuery(() => Promise.all(FORECAST_REGIONS.map((r) => api.getEvaluation(r.code))), []);

  if (outlook.loading) return <LoadingState label="Loading warnings…" />;
  if (outlook.error) return <ErrorState error={outlook.error} onRetry={outlook.reload} />;
  if (!outlook.data) return <EmptyState message="No regional data loaded yet." />;
  const data = outlook.data;
  const evaluations = evals.data ?? [];
  const record = (code: string) => evaluations.find((e) => e.region === code)?.warnings;

  return (
    <div className="space-y-8">
      <header>
        <h1 className="text-[1.5rem] font-semibold tracking-tight text-ink">Early Warnings</h1>
        <p className="mt-1 max-w-3xl text-[13px] leading-relaxed text-ink-soft">
          Whether weekly cases are expected to reach an unusually high level in the next{" "}
          {data.warning_window_weeks} weeks, by province.
        </p>
      </header>

      <p className="text-[1.15rem] font-semibold leading-snug text-ink">{headline(data)}</p>
      <BulletinNotice outlook={data} />

      <div className="space-y-4">
        {byUrgency(data).map((r) => (
          <WarningCard key={r.region} r={r} record={record(r.region)?.alert_or_warning} />
        ))}
        {data.reference.map((r) => (
          <article key={r.region} className="rounded-lg border border-hair border-l-4 p-5" data-testid={`warning-${r.region}`}>
            <h2 className="text-[16px] font-semibold text-ink">{r.name}</h2>
            <div className="mt-2 max-w-4xl space-y-1.5 text-[13.5px] leading-relaxed text-ink">
              {referenceSentences(r).map((s) => (
                <p key={s}>{s}</p>
              ))}
            </div>
          </article>
        ))}
      </div>

      <Section
        id="rules"
        title="How the levels are set"
        description="Each province is compared with its own weekly counts since May 2023, up to the week the forecast starts from."
      >
        <div className="overflow-x-auto rounded-lg border border-hair">
          <table className="data-table tabular-nums" data-testid="level-table">
            <thead>
              <tr>
                <th>Level</th>
                <th>Meaning</th>
                {data.regions.map((r) => (
                  <th key={r.region} className="text-right">
                    {r.name}
                  </th>
                ))}
              </tr>
            </thead>
            <tbody>
              {LEVELS.map((l) => (
                <tr key={l}>
                  <td>
                    <LevelTag level={l} />
                  </td>
                  <td>
                    {l === "Normal"
                      ? "Below the Elevated limit"
                      : `Higher than ${data.level_percentiles[l]}% of all weeks so far, and at least ${data.level_minimum[l]} cases`}
                  </td>
                  {data.regions.map((r) => (
                    <td key={r.region} className="text-right">
                      {l === "Normal" ? "—" : `from ${formatCases(r.limits[l])}`}
                    </td>
                  ))}
                </tr>
              ))}
            </tbody>
          </table>
        </div>
        <ul className="list-disc space-y-1 pl-5 text-[13.5px] leading-relaxed text-ink">
          <li>
            <strong>Warning</strong>: the expected number of cases reaches the High limit within{" "}
            {data.warning_window_weeks} weeks.
          </li>
          <li>
            <strong>Alert</strong>: the expected number stays below it, but going by the errors of past forecasts the
            chance of reaching it is at least {Math.round(data.alert_chance * 100)}%.
          </li>
          <li>
            <strong>Watch</strong>: only the upper end of the forecast range reaches it.
          </li>
          <li>
            <strong>No warning</strong>: none of these.
          </li>
        </ul>
      </Section>

      <Section
        id="record"
        title="How often were past warnings right?"
        description="Each past week was replayed with only the data available at the time, then checked against the four weeks that followed."
      >
        {evals.loading ? (
          <LoadingState label="Loading the warning record…" />
        ) : evals.error ? (
          <ErrorState error={evals.error} onRetry={evals.reload} />
        ) : (
          <>
            <div className="overflow-x-auto rounded-lg border border-hair">
              <table className="data-table tabular-nums" data-testid="warning-track-record">
                <thead>
                  <tr>
                    <th>Province</th>
                    <th>Signal</th>
                    <th className="text-right">Weeks given</th>
                    <th className="text-right">Right</th>
                    <th className="text-right">High weeks caught</th>
                    <th className="text-right">False alarm rate</th>
                  </tr>
                </thead>
                <tbody>
                  {evaluations.flatMap((e) => {
                    const name = FORECAST_REGIONS.find((r) => r.code === e.region)?.name;
                    return (
                      [
                        ["Warning", e.warnings.warning],
                        ["Alert or warning", e.warnings.alert_or_warning],
                        ["Any signal", e.warnings.any_signal],
                      ] as Array<[string, Confusion]>
                    ).map(([label, c]) => (
                      <tr key={`${e.region}-${label}`}>
                        <td className="whitespace-nowrap">{name}</td>
                        <td className="whitespace-nowrap">{label}</td>
                        <td className="text-right">{c.hits + c.false_alarms}</td>
                        <td className="text-right">
                          {c.hits} ({pct(c.precision)})
                        </td>
                        <td className="text-right">
                          {c.hits} of {c.hits + c.misses} ({pct(c.sensitivity)})
                        </td>
                        <td className="text-right">{pct(c.false_alarm_rate)}</td>
                      </tr>
                    ));
                  })}
                </tbody>
              </table>
            </div>
            <p className="max-w-3xl text-[13px] leading-relaxed text-ink-soft">
              “Right” means that a High week followed within four weeks. The false alarm rate is the share of quiet
              weeks that had the signal. A warning is usually right but often comes only once cases are already high. An alert comes earlier and is
              wrong more often. A watch misses little but is often a false alarm. The record covers {evaluations[0]?.warnings.weeks_checked ?? "—"} weeks and only
              one or two outbreak starts per province, so these rates are rough.{" "}
              <Link to="/methodology/validation" className="text-telemetry underline-offset-2 hover:underline">
                Validation details
              </Link>
            </p>
          </>
        )}
      </Section>
    </div>
  );
}
