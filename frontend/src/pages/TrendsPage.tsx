import type { Data, Layout } from "plotly.js";
import { Link, useSearchParams } from "react-router-dom";
import { api } from "../api/client";
import { Plot, chartColors, themedLayout } from "../components/PlotlyChart";
import { Section } from "../components/Provenance";
import { ALL_REGIONS, Figures, RegionTabs, regionFrom } from "../components/Regional";
import { ErrorState, LoadingState } from "../components/StateViews";
import { useApiQuery } from "../hooks/useApi";
import { useMediaQuery } from "../hooks/useMediaQuery";
import { formatCases, formatWeek, isoWeek } from "../lib/situation";

/** Colour-blind-safe (Okabe–Ito) for earlier years; the latest year takes the accent colour. */
const YEAR_COLORS = ["#999999", "#56B4E9", "#E69F00", "#CC79A7", "#D55E00"];

/** Year a week belongs to under ISO rules: the year of its Thursday. */
const isoYear = (week: string) => new Date(Date.parse(`${week}T00:00:00Z`) + 3 * 86_400_000).getUTCFullYear();

export function TrendsPage({ dark }: { dark: boolean }) {
  const [params, setParams] = useSearchParams();
  const region = regionFrom(params.get("region"), ALL_REGIONS);
  const series = useApiQuery(() => api.getSeries(region), [region]);
  const isPhone = useMediaQuery("(max-width: 639px)");
  const c = chartColors(dark);
  const h = isPhone ? 280 : 340;

  const header = (
    <>
      <header>
        <h1 className="text-[1.5rem] font-semibold tracking-tight text-ink">Dengue Trends</h1>
        <p className="mt-1 max-w-3xl text-[13px] leading-relaxed text-ink-soft">
          Weekly suspected dengue cases reported to NIH since May 2023. Weeks a province did not report are left
          empty.
        </p>
      </header>
      <RegionTabs value={region} onChange={(r) => setParams({ region: r }, { replace: true })} options={ALL_REGIONS} />
    </>
  );
  if (series.error) return <div className="space-y-8">{header}<ErrorState error={series.error} onRetry={series.reload} /></div>;
  if (series.loading || !series.data) return <div className="space-y-8">{header}<LoadingState label="Loading weekly cases…" /></div>;

  const s = series.data;
  const rows = s.weeks.map((week, i) => ({ week, cases: s.cases[i], temp: s.temperature[i], rain: s.rainfall[i] }));
  const seen = rows.filter((r): r is typeof r & { cases: number } => r.cases !== null);
  const largest = seen.reduce((b, r) => (r.cases > b.cases ? r : b), seen[0]);
  const last = seen[seen.length - 1];
  const years = [...new Set(rows.map((r) => isoYear(r.week)))]
    .map((year) => {
      const all = rows.filter((r) => isoYear(r.week) === year);
      const got = all.filter((r) => r.cases !== null);
      const peak = got.reduce<(typeof all)[number] | null>((b, r) => (b === null || r.cases! > b.cases! ? r : b), null);
      return { year, weeks: all.length, reported: got.length, total: got.reduce((t, r) => t + r.cases!, 0), peak, all };
    })
    .filter((y) => y.reported > 0);

  const axis = (text: string) => ({ title: { text, font: { size: 11 } }, rangemode: "tozero" as const });
  const config = { responsive: true, displaylogo: false, displayModeBar: false as const };
  const seasonData: Data[] = years.map((y, i) => ({
    x: y.all.map((r) => isoWeek(r.week)),
    y: y.all.map((r) => r.cases),
    type: "scatter",
    mode: "lines",
    connectgaps: false,
    name: String(y.year),
    line: { color: i === years.length - 1 ? c.telemetry : YEAR_COLORS[i % YEAR_COLORS.length], width: i === years.length - 1 ? 2.8 : 1.6 },
    hovertemplate: `${y.year}, week %{x}: %{y:,.0f} cases<extra></extra>`,
  }));

  return (
    <div className="space-y-8">
      {header}

      <Figures
        items={[
          { label: "Suspected cases reported", value: formatCases(seen.reduce((t, r) => t + r.cases, 0)), note: "since 29 May 2023" },
          { label: "Weeks with a report", value: `${seen.length} of ${rows.length}`, testId: "weeks-reported" },
          { label: "Largest week", value: formatCases(largest.cases), note: `week of ${formatWeek(largest.week)}` },
          { label: "Latest report", value: formatCases(last.cases), note: `week of ${formatWeek(last.week)}` },
        ]}
      />

      <Section id="weekly" title="Cases by week">
        <Plot
          data={[
            {
              x: rows.map((r) => r.week),
              y: rows.map((r) => r.cases),
              type: "scatter",
              mode: "lines",
              connectgaps: false,
              line: { color: c.telemetry, width: 2 },
              hovertemplate: "%{x|%d %b %Y}: %{y:,.0f} cases<extra></extra>",
            },
          ]}
          layout={themedLayout(
            { hovermode: "closest", xaxis: { type: "date", tickformat: "%b %Y" }, yaxis: axis("Suspected cases per week"), margin: { t: 12 } },
            dark,
            h,
          )}
          useResizeHandler
          style={{ width: "100%", height: h }}
          config={config}
        />
      </Section>

      <Section id="seasons" title="Years compared" description="Each year on the same calendar. The latest year is drawn thicker.">
        <Plot
          data={seasonData}
          layout={themedLayout(
            {
              showlegend: true,
              legend: { orientation: "h", x: 0, y: 1.12, font: { size: 11 } },
              hovermode: "closest",
              xaxis: { title: { text: "Week of the year", font: { size: 11 } }, range: [1, 53], dtick: 4 },
              yaxis: axis("Suspected cases per week"),
              margin: { t: 36 },
            },
            dark,
            h,
          )}
          useResizeHandler
          style={{ width: "100%", height: h }}
          config={config}
        />
      </Section>

      <Section
        id="years"
        title="Year by year"
        description="2023 starts in the last week of May and the latest year is not complete, so totals of those years cannot be compared with full years."
      >
        <div className="overflow-x-auto rounded-lg border border-hair">
          <table className="data-table tabular-nums" data-testid="year-table">
            <thead>
              <tr>
                <th>Year</th>
                <th className="text-right">Weeks reported</th>
                <th className="text-right">Suspected cases</th>
                <th>Largest week</th>
                <th className="text-right">Cases that week</th>
              </tr>
            </thead>
            <tbody>
              {years.map((y) => (
                <tr key={y.year}>
                  <td>{y.year}</td>
                  <td className="text-right">
                    {y.reported} of {y.weeks}
                  </td>
                  <td className="text-right">{formatCases(y.total)}</td>
                  <td>{y.peak ? formatWeek(y.peak.week) : "—"}</td>
                  <td className="text-right">{y.peak ? formatCases(y.peak.cases!) : "—"}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </Section>

      <Section
        id="weather"
        title="Cases and weather"
        description="The same weeks with observed temperature and rainfall. Seeing them together does not show that one causes the other."
      >
        <Plot
          data={[
            {
              x: rows.map((r) => r.week),
              y: rows.map((r) => r.cases),
              type: "scatter",
              mode: "lines",
              connectgaps: false,
              name: "Suspected cases",
              line: { color: c.telemetry, width: 2 },
              hovertemplate: "%{y:,.0f} cases<extra></extra>",
            },
            {
              x: rows.map((r) => r.week),
              y: rows.map((r) => r.temp),
              type: "scatter",
              mode: "lines",
              yaxis: "y2",
              name: "Mean temperature (°C)",
              line: { color: c.warning, width: 1.5 },
              hovertemplate: "%{y:.1f} °C<extra></extra>",
            },
            {
              x: rows.map((r) => r.week),
              y: rows.map((r) => r.rain),
              type: "bar",
              yaxis: "y3",
              name: "Rainfall (mm a week)",
              marker: { color: c.solver, opacity: 0.7 },
              hovertemplate: "%{y:.0f} mm<extra></extra>",
            },
          ]}
          layout={themedLayout(
            {
              hovermode: "x unified",
              showlegend: true,
              legend: { orientation: "h", x: 0, y: 1.08, font: { size: 11 } },
              margin: { l: 56, r: 16, t: 36, b: 36 },
              xaxis: { type: "date", tickformat: "%b %Y", anchor: "y3" },
              yaxis: { ...axis("Cases"), domain: [0.55, 1] },
              yaxis2: { title: { text: "°C", font: { size: 11 } }, domain: [0.28, 0.5], gridcolor: c.grid, tickfont: { size: 11, color: c.muted } },
              yaxis3: { ...axis("mm"), domain: [0, 0.22], gridcolor: c.grid, tickfont: { size: 11, color: c.muted } },
            } as Partial<Layout>,
            dark,
            isPhone ? 380 : 460,
          )}
          useResizeHandler
          style={{ width: "100%", height: isPhone ? 380 : 460 }}
          config={config}
        />
      </Section>

      <p className="text-[13px] text-ink-soft">
        Older national figures (confirmed cases, 2013–2017) are kept separately because they use another case
        definition:{" "}
        <Link to="/methodology/national/trends" className="text-telemetry underline-offset-2 hover:underline">
          national cases, 2013–2017
        </Link>
        .
      </p>
    </div>
  );
}
