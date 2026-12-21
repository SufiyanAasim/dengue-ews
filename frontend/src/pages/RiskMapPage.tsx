import { Link } from "react-router-dom";
import { api } from "../api/client";
import { HistoricalNotice, Section } from "../components/Provenance";
import { ErrorState, LoadingState } from "../components/StateViews";
import { useApiQuery } from "../hooks/useApi";
import { useDataStatus } from "../hooks/useDataStatus";
import { asRiskLevel, formatWeek, observedRows } from "../lib/situation";
import { RISK_STYLE } from "./OverviewPage";

interface AreaRow {
  area: string;
  level: string;
  data: string;
  covered: boolean;
}

/** Areas inside the national total that the system does not model separately. */
const NOT_MODELLED: AreaRow[] = [
  {
    area: "Sindh",
    level: "Province",
    data: "Public weekly series (2020–2022) spans fewer than 3 outbreak seasons: too short to fit or test a forecast.",
    covered: false,
  },
  {
    area: "Karachi",
    level: "City",
    data: "Public weekly series (2021–2022) spans fewer than 3 outbreak seasons. Karachi weather is used as the national weather input.",
    covered: false,
  },
  { area: "Punjab", level: "Province", data: "No separate weekly series in this system.", covered: false },
  { area: "Khyber Pakhtunkhwa", level: "Province", data: "No separate weekly series in this system.", covered: false },
  { area: "Balochistan", level: "Province", data: "No separate weekly series in this system.", covered: false },
  { area: "Islamabad Capital Territory", level: "Territory", data: "No separate weekly series in this system.", covered: false },
  { area: "Gilgit-Baltistan", level: "Territory", data: "No separate weekly series in this system.", covered: false },
  { area: "Azad Jammu and Kashmir", level: "Territory", data: "No separate weekly series in this system.", covered: false },
];

export function RiskMapPage() {
  const regions = useApiQuery(() => api.getRegions(), []);
  const risk = useApiQuery(() => api.getCurrentRisk(), []);
  const cases = useApiQuery(() => api.getCases(), []);
  const { status } = useDataStatus();

  if (regions.loading || risk.loading || cases.loading) return <LoadingState label="Loading coverage…" />;
  for (const q of [regions, risk, cases]) if (q.error) return <ErrorState error={q.error} onRetry={q.reload} />;

  const region = regions.data?.[0];
  const obs = observedRows(cases.data ?? []);
  const level = risk.data ? asRiskLevel(risk.data.risk_level) : null;
  const style = level ? RISK_STYLE[level] : null;

  return (
    <div className="space-y-8">
      <header>
        <h1 className="text-[1.5rem] font-semibold tracking-tight text-ink">Risk Map</h1>
        <p className="mt-1 max-w-3xl text-[13px] leading-relaxed text-ink-soft">
          Which areas the system can forecast and warn for, and which it cannot.
        </p>
      </header>

      <HistoricalNotice status={status} />

      <div className="callout text-[13.5px] leading-relaxed" data-testid="coverage-notice">
        <strong>This system covers one area: {region?.name ?? "Pakistan (national)"}.</strong> Its forecast and
        warning describe national weekly totals. No province, city or neighbourhood risk is shown, because the
        public weekly data for those areas is too short to build or test a forecast. A map shaded by area would
        suggest local detail the data does not have, so none is drawn.
      </div>

      <Section id="coverage" title="Coverage by area">
        <div className="overflow-x-auto rounded-lg border border-hair">
          <table className="data-table" data-testid="coverage-table">
            <thead>
              <tr>
                <th>Area</th>
                <th>Level</th>
                <th>Weekly case data</th>
                <th>Forecast and warning</th>
              </tr>
            </thead>
            <tbody>
              <tr>
                <td className="font-semibold text-ink">{region?.name ?? "Pakistan (National)"}</td>
                <td>Country</td>
                <td>
                  {obs.length > 0
                    ? `${obs.length} reported weeks, ${formatWeek(obs[0].week)} – ${formatWeek(obs[obs.length - 1].week)} (OpenDengue V1.4)`
                    : "—"}
                </td>
                <td>
                  {level && style ? (
                    <span className="rounded px-2 py-0.5 text-[12px] font-semibold" style={{ color: style.color, background: style.bg }}>
                      {level}
                    </span>
                  ) : (
                    "—"
                  )}{" "}
                  <Link to="/warnings" className="ml-1 text-telemetry hover:underline">
                    details
                  </Link>
                </td>
              </tr>
              {NOT_MODELLED.map((r) => (
                <tr key={r.area}>
                  <td className="text-ink">{r.area}</td>
                  <td>{r.level}</td>
                  <td className="text-ink-soft">{r.data}</td>
                  <td className="text-ink-muted">Not available</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
        <p className="text-[12.5px] text-ink-soft">
          Cases from every province are part of the national total, so a national rise can come from any of them.
        </p>
      </Section>

      <Section id="weather-input" title="Weather input">
        <p className="max-w-3xl text-[13.5px] leading-relaxed text-ink">
          {region?.weather_proxy ??
            "Karachi daily weather (NASA POWER, 24.86 N 67.01 E) is used for the whole country."}
        </p>
      </Section>

      <Section id="what-needed" title="What a real risk map would need">
        <ul className="list-disc space-y-1.5 pl-5 text-[13.5px] leading-relaxed text-ink">
          <li>Weekly confirmed cases for each area, covering at least three outbreak seasons.</li>
          <li>Local weather for each area instead of one city's weather.</li>
          <li>A forecast fitted and back-tested per area, the same way the national one is.</li>
        </ul>
        <details className="rounded-lg border border-hair px-4 py-3 text-[12.5px]">
          <summary className="cursor-pointer font-semibold text-ink">Full data-limitation statement (D1)</summary>
          <p className="mt-2 leading-relaxed text-ink-soft">{region?.limitation_statement}</p>
        </details>
      </Section>
    </div>
  );
}
