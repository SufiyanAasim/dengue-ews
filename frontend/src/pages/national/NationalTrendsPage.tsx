import type { Data, Layout, Shape } from "plotly.js";
import { api, type CaseRow } from "../../api/client";
import { Plot, chartColors, themedLayout } from "../../components/PlotlyChart";
import { HistoricalNotice, Section } from "../../components/Provenance";
import { EmptyState, ErrorState, LoadingState } from "../../components/StateViews";
import { useApiQuery } from "../../hooks/useApi";
import { useDataStatus } from "../../hooks/useDataStatus";
import { useMediaQuery } from "../../hooks/useMediaQuery";
import { formatCases, formatWeek, isoWeek, observedRows } from "../../lib/situation";

interface YearRow {
  year: number;
  weeks: number;
  total: number;
  peakWeek: string;
  peakCases: number;
}

function byYear(cases: CaseRow[]): YearRow[] {
  const map = new Map<number, Array<{ week: string; cases: number }>>();
  for (const r of observedRows(cases)) {
    // A Monday-start week belongs to the year its Thursday falls in (ISO 8601), so 31 Dec 2012 counts as 2013.
    const y = new Date(Date.parse(`${r.week}T00:00:00Z`) + 3 * 86_400_000).getUTCFullYear();
    map.set(y, [...(map.get(y) ?? []), r]);
  }
  return [...map.entries()]
    .sort(([a], [b]) => a - b)
    .map(([year, rows]) => {
      const peak = rows.reduce((b, r) => (r.cases > b.cases ? r : b), rows[0]);
      return {
        year,
        weeks: rows.length,
        total: rows.reduce((s, r) => s + r.cases, 0),
        peakWeek: peak.week,
        peakCases: peak.cases,
      };
    });
}

/** Distinct, colour-blind-safe series colours (Okabe–Ito), oldest to newest. */
const YEAR_COLORS = ["#999999", "#56B4E9", "#E69F00", "#009E73", "#CC79A7", "#0072B2", "#D55E00"];

export function NationalTrendsPage({ dark }: { dark: boolean }) {
  const cases = useApiQuery(() => api.getCases(), []);
  const weather = useApiQuery(() => api.getWeather(), []);
  const regions = useApiQuery(() => api.getRegions(), []);
  const { status } = useDataStatus();
  const isPhone = useMediaQuery("(max-width: 639px)");
  const c = chartColors(dark);

  if (cases.loading) return <LoadingState label="Loading reported cases…" />;
  if (cases.error) return <ErrorState error={cases.error} onRetry={cases.reload} />;
  const rows = cases.data ?? [];
  const obs = observedRows(rows);
  if (obs.length === 0) return <EmptyState message="No reported cases in the database." />;

  const years = byYear(rows);
  const total = obs.reduce((s, r) => s + r.cases, 0);
  const largest = obs.reduce((b, r) => (r.cases > b.cases ? r : b), obs[0]);
  const filled = rows.filter((r) => r.is_interpolated && r.reported_cases !== null);
  const outbreakYears = years.filter((y) => y.peakCases >= 100).map((y) => y.year);
  const regionName = regions.data?.[0]?.name ?? "Pakistan (National)";

  const seasonShapes: Partial<Shape>[] = outbreakYears.map((yr) => ({
    type: "rect",
    xref: "x",
    yref: "paper",
    x0: `${yr}-07-01`,
    x1: `${yr}-12-31`,
    y0: 0,
    y1: 1,
    fillcolor: dark ? "rgba(148,163,184,0.07)" : "rgba(15,23,42,0.04)",
    line: { width: 0 },
    layer: "below",
  }));

  const h = isPhone ? 280 : 340;

  const seasonData: Data[] = years.map((y, i) => {
    const pts = obs.filter((r) => r.week.startsWith(String(y.year)));
    const latest = i === years.length - 1;
    return {
      x: pts.map((r) => isoWeek(r.week)),
      y: pts.map((r) => r.cases),
      type: "scatter",
      mode: "lines",
      name: String(y.year),
      line: { color: YEAR_COLORS[i % YEAR_COLORS.length], width: latest ? 2.8 : 1.6 },
      hovertemplate: `${y.year}, week %{x}: %{y:,.0f} cases<extra></extra>`,
    };
  });

  const recent = rows.slice(-156);
  const from = recent[0]?.week_start ?? "";
  const w = (weather.data ?? []).filter((r) => r.week_start >= from);

  return (
    <div className="space-y-8">
      <header>
        <h1 className="text-[1.5rem] font-semibold tracking-tight text-ink">National cases, 2013–2017</h1>
        <p className="mt-1 max-w-3xl text-[13px] leading-relaxed text-ink-soft">
          Weekly confirmed dengue cases reported for {regionName}, {formatWeek(obs[0].week)} to{" "}
          {formatWeek(obs[obs.length - 1].week)}. Source: OpenDengue V1.4 (national totals).
        </p>
      </header>

      <HistoricalNotice status={status} />

      <section aria-label="Totals" className="grid grid-cols-2 divide-hair border-y border-hair sm:divide-x lg:grid-cols-4">
        {[
          { label: "Cases reported", value: formatCases(total), note: `${obs.length} weeks with a report` },
          { label: "Outbreak seasons", value: String(outbreakYears.length), note: outbreakYears.join(", ") || "—" },
          {
            label: "Largest week",
            value: formatCases(largest.cases),
            note: `week of ${formatWeek(largest.week)}`,
          },
          {
            label: "Gap-filled weeks",
            value: String(filled.length),
            note: "short gaps (≤ 2 weeks) interpolated",
          },
        ].map((f) => (
          <div key={f.label} className="min-w-0 px-4 py-3 first:pl-0">
            <div className="text-[12px] font-medium text-ink-muted">{f.label}</div>
            <div className="mt-1 text-[1.35rem] font-semibold text-ink tabular-nums">{f.value}</div>
            <div className="mt-0.5 text-[12px] text-ink-soft">{f.note}</div>
          </div>
        ))}
      </section>

      <Section
        id="weekly"
        title="Reported cases by week"
        description="Shaded: July–December of each outbreak season (a year whose largest week reached 100 cases). Amber diamonds: weeks filled by interpolation."
      >
        <Plot
          data={[
            {
              x: obs.map((r) => r.week),
              y: obs.map((r) => r.cases),
              type: "scatter",
              mode: "lines",
              name: "Reported cases",
              line: { color: c.reported, width: 1.8 },
              hovertemplate: "%{x|%d %b %Y}: %{y:,.0f} cases<extra></extra>",
            },
            {
              x: filled.map((r) => r.week_start),
              y: filled.map((r) => r.reported_cases),
              type: "scatter",
              mode: "markers",
              name: "Gap-filled week",
              marker: { color: c.warning, size: 7, symbol: "diamond" },
              hovertemplate: "%{x|%d %b %Y}: %{y:,.0f} (interpolated)<extra></extra>",
            },
          ]}
          layout={themedLayout(
            {
              showlegend: true,
              legend: { orientation: "h", x: 0, y: 1.12, font: { size: 11 } },
              hovermode: "closest",
              shapes: seasonShapes,
              xaxis: { type: "date", tickformat: "%b %Y" },
              yaxis: { title: { text: "Cases per week", font: { size: 11 } }, rangemode: "tozero" },
              margin: { t: 36 },
            },
            dark,
            h,
          )}
          useResizeHandler
          style={{ width: "100%", height: h }}
          config={{ responsive: true, displaylogo: false, displayModeBar: false }}
        />
      </Section>

      <Section
        id="seasons"
        title="Seasons compared"
        description="Each year's weekly cases on the same calendar, so seasons can be compared directly. The most recent year is drawn thicker."
      >
        <Plot
          data={seasonData}
          layout={themedLayout(
            {
              showlegend: true,
              legend: { orientation: "h", x: 0, y: 1.12, font: { size: 11 } },
              hovermode: "closest",
              xaxis: { title: { text: "Week of the year", font: { size: 11 } }, range: [1, 53], dtick: 4 },
              yaxis: { title: { text: "Cases per week", font: { size: 11 } }, rangemode: "tozero" },
              margin: { t: 36 },
            },
            dark,
            h,
          )}
          useResizeHandler
          style={{ width: "100%", height: h }}
          config={{ responsive: true, displaylogo: false, displayModeBar: false }}
        />
      </Section>

      <Section
        id="years"
        title="Year by year"
        description="Totals cover only the weeks with a report, so years with fewer reported weeks are not directly comparable."
      >
        <div className="overflow-x-auto rounded-lg border border-hair">
          <table className="data-table tabular-nums" data-testid="year-table">
            <thead>
              <tr>
                <th>Year</th>
                <th className="text-right">Weeks reported</th>
                <th className="text-right">Cases reported</th>
                <th>Largest week</th>
                <th className="text-right">Cases that week</th>
              </tr>
            </thead>
            <tbody>
              {years.map((y) => (
                <tr key={y.year}>
                  <td>{y.year}</td>
                  <td className="text-right">{y.weeks}</td>
                  <td className="text-right">{formatCases(y.total)}</td>
                  <td>{formatWeek(y.peakWeek)}</td>
                  <td className="text-right">{formatCases(y.peakCases)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </Section>

      <Section
        id="weather"
        title="Cases and weather"
        description="Weekly cases against Karachi temperature and rainfall (NASA POWER, 24.86 N 67.01 E) over the last three years of data. Karachi weather stands in for the whole country; the model uses temperature through mosquito biology, and rainfall is shown for context."
      >
        {weather.loading ? (
          <LoadingState label="Loading weather…" />
        ) : weather.error ? (
          <ErrorState error={weather.error} onRetry={weather.reload} />
        ) : (
          <Plot
            data={[
              {
                x: recent.map((r) => r.week_start),
                y: recent.map((r) => r.reported_cases),
                type: "scatter",
                mode: "lines",
                line: { color: c.reported, width: 1.6 },
                name: "Reported cases",
                hovertemplate: "%{y:,.0f} cases<extra></extra>",
              },
              {
                x: w.map((r) => r.week_start),
                y: w.map((r) => r.avg_temp),
                type: "scatter",
                mode: "lines",
                yaxis: "y2",
                line: { color: c.warning, width: 1.5 },
                name: "Mean temperature (°C)",
                hovertemplate: "%{y:.1f} °C<extra></extra>",
              },
              {
                x: w.map((r) => r.week_start),
                y: w.map((r) => r.rainfall),
                type: "bar",
                yaxis: "y3",
                marker: { color: c.solver, opacity: 0.7 },
                name: "Rainfall (mm/week)",
                hovertemplate: "%{y:.0f} mm<extra></extra>",
              },
            ]}
            layout={themedLayout(
              {
                margin: { l: 52, r: 48, t: 36, b: 36 },
                hovermode: "x unified",
                showlegend: true,
                legend: { orientation: "h", x: 0, y: 1.12, font: { size: 11 } },
                xaxis: { type: "date", tickformat: "%b %Y" },
                yaxis: { title: { text: "Cases / week", font: { size: 11 } }, domain: [0.3, 1], rangemode: "tozero" },
                yaxis2: {
                  title: { text: "°C", font: { size: 11 } },
                  overlaying: "y",
                  side: "right",
                  showgrid: false,
                  tickfont: { color: c.warning, size: 11 },
                },
                yaxis3: {
                  title: { text: "mm", font: { size: 11 } },
                  domain: [0, 0.22],
                  rangemode: "tozero",
                  tickfont: { color: c.solver, size: 10 },
                },
              } as Partial<Layout>,
              dark,
              isPhone ? 320 : 400,
            )}
            useResizeHandler
            style={{ width: "100%", height: isPhone ? 320 : 400 }}
            config={{ responsive: true, displaylogo: false, displayModeBar: false }}
          />
        )}
      </Section>
    </div>
  );
}
