import type { Shape } from "plotly.js";
import { api } from "../api/client";
import { PlotlyChart } from "../components/PlotlyChart";
import { EmptyState, ErrorState, LoadingState } from "../components/StateViews";
import { useApiQuery } from "../hooks/useApi";

export function DataPage({ dark }: { dark: boolean }) {
  const cases = useApiQuery(() => api.getCases(), []);
  const weather = useApiQuery(() => api.getWeather(), []);
  const btSummary = useApiQuery(() => api.getBacktestSummary(), []);

  if (cases.loading || weather.loading) {
    return <LoadingState label="Loading historical cases and weather..." />;
  }
  if (cases.error) return <ErrorState error={cases.error} onRetry={cases.reload} />;
  if (weather.error) return <ErrorState error={weather.error} onRetry={weather.reload} />;

  const caseRows = cases.data ?? [];
  const weatherRows = weather.data ?? [];
  if (caseRows.length === 0 || weatherRows.length === 0) {
    return <EmptyState message="No historical case or weather records in database." />;
  }

  const rawObs = caseRows.filter((r) => !r.is_interpolated);
  const interpObs = caseRows.filter((r) => r.is_interpolated);
  const seasons = btSummary.data?.params.seasons ?? [];

  const seasonShapes: Partial<Shape>[] = seasons.map((yr) => ({
    type: "rect",
    xref: "x",
    yref: "paper",
    x0: `${yr}-07-01`,
    x1: `${yr}-12-31`,
    y0: 0,
    y1: 1,
    fillcolor: dark ? "rgba(45, 212, 191, 0.08)" : "rgba(15, 118, 110, 0.08)",
    line: { width: 0 },
  }));

  return (
    <div className="space-y-5">
      <header className="pb-1">
        <h1 className="page-title">Historical Surveillance &amp; Weather Data</h1>
        <p className="page-sub mt-1">
          Observed weekly cases ({caseRows.length} calendar weeks; {interpObs.length} interpolated weeks
          marked in amber) and Karachi NASA POWER weather. Shaded bands indicate outbreak seasons (
          {seasons.join(", ") || "N/A"}).
        </p>
      </header>

      <PlotlyChart
        dark={dark}
        data={[
          {
            x: rawObs.map((r) => r.week_start),
            y: rawObs.map((r) => r.reported_cases),
            type: "scatter",
            mode: "lines+markers",
            name: "Observed Cases",
            marker: { size: 4, color: dark ? "#2dd4bf" : "#0d9488" },
            line: { color: dark ? "#2dd4bf" : "#0d9488", width: 1.5 },
          },
          {
            x: interpObs.map((r) => r.week_start),
            y: interpObs.map((r) => r.reported_cases),
            type: "scatter",
            mode: "markers",
            name: "Interpolated Cases (<=2w gap)",
            marker: { size: 7, symbol: "diamond", color: "#d97706" },
          },
        ]}
        layout={{
          title: { text: "Weekly Reported Dengue Cases" },
          shapes: seasonShapes,
          xaxis: { title: { text: "Week Start" } },
          yaxis: { title: { text: "Cases / Week" } },
        }}
      />

      <PlotlyChart
        dark={dark}
        data={[
          {
            x: weatherRows.map((w) => w.week_start),
            y: weatherRows.map((w) => w.avg_temp),
            type: "scatter",
            mode: "lines",
            name: "Mean Temp (C)",
            line: { color: dark ? "#f59e0b" : "#d97706", width: 1.5 },
          },
          {
            x: weatherRows.map((w) => w.week_start),
            y: weatherRows.map((w) => w.rainfall),
            type: "bar",
            name: "Weekly Rainfall (mm)",
            yaxis: "y2",
            marker: { color: dark ? "rgba(56,189,248,0.45)" : "rgba(2,132,199,0.4)" },
          },
        ]}
        layout={{
          title: { text: "Karachi Weekly Temperature & Rainfall" },
          shapes: seasonShapes,
          xaxis: { title: { text: "Week Start" } },
          yaxis: { title: { text: "Temperature (C)" } },
          yaxis2: { title: { text: "Rainfall (mm)" }, overlaying: "y", side: "right", showgrid: false },
        }}
      />
    </div>
  );
}
