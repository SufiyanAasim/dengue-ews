import { useState } from "react";
import { Check, Copy, Download } from "lucide-react";
import { api, type CaseRow, type WeatherRow } from "../api/client";
import { Section } from "../components/Provenance";
import { EmptyState, ErrorState, LoadingState } from "../components/StateViews";
import { useApiQuery } from "../hooks/useApi";
import { formatWeek } from "../lib/situation";

const CITATION =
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
          Historical surveillance and weather data behind every figure: {caseRows.length} calendar weeks from{" "}
          {formatWeek(caseRows[0].week_start)} to {formatWeek(caseRows[caseRows.length - 1].week_start)},{" "}
          {reported} with a reported count and {filled} filled by interpolation. All data is historical; nothing
          is fetched live.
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
                <td className="font-medium text-ink">OpenDengue V1.4 (CC BY 4.0)</td>
                <td>Weekly confirmed dengue cases, Pakistan national totals</td>
                <td>Trends, model fitting, back-testing</td>
                <td>Historical surveillance</td>
              </tr>
              <tr>
                <td className="font-medium text-ink">NASA POWER daily weather</td>
                <td>Temperature, rainfall, humidity at 24.86 N, 67.01 E (Karachi)</td>
                <td>Mosquito trait curves in the model; future weeks use a 10-year average</td>
                <td>Historical observations (no weather forecasts)</td>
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
            <Download aria-hidden="true" className="h-3.5 w-3.5" /> Download weekly data (CSV)
          </button>
        </div>
      </Section>

      {region && (
        <Section id="limits" title="Scope and limitations">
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

      <Section id="table" title="Weekly records" description="Every week in the database, newest first.">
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
