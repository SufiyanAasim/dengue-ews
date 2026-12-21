import { useState } from "react";
import { Check, Copy, Download } from "lucide-react";
import { api, type CaseRow, type WeatherRow } from "../api/client";
import { Section } from "../components/Provenance";
import { EmptyState, ErrorState, LoadingState } from "../components/StateViews";
import { useApiQuery } from "../hooks/useApi";
import { formatWeek } from "../lib/situation";

const CITATION =
  "National Institute of Health, Islamabad: IDSR Weekly Public Health Bulletin, 2021–2026; " +
  "Clarke J. et al. OpenDengue: data from the OpenDengue database, Version 1.4 (CC BY 4.0); " +
  "NASA Langley Research Center POWER Project, daily weather for 24.86 N, 67.01 E; " +
  "Mordecai E. A. et al. (2017), PLOS Neglected Tropical Diseases, doi:10.1371/journal.pntd.0005568.";

function toCsv(cases: CaseRow[], weather: WeatherRow[]): string {
  const w = new Map(weather.map((r) => [r.week_start, r]));
  const head = "week_start,reported_cases,cases_interpolated,avg_temp_c,rainfall_mm,humidity_pct,case_source_id";
  const lines = cases.map((c) => {
    const x = w.get(c.week_start);
    return [
      c.week_start,
      c.reported_cases ?? "",
      c.is_interpolated,
      x?.avg_temp ?? "",
      x?.rainfall ?? "",
      x?.humidity ?? "",
      c.source_id,
    ].join(",");
  });
  return [head, ...lines].join("\n");
}

export function DataPage() {
  const cases = useApiQuery(() => api.getCases(), []);
  const weather = useApiQuery(() => api.getWeather(), []);
  const regions = useApiQuery(() => api.getRegions(), []);
  const quality = useApiQuery(() => api.getRegionalQuality(), []);
  const [copied, setCopied] = useState(false);

  if (cases.loading || weather.loading) return <LoadingState label="Loading historical cases and weather…" />;
  if (cases.error) return <ErrorState error={cases.error} onRetry={cases.reload} />;
  if (weather.error) return <ErrorState error={weather.error} onRetry={weather.reload} />;

  const caseRows = cases.data ?? [];
  const weatherRows = weather.data ?? [];
  if (caseRows.length === 0 || weatherRows.length === 0) {
    return <EmptyState message="No historical case or weather records in database." />;
  }
  const reported = caseRows.filter((r) => r.reported_cases !== null && !r.is_interpolated).length;
  const filled = caseRows.filter((r) => r.is_interpolated).length;
  const w = new Map(weatherRows.map((r) => [r.week_start, r]));
  const region = regions.data?.[0];

  const download = () => {
    const blob = new Blob([toCsv(caseRows, weatherRows)], { type: "text/csv" });
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = "dengue_ews_weekly_data.csv";
    a.click();
    URL.revokeObjectURL(url);
  };
  const copy = async () => {
    try {
      await navigator.clipboard.writeText(CITATION);
      setCopied(true);
      window.setTimeout(() => setCopied(false), 1600);
    } catch {
      setCopied(false);
    }
  };

  return (
    <div className="space-y-8">
      <header>
        <h1 className="text-[1.5rem] font-semibold tracking-tight text-ink">Data Sources</h1>
        <p className="mt-1 max-w-3xl text-[13px] leading-relaxed text-ink-soft">
          Where every number in the application comes from. Case data is loaded from published bulletins; only the
          16-day weather forecast is fetched live.
        </p>
      </header>

      <Section id="sources" title="Sources">
        <div className="overflow-x-auto rounded-lg border border-hair">
          <table className="data-table">
            <thead>
              <tr>
                <th>Dataset</th>
                <th>What it provides</th>
                <th>Used for</th>
                <th>Kind</th>
              </tr>
            </thead>
            <tbody>
              <tr>
                <td className="font-medium text-ink">NIH Pakistan, IDSR weekly bulletins</td>
                <td>Weekly suspected dengue cases by province; by district in some weeks</td>
                <td>Overview, trends, predictions, map and warnings</td>
                <td>Reported surveillance</td>
              </tr>
              <tr>
                <td className="font-medium text-ink">NASA POWER, six cities</td>
                <td>Daily temperature, rainfall, humidity since 2010</td>
                <td>Weather page, normals, and the test of weather in the forecast</td>
                <td>Observed weather (satellite and model based)</td>
              </tr>
              <tr>
                <td className="font-medium text-ink">Open-Meteo forecast (CC BY 4.0)</td>
                <td>Daily weather for the next 16 days</td>
                <td>Weather page only; not an input of the case forecast</td>
                <td>Forecast, fetched live</td>
              </tr>
              <tr>
                <td className="font-medium text-ink">Census 2023, Pakistan Bureau of Statistics</td>
                <td>Population of each province</td>
                <td>Cases per 100,000 people</td>
                <td>Official count</td>
              </tr>
              <tr>
                <td className="font-medium text-ink">OCHA HDX boundaries (CC BY-IGO)</td>
                <td>Province and district outlines</td>
                <td>Risk map</td>
                <td>Reference data</td>
              </tr>
              <tr>
                <td className="font-medium text-ink">OpenDengue V1.4 (CC BY 4.0)</td>
                <td>Confirmed national cases by week, 2013–2017, and by month since 2023</td>
                <td>National study; cross-check of the bulletins</td>
                <td>Historical surveillance</td>
              </tr>
              <tr>
                <td className="font-medium text-ink">NASA POWER daily weather</td>
                <td>Temperature, rainfall, humidity at 24.86 N, 67.01 E (Karachi)</td>
                <td>National study: mosquito trait curves; future weeks use a 10-year average</td>
                <td>Historical observations</td>
              </tr>
              <tr>
                <td className="font-medium text-ink">NOAA GHCN-Daily, Karachi station</td>
                <td>Station temperature and rainfall</td>
                <td>Cross-check of the NASA POWER series</td>
                <td>Historical observations</td>
              </tr>
              <tr>
                <td className="font-medium text-ink">Mordecai et al. (2017)</td>
                <td>Temperature response of Aedes aegypti biting, survival and incubation</td>
                <td>Temperature-dependent transmission in the model</td>
                <td>Published parameters</td>
              </tr>
            </tbody>
          </table>
        </div>
        <div className="flex flex-wrap gap-2">
          <button type="button" className="btn" onClick={copy}>
            {copied ? <Check aria-hidden="true" className="h-3.5 w-3.5 text-positive" /> : <Copy aria-hidden="true" className="h-3.5 w-3.5" />}
            {copied ? "Copied" : "Copy citation"}
          </button>
          <button type="button" className="btn" onClick={download}>
            <Download aria-hidden="true" className="h-3.5 w-3.5" /> Download national data (CSV)
          </button>
        </div>
      </Section>

      <Section
        id="regional"
        title="Provincial data"
        description={
          quality.data
            ? `${quality.data.bulletins_read} bulletins read; an unbroken weekly run from ${formatWeek(quality.data.unbroken_run_start)} to the week of ${formatWeek(quality.data.last_week)}.`
            : undefined
        }
      >
        <ul className="max-w-4xl list-disc space-y-1.5 pl-5 text-[13.5px] leading-relaxed text-ink">
          <li>
            Counts are <strong>suspected</strong> cases sent in by health facilities. Many are never tested, and
            facilities that do not report are missing from the count.
          </li>
          <li>A province marked “not reported” stays empty. It is never counted as zero, and no gap is filled.</li>
          <li>
            Karachi has district figures in {quality.data?.karachi_weeks.length ?? "a few"} weeks only, so there is no
            Karachi forecast.
          </li>
          <li>Bulletins come out with a delay of some weeks and are loaded by running the project's refresh command.</li>
        </ul>
      </Section>

      {region && (
        <Section
          id="limits"
          title="National study data, 2013–2017"
          description={`${caseRows.length} calendar weeks from ${formatWeek(caseRows[0].week_start)} to ${formatWeek(caseRows[caseRows.length - 1].week_start)}, ${reported} with a reported count and ${filled} filled by interpolation.`}
        >
          <div className="space-y-2 text-[13px] leading-relaxed text-ink">
            <p className="callout callout-warning">{region.limitation_statement}</p>
            <p className="callout">{region.weather_proxy}</p>
            <p className="text-ink-soft">
              Case definition: {caseRows[0].case_definition}. Short gaps of up to two weeks are filled by
              interpolation and marked; longer gaps stay empty.
            </p>
          </div>
        </Section>
      )}

      <Section id="table" title="National weekly records" description="Every week of the national study, newest first.">
        <div className="max-h-[520px] overflow-auto rounded-lg border border-hair">
          <table className="data-table tabular-nums">
            <thead>
              <tr>
                <th>Week</th>
                <th className="text-right">Cases</th>
                <th>Status</th>
                <th className="text-right">Temp °C</th>
                <th className="text-right">Rain mm</th>
                <th className="text-right">Humidity %</th>
                <th>Source id</th>
              </tr>
            </thead>
            <tbody>
              {[...caseRows].reverse().map((c) => {
                const x = w.get(c.week_start);
                return (
                  <tr key={c.week_start}>
                    <td>{c.week_start}</td>
                    <td className="text-right">{c.reported_cases ?? "—"}</td>
                    <td className={c.is_interpolated ? "text-warning" : "text-ink-muted"}>
                      {c.reported_cases === null ? "missing" : c.is_interpolated ? "interpolated" : "reported"}
                    </td>
                    <td className="text-right">{x ? x.avg_temp.toFixed(1) : "—"}</td>
                    <td className="text-right">{x ? x.rainfall.toFixed(1) : "—"}</td>
                    <td className="text-right">{x ? x.humidity.toFixed(0) : "—"}</td>
                    <td className="font-mono text-[11px] text-ink-muted">{c.source_id}</td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        </div>
      </Section>
    </div>
  );
}
