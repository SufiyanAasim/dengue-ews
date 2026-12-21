import { api } from "../api/client";
import { PlotlyChart } from "../components/PlotlyChart";
import { EmptyState, ErrorState, LoadingState } from "../components/StateViews";
import { useApiQuery } from "../hooks/useApi";

export function QualityPage({ dark }: { dark: boolean }) {
  const quality = useApiQuery(() => api.getQuality(), []);

  if (quality.loading) return <LoadingState label="Loading data quality report..." />;
  if (quality.error) return <ErrorState error={quality.error} onRetry={quality.reload} />;

  const q = quality.data;
  if (!q) return <EmptyState message="Quality report unavailable." />;

  return (
    <div className="space-y-5">
      <header className="pb-1">
        <h1 className="page-title">Data Quality &amp; Provenance Report</h1>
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
        <table className="data-table tabular-nums">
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
