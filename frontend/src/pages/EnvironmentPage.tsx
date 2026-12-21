import type { Layout } from "plotly.js";
import { useSearchParams } from "react-router-dom";
import { api, type EnvironmentResponse } from "../api/client";
import { Plot, chartColors, themedLayout } from "../components/PlotlyChart";
import { Section } from "../components/Provenance";
import { ALL_REGIONS, Figures, RegionTabs, regionFrom } from "../components/Regional";
import { ErrorState, LoadingState } from "../components/StateViews";
import { useApiQuery } from "../hooks/useApi";
import { useMediaQuery } from "../hooks/useMediaQuery";
import { formatWeek } from "../lib/situation";

const mean = (v: number[]) => (v.length ? v.reduce((s, x) => s + x, 0) / v.length : null);
const one = (v: number | null, unit: string) => (v === null ? "—" : `${v.toFixed(1)} ${unit}`);

function suitabilityWord(v: number, tooCool: boolean): string {
  if (v < 5) return `${tooCool ? "too cool" : "too hot"} for much dengue transmission`;
  if (v < 40) return "weak conditions for transmission";
  if (v < 75) return "moderate conditions for transmission";
  return "favourable conditions for transmission";
}

function weatherSentence(e: EnvironmentResponse): string {
  const w = e.observed[e.observed.length - 1];
  if (w.temperature === null) return "";
  const d = w.temperature - w.temperature_normal;
  const relation = Math.abs(d) < 0.5 ? "close to" : `${Math.abs(d).toFixed(1)} °C ${d > 0 ? "above" : "below"}`;
  return `In the week of ${formatWeek(w.week_start)}, ${e.places.join(" and ")} averaged ${w.temperature.toFixed(
    1,
  )} °C, ${relation} the ${e.normal_years[0]}–${e.normal_years[1]} average of ${w.temperature_normal.toFixed(1)} °C.`;
}

export function EnvironmentPage({ dark }: { dark: boolean }) {
  const [params, setParams] = useSearchParams();
  const region = regionFrom(params.get("region"), ALL_REGIONS);
  const env = useApiQuery(() => api.getEnvironment(region), [region]);
  const isPhone = useMediaQuery("(max-width: 639px)");
  const c = chartColors(dark);
  const config = { responsive: true, displaylogo: false, displayModeBar: false as const };

  const header = (
    <>
      <header>
        <h1 className="text-[1.5rem] font-semibold tracking-tight text-ink">Weather &amp; Environment</h1>
        <p className="mt-1 max-w-3xl text-[13px] leading-relaxed text-ink-soft">
          Observed weather, the usual weather for the time of year, and the forecast for the next days, with what the
          temperature means for the mosquito that spreads dengue.
        </p>
      </header>
      <RegionTabs value={region} onChange={(r) => setParams({ region: r }, { replace: true })} options={ALL_REGIONS} />
    </>
  );
  if (env.error) return <div className="space-y-8">{header}<ErrorState error={env.error} onRetry={env.reload} /></div>;
  if (env.loading || !env.data) return <div className="space-y-8">{header}<LoadingState label="Loading weather…" /></div>;

  const e = env.data;
  const obs = e.observed;
  const last = obs[obs.length - 1];
  const days = e.forecast.days;
  const fcTemp = mean(days.flatMap((d) => (d.temperature === null ? [] : [d.temperature])));
  const fcSuit = mean(days.flatMap((d) => (d.suitability === null ? [] : [d.suitability])));
  const fcRain = days.reduce((s, d) => s + (d.rainfall ?? 0), 0);
  const h = isPhone ? 280 : 330;
  const legend = { orientation: "h" as const, x: 0, y: 1.12, font: { size: 11 } };

  return (
    <div className="space-y-8">
      {header}

      <div className="max-w-3xl space-y-2 text-[15px] leading-relaxed text-ink" data-testid="weather-summary">
        <p>{weatherSentence(e)}</p>
        {e.forecast.available && fcTemp !== null && fcSuit !== null ? (
          <p>
            The forecast to {formatWeek(days[days.length - 1].date)} averages {fcTemp.toFixed(1)} °C with{" "}
            {fcRain.toFixed(0)} mm of rain: {suitabilityWord(fcSuit, fcTemp < e.best_temperature)}.
          </p>
        ) : (
          <p className="text-ink-soft">The weather forecast service cannot be reached right now, so only observed weather is shown.</p>
        )}
      </div>

      <Figures
        items={[
          { label: "Temperature, latest week", value: one(last.temperature, "°C"), note: `usual ${last.temperature_normal.toFixed(1)} °C` },
          { label: "Rainfall, latest week", value: one(last.rainfall, "mm"), note: `usual ${last.rainfall_normal.toFixed(1)} mm` },
          { label: "Humidity, latest week", value: last.humidity === null ? "—" : `${Math.round(last.humidity)}%`, note: `usual ${Math.round(last.humidity_normal)}%` },
          {
            label: "Temperature suitability",
            value: last.suitability === null ? "—" : `${last.suitability}%`,
            note: `of the maximum, reached at ${e.best_temperature.toFixed(1)} °C`,
          },
        ]}
      />

      <Section
        id="forecast"
        title="Weather forecast"
        description={
          e.forecast.available
            ? `Daily forecast from Open-Meteo for ${e.forecast.places.join(" and ")}, retrieved ${new Date(e.forecast.retrieved_at ?? "").toLocaleString("en-GB", { dateStyle: "medium", timeStyle: "short" })}. Accuracy falls quickly after about a week.`
            : undefined
        }
      >
        {e.forecast.available ? (
          <Plot
            data={[
              {
                x: [...days.map((d) => d.date), ...[...days].reverse().map((d) => d.date)],
                y: [...days.map((d) => d.temperature_max), ...[...days].reverse().map((d) => d.temperature_min)],
                type: "scatter",
                mode: "lines",
                fill: "toself",
                fillcolor: dark ? "rgba(245,158,11,0.16)" : "rgba(217,119,6,0.14)",
                line: { width: 0 },
                hoverinfo: "skip",
                name: "Daily low to high",
              },
              {
                x: days.map((d) => d.date),
                y: days.map((d) => d.temperature),
                type: "scatter",
                mode: "lines+markers",
                line: { color: c.warning, width: 2, dash: "dash" },
                marker: { size: 5 },
                name: "Forecast mean (°C)",
                hovertemplate: "%{y:.1f} °C<extra></extra>",
              },
              {
                x: days.map((d) => d.date),
                y: days.map((d) => d.rainfall),
                type: "bar",
                yaxis: "y2",
                marker: { color: c.solver, opacity: 0.7 },
                name: "Forecast rain (mm)",
                hovertemplate: "%{y:.1f} mm<extra></extra>",
              },
            ]}
            layout={themedLayout(
              {
                showlegend: true,
                legend,
                hovermode: "x unified",
                margin: { t: 36 },
                xaxis: { type: "date", tickformat: "%d %b", anchor: "y2" },
                yaxis: { title: { text: "°C", font: { size: 11 } }, domain: [0.36, 1] },
                yaxis2: { title: { text: "mm", font: { size: 11 } }, domain: [0, 0.26], rangemode: "tozero", gridcolor: c.grid, tickfont: { size: 11, color: c.muted } },
              } as Partial<Layout>,
              dark,
              h,
            )}
            useResizeHandler
            style={{ width: "100%", height: h }}
            config={config}
          />
        ) : (
          <button type="button" className="btn" onClick={env.reload}>
            Try again
          </button>
        )}
      </Section>

      <Section
        id="year"
        title="The last 12 months against normal"
        description={`Solid: observed weekly mean temperature (NASA POWER). Dotted: the ${e.normal_years[0]}–${e.normal_years[1]} average for the same week. Bars: rainfall. The rain comes from a satellite product that is sometimes wrong: on 17 and 18 May 2020 it shows heavy rain in Karachi while the airport station recorded none.`}
      >
        <Plot
          data={[
            {
              x: obs.map((o) => o.week_start),
              y: obs.map((o) => o.temperature),
              type: "scatter",
              mode: "lines",
              name: "Observed (°C)",
              line: { color: c.warning, width: 2 },
              hovertemplate: "%{y:.1f} °C observed<extra></extra>",
            },
            {
              x: obs.map((o) => o.week_start),
              y: obs.map((o) => o.temperature_normal),
              type: "scatter",
              mode: "lines",
              name: "Usual (°C)",
              line: { color: c.muted, width: 1.5, dash: "dot" },
              hovertemplate: "%{y:.1f} °C usual<extra></extra>",
            },
            {
              x: obs.map((o) => o.week_start),
              y: obs.map((o) => o.rainfall),
              type: "bar",
              yaxis: "y2",
              name: "Observed rain (mm a week)",
              marker: { color: c.solver, opacity: 0.7 },
              hovertemplate: "%{y:.0f} mm<extra></extra>",
            },
          ]}
          layout={themedLayout(
            {
              showlegend: true,
              legend,
              hovermode: "x unified",
              margin: { t: 36 },
              xaxis: { type: "date", tickformat: "%b %Y", anchor: "y2" },
              yaxis: { title: { text: "°C", font: { size: 11 } }, domain: [0.36, 1] },
              yaxis2: { title: { text: "mm", font: { size: 11 } }, domain: [0, 0.26], rangemode: "tozero", gridcolor: c.grid, tickfont: { size: 11, color: c.muted } },
            } as Partial<Layout>,
            dark,
            h,
          )}
          useResizeHandler
          style={{ width: "100%", height: h }}
          config={config}
        />
      </Section>

      <Section
        id="suitability"
        title="How temperature affects transmission"
        description="From the project's host–vector equations with published mosquito data (Mordecai et al., 2017). It is a model result about temperature alone, not a measured risk."
      >
        <Plot
          data={[
            {
              x: obs.map((o) => o.week_start),
              y: obs.map((o) => o.suitability),
              type: "scatter",
              mode: "lines",
              fill: "tozeroy",
              fillcolor: c.telemetryFill,
              line: { color: c.telemetry, width: 2 },
              hovertemplate: "%{x|%d %b %Y}: %{y}%<extra></extra>",
            },
          ]}
          layout={themedLayout(
            {
              margin: { t: 12 },
              xaxis: { type: "date", tickformat: "%b %Y" },
              yaxis: { title: { text: "% of maximum", font: { size: 11 } }, range: [0, 105] },
            },
            dark,
            240,
          )}
          useResizeHandler
          style={{ width: "100%", height: 240 }}
          config={config}
        />
      </Section>

      {e.weather_test && (
        <Section
          id="test"
          title="Does weather improve the case forecast?"
          description="The forecast was tested with and without past weather. The figures show how much smaller its error is than that of the “no change” rule."
        >
          <div className="w-fit max-w-full overflow-x-auto rounded-lg border border-hair">
            <table className="data-table tabular-nums" data-testid="weather-test">
              <thead>
                <tr>
                  <th>Weeks ahead</th>
                  <th className="text-right">Without weather</th>
                  <th className="text-right">With weather</th>
                </tr>
              </thead>
              <tbody>
                {(["1-4", "5-8", "9-12"] as const).map((g) => (
                  <tr key={g}>
                    <td>{g.replace("-", "–")}</td>
                    <td className="text-right">{Math.round(e.weather_test![g].seasonal_growth * 100)}%</td>
                    <td className="text-right">{Math.round(e.weather_test![g].with_weather * 100)}%</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          <p className="max-w-3xl text-[13px] leading-relaxed text-ink-soft">
            On the earlier weeks that were used to choose the model, weather gave no gain over the three provinces
            together, so the case forecast does not use it. The time of year already carries the usual weather
            pattern. In Khyber Pakhtunkhwa weather did help at 1–4 weeks, which is worth testing again when more
            seasons are available. From 7 weeks ahead the two are the same, because the weather that would matter
            has not happened yet.
          </p>
        </Section>
      )}
    </div>
  );
}
