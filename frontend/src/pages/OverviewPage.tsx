import { useState } from "react";
import { Link } from "react-router-dom";
import { ArrowRight } from "lucide-react";
import { api, type RegionCode } from "../api/client";
import { ForecastChart } from "../components/ForecastChart";
import { Section } from "../components/Provenance";
import {
  BulletinNotice,
  Figures,
  LevelTag,
  ALL_REGIONS,
  ReferenceDetail,
  RegionTabs,
  TrialNote,
  WarningTag,
  toCaseRows,
  toPredicted,
} from "../components/Regional";
import { EmptyState, ErrorState, LoadingState } from "../components/StateViews";
import { useApiQuery } from "../hooks/useApi";
import {
  byUrgency,
  forecastSentence,
  headline,
  nowSentence,
  preparedness,
  seasonSentence,
  timingSentence,
} from "../lib/regional";
import { formatCases, formatWeek } from "../lib/situation";

export function OverviewPage({ dark }: { dark: boolean }) {
  const outlook = useApiQuery(() => api.getOutlook(), []);
  const [chosen, setChosen] = useState<RegionCode | null>(null);
  const first = outlook.data ? byUrgency(outlook.data)[0] : null;
  const code = chosen ?? first?.region ?? null;
  const series = useApiQuery(() => (code ? api.getSeries(code) : Promise.resolve(null)), [code]);

  if (outlook.loading) return <LoadingState label="Loading the dengue situation…" />;
  if (outlook.error) return <ErrorState error={outlook.error} onRetry={outlook.reload} />;
  const data = outlook.data;
  const r = data?.regions.find((x) => x.region === code);
  const ref = data?.reference.find((x) => x.region === code);
  if (!data || (!r && !ref)) return <EmptyState message="No regional data loaded yet." />;

  const next4 = r?.forecast.slice(0, 4) ?? [];

  return (
    <div className="space-y-8">
      <header className="flex flex-wrap items-end justify-between gap-3">
        <div>
          <h1 className="text-[1.5rem] font-semibold tracking-tight text-ink">Dengue situation in Pakistan</h1>
          <p className="mt-1 text-[13px] text-ink-soft">
            Weekly suspected cases by province, with forecasts for the next 12 weeks
          </p>
        </div>
        <Link to={`/predictions?region=${code}`} className="btn">
          Explore predictions <ArrowRight aria-hidden="true" className="btn-trail h-3.5 w-3.5" />
        </Link>
      </header>

      <p className="text-[1.15rem] font-semibold leading-snug text-ink" data-testid="headline">
        {headline(data)}
      </p>

      <BulletinNotice outlook={data} />

      <Section id="provinces" title="Provinces at a glance" description="Select a province to see its details below.">
        <div className="overflow-x-auto rounded-lg border border-hair">
          <table className="data-table tabular-nums" data-testid="province-table">
            <thead>
              <tr>
                <th>Province</th>
                <th className="text-right">Latest week</th>
                <th className="text-right">Week before</th>
                <th className="text-right">Per 100,000</th>
                <th>Level now</th>
                <th className="text-right">Expected in 4 weeks</th>
                <th>Next 4 weeks</th>
              </tr>
            </thead>
            <tbody>
              {byUrgency(data).map((x) => (
                <tr key={x.region} aria-current={x.region === code ? "true" : undefined}>
                  <td>
                    <button
                      type="button"
                      onClick={() => setChosen(x.region)}
                      className={`text-left underline-offset-2 hover:underline ${x.region === code ? "font-semibold text-ink" : "text-telemetry"}`}
                    >
                      {x.name}
                    </button>
                    {x.basis === "trial" && <span className="ml-2 text-[11.5px] text-ink-muted">trial forecast</span>}
                  </td>
                  <td className="text-right font-medium text-ink">{formatCases(x.current_cases)}</td>
                  <td className="text-right">{x.previous_cases === null ? "—" : formatCases(x.previous_cases)}</td>
                  <td className="text-right">{x.cases_per_100k.toFixed(2)}</td>
                  <td>
                    <LevelTag level={x.current_level} />
                  </td>
                  <td className="text-right">{formatCases(x.forecast[3].cases)}</td>
                  <td>
                    <WarningTag state={x.warning} />
                  </td>
                </tr>
              ))}
              {data.reference.map((x) => (
                <tr key={x.region} aria-current={x.region === code ? "true" : undefined}>
                  <td>
                    <button
                      type="button"
                      onClick={() => setChosen(x.region)}
                      className={`text-left underline-offset-2 hover:underline ${x.region === code ? "font-semibold text-ink" : "text-telemetry"}`}
                    >
                      {x.name}
                    </button>
                  </td>
                  <td className="text-right text-ink-muted">not reported</td>
                  <td colSpan={5} className="text-ink-muted">
                    {x.last_reported_week && x.last_reported_cases !== null
                      ? `Last figure: ${formatCases(x.last_reported_cases)}, week of ${formatWeek(x.last_reported_week)}. No level or forecast.`
                      : "No level or forecast."}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </Section>

      <Section
        id="detail"
        title={(r ?? ref)!.name}
        actions={<RegionTabs value={(r ?? ref)!.region} onChange={setChosen} options={ALL_REGIONS} />}
      >
        {ref && <ReferenceDetail r={ref} />}
        {r && (
        <>
        {r.basis === "trial" && <TrialNote name={r.name} />}
        <div className="max-w-3xl space-y-2 text-[15px] leading-relaxed text-ink" data-testid="situation-summary">
          <p>
            {nowSentence(r)} {seasonSentence(r)}
          </p>
          <p>
            {forecastSentence(r)} {timingSentence(r)}
          </p>
        </div>
        </>
        )}
      </Section>

      {r && (
      <>
      <Figures
        items={[
          {
            label: "Latest reported cases",
            value: formatCases(r.current_cases),
            note: `week of ${formatWeek(r.origin)}`,
            testId: "stat-last-week",
          },
          {
            label: "Expected cases, next 4 weeks",
            value: formatCases(next4.reduce((s, p) => s + p.cases, 0)),
            note: `${formatWeek(next4[0].week_start)} – ${formatWeek(next4[next4.length - 1].week_start)}`,
            testId: "stat-next4",
          },
          {
            label: "Same time last year",
            value: r.same_season.last_year === null ? "—" : formatCases(r.same_season.last_year),
            note: "average of three weeks",
          },
          {
            label: "Highest week since 2023",
            value: formatCases(r.highest_on_record),
            note: `week of ${formatWeek(r.highest_week)}`,
          },
        ]}
      />

      <Section
        id="chart"
        title="Reported and expected weekly cases"
        description="Solid line: reported. Dashed line: forecast. Shaded: the range that held about 8 in 10 past forecasts. Red line: the High level for this province."
      >
        {series.loading || !series.data ? (
          <LoadingState label="Loading weekly cases…" />
        ) : (
          <ForecastChart
            cases={toCaseRows(series.data.weeks.map((w, i) => ({ week_start: w, cases: series.data!.cases[i] })))}
            predicted={toPredicted(r.forecast)}
            origin={r.origin}
            capacity={r.limits.High}
            capacityLabel="High level"
            defaultRange="52"
            dark={dark}
          />
        )}
      </Section>

      <Section
        id="prep"
        title="Preparedness considerations"
        description="Suggestions that follow from the warning state. They do not replace public-health or clinical judgement."
      >
        <ul className="list-disc space-y-1.5 pl-5 text-[13.5px] leading-relaxed text-ink" data-testid="preparedness">
          {preparedness(r).map((p) => (
            <li key={p}>{p}</li>
          ))}
        </ul>
        <p className="text-[13px]">
          <Link to="/warnings" className="text-telemetry underline-offset-2 hover:underline">
            How warnings are made and how often they were right
          </Link>
        </p>
      </Section>
      </>
      )}
    </div>
  );
}
