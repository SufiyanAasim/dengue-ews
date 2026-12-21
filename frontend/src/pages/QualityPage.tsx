import { api } from "../api/client";
import { Section } from "../components/Provenance";
import { ALL_REGIONS } from "../components/Regional";
import { formatCases, formatWeek } from "../lib/situation";
import { PlotlyChart } from "../components/PlotlyChart";
import { EmptyState, ErrorState, LoadingState } from "../components/StateViews";
import { useApiQuery } from "../hooks/useApi";

export function QualityPage({ dark }: { dark: boolean }) {
  const quality = useApiQuery(() => api.getQuality(), []);
  const regional = useApiQuery(() => api.getRegionalQuality(), []);

  if (quality.loading) return <LoadingState label="Loading data quality report..." />;
  if (quality.error) return <ErrorState error={quality.error} onRetry={quality.reload} />;

  const q = quality.data;
  if (!q) return <EmptyState message="Quality report unavailable." />;

  return (
    <div className="space-y-5">
      <header className="pb-1">
        <h1 className="page-title">Data Quality</h1>
      </header>

      {regional.data && (
        <Section
          id="bulletins"
          title="Provincial data from NIH bulletins"
          description={`Every count is read from the published PDF tables and the row is added up against its printed total. ${regional.data.bulletins_with_dengue_row} of ${regional.data.bulletins_read} bulletins list dengue in the province table.`}
        >
          <div className="overflow-x-auto rounded-lg border border-hair">
            <table className="data-table tabular-nums" data-testid="regional-quality">
              <thead>
                <tr>
                  <th>Province</th>
                  <th className="text-right">Weeks reported</th>
                  <th className="text-right">Not reported</th>
                  <th className="text-right">Suspected cases</th>
                </tr>
              </thead>
              <tbody>
                {ALL_REGIONS.map(({ code, name }) => {
                  const x = regional.data!.regions[code];
                  return (
                    <tr key={code}>
                      <td>{name}</td>
                      <td className="text-right">
                        {x.weeks_reported} of {x.weeks_in_run}
                      </td>
                      <td className="text-right">{x.weeks_missing}</td>
                      <td className="text-right">{formatCases(x.total_cases)}</td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
          <ul className="max-w-4xl list-disc space-y-1.5 pl-5 text-[13.5px] leading-relaxed text-ink">
            {regional.data.opendengue_check && (
              <li>
                Cross-check: over {regional.data.opendengue_check.months} months the bulletins add up to{" "}
                {formatCases(regional.data.opendengue_check.nih_total)} cases and OpenDengue has{" "}
                {formatCases(regional.data.opendengue_check.opendengue_total)} (correlation of the monthly totals{" "}
                {regional.data.opendengue_check.monthly_correlation.toFixed(2)}).
              </li>
            )}
            <li>
              {regional.data.checksum_mismatches.length} bulletins print a total that does not match their own row
              (weeks of {regional.data.checksum_mismatches.map((m) => formatWeek(m.week_start)).join(", ")}). The
              provincial figures are kept as printed.
            </li>
            <li>
              Punjab shows a zero in {regional.data.punjab_zero_weeks_treated_as_missing.length} weeks that stand
              next to unreported weeks. These are treated as not reported.
            </li>
          </ul>
        </Section>
      )}

      <header className="border-t border-hair pt-5">
        <h2 className="text-[15px] font-semibold text-ink">National study data, 2013–2017</h2>
        <p className="page-sub mt-1">
          Region: <span className="font-medium">{q.region}</span> | Resolution:{" "}
          <span className="font-mono">{q.temporal_resolution}</span> | Case Definition:{" "}
          <span className="font-mono">{q.case_definition}</span> | Gap Fill:{" "}
          <span className="font-mono">{q.gap_fill_method}</span>
        </p>
      </header>

      <PlotlyChart
        dark={dark}
        height={260}
        data={[
          {
            x: q.by_year.map((y) => String(y.year)),
            y: q.by_year.map((y) => y.calendar_weeks - y.cases_missing_raw),
            type: "bar",
            name: "Raw Observed Weeks",
            marker: { color: dark ? "#2dd4bf" : "#0d9488" },
          },
          {
            x: q.by_year.map((y) => String(y.year)),
            y: q.by_year.map((y) => y.cases_filled),
            type: "bar",
            name: "Filled (<=2w)",
            marker: { color: "#d97706" },
          },
          {
            x: q.by_year.map((y) => String(y.year)),
            y: q.by_year.map((y) => y.cases_missing_after_fill),
            type: "bar",
            name: "Remaining Missing (>2w)",
            marker: { color: dark ? "#f43f5e" : "#e11d48" },
          },
        ]}
        layout={{
          title: { text: "Missing-Value & Coverage Strip by Year" },
          barmode: "stack",
          xaxis: { title: { text: "Year" } },
          yaxis: { title: { text: "Calendar Weeks" } },
        }}
      />

      <div className="glass max-h-[520px] overflow-auto">
        <table className="data-table tabular-nums" data-testid="national-quality">
          <thead>
            <tr>
              <th className="p-2.5">Year</th>
              <th className="p-2.5">Weeks</th>
              <th className="p-2.5">Raw Missing</th>
              <th className="p-2.5">Filled</th>
              <th className="p-2.5">Missing After Fill</th>
              <th className="p-2.5">Case Outliers</th>
              <th className="p-2.5">Weather Outliers</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-hair">
            {q.by_year.map((row) => (
              <tr key={row.year}>
                <td className="p-2.5 font-mono">{row.year}</td>
                <td className="p-2.5">{row.calendar_weeks}</td>
                <td className="p-2.5">{row.cases_missing_raw}</td>
                <td className="p-2.5">{row.cases_filled}</td>
                <td className="p-2.5">{row.cases_missing_after_fill}</td>
                <td className="p-2.5">{row.cases_outliers_flagged}</td>
                <td className="p-2.5">{row.weather_outliers_flagged}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>

      {q.weather_cross_check_noaa_ghcnd && (
        <div className="glass p-4 text-xs space-y-1">
          <div className="font-semibold">Weather Cross-Check (NOAA GHCN-Daily)</div>
          <p className="text-ink-soft">
            Station: <span className="font-mono">{q.weather_cross_check_noaa_ghcnd.station}</span> | Temp
            Pearson r: <span className="font-mono">{q.weather_cross_check_noaa_ghcnd.temp_pearson_r}</span> |
            Rainfall Pearson r:{" "}
            <span className="font-mono">{q.weather_cross_check_noaa_ghcnd.rainfall_pearson_r}</span>
          </p>
        </div>
      )}
    </div>
  );
}
