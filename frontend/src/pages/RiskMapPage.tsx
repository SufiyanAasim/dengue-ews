import { useState } from "react";
import { Link } from "react-router-dom";
import { api, type RegionCode } from "../api/client";
import { DistrictMap, ProvinceMap, type AreaFill } from "../components/PakistanMap";
import { Section } from "../components/Provenance";
import { BulletinNotice, LevelTag, RegionTabs, TrialNote, WarningTag } from "../components/Regional";
import { EmptyState, ErrorState, LoadingState } from "../components/StateViews";
import { useApiQuery } from "../hooks/useApi";
import { LEVELS, LEVEL_COLOR, forecastSentence, nowSentence, referenceSentences } from "../lib/regional";
import { formatCases, formatWeek } from "../lib/situation";

const DISTRICT_REGIONS: Array<{ code: RegionCode; name: string }> = [
  { code: "kp", name: "Khyber Pakhtunkhwa" },
  { code: "sindh", name: "Sindh" },
];

/** Shades of one colour for case counts; limits are rounded parts of the largest district. */
function districtFills(rows: Array<{ shape: string; cases: number | null }>): { fills: Record<string, AreaFill>; steps: number[] } {
  const total = new Map<string, number>();
  for (const r of rows) if (r.cases !== null) total.set(r.shape, (total.get(r.shape) ?? 0) + r.cases);
  const max = Math.max(1, ...total.values());
  const steps = [...new Set([0.05, 0.2, 0.5].map((f) => Math.max(1, Math.round(max * f))))];
  const fills: Record<string, AreaFill> = {};
  for (const [shape, cases] of total) {
    const k = cases === 0 ? 0 : 1 + steps.filter((s) => cases >= s).length;
    fills[shape] = {
      fill: cases === 0 ? "var(--positive-solid)" : "var(--critical-solid)",
      opacity: [0.15, 0.15, 0.35, 0.6, 0.95][k],
      label: `${formatCases(cases)} suspected cases`,
    };
  }
  return { fills, steps };
}

export function RiskMapPage() {
  const outlook = useApiQuery(() => api.getOutlook(), []);
  const [selected, setSelected] = useState<string>("kp");
  const [area, setArea] = useState<RegionCode>("kp");
  const [week, setWeek] = useState<string | undefined>(undefined);
  const districts = useApiQuery(() => api.getDistricts(area, week), [area, week]);

  if (outlook.loading) return <LoadingState label="Loading the map…" />;
  if (outlook.error) return <ErrorState error={outlook.error} onRetry={outlook.reload} />;
  if (!outlook.data) return <EmptyState message="No regional data loaded yet." />;
  const data = outlook.data;

  const fills: Record<string, AreaFill> = Object.fromEntries([
    ...data.regions.map((r) => [
      r.region,
      { fill: LEVEL_COLOR[r.current_level], label: `${r.current_level}, ${formatCases(r.current_cases)} suspected cases` },
    ]),
    ...data.reference.map((r) => [
      r.region,
      { fill: "var(--text-muted)", opacity: 0.3, label: "no level; most weeks are not reported" },
    ]),
  ]);
  const region = data.regions.find((r) => r.region === selected);
  const other = data.reference.find((r) => r.region === selected);
  const d = districts.data;
  const shaded = d ? districtFills(d.districts) : null;

  return (
    <div className="space-y-8">
      <header>
        <h1 className="text-[1.5rem] font-semibold tracking-tight text-ink">Risk Map</h1>
        <p className="mt-1 max-w-3xl text-[13px] leading-relaxed text-ink-soft">
          Level of each province in the latest reported week, and the districts behind it where NIH publishes them.
        </p>
      </header>

      <BulletinNotice outlook={data} />

      <section aria-label="Provinces" className="grid items-start gap-6 lg:grid-cols-[1.3fr_1fr]">
        <div className="rounded-lg border border-hair p-3" data-testid="province-map">
          <ProvinceMap fills={fills} selected={selected} onSelect={setSelected} />
          <ul className="flex flex-wrap gap-x-4 gap-y-1 px-1 pt-2 text-[12px] text-ink-soft">
            {LEVELS.map((l) => (
              <li key={l}>
                <LevelTag level={l} />
              </li>
            ))}
            <li>Grey: no level available</li>
          </ul>
        </div>
        <div className="space-y-3" data-testid="map-detail" aria-live="polite">
          {region && (
            <>
              <h2 className="text-[17px] font-semibold text-ink">{region.name}</h2>
              <div className="flex flex-wrap gap-4 text-[13px]">
                <span>
                  Now: <LevelTag level={region.current_level} />
                </span>
                <span>
                  Next 4 weeks: <WarningTag state={region.warning} />
                </span>
              </div>
              <p className="text-[13.5px] leading-relaxed text-ink">{nowSentence(region)}</p>
              <p className="text-[13.5px] leading-relaxed text-ink">{forecastSentence(region)}</p>
              {region.basis === "trial" && <TrialNote name={region.name} />}
              <Link to={`/predictions?region=${region.region}`} className="text-[13px] text-telemetry underline-offset-2 hover:underline">
                Forecast for {region.name}
              </Link>
            </>
          )}
          {other && (
            <>
              <h2 className="text-[17px] font-semibold text-ink">{other.name}</h2>
              {referenceSentences(other).map((s) => (
                <p key={s} className="text-[13.5px] leading-relaxed text-ink">
                  {s}
                </p>
              ))}
              <Link to={`/predictions?region=${other.region}`} className="text-[13px] text-telemetry underline-offset-2 hover:underline">
                Same weeks in the last reported season
              </Link>
            </>
          )}
          <p className="text-[12.5px] text-ink-soft">
            Levels compare a province with its own past, so a small province can be High with fewer cases than a large
            one that is Normal.
          </p>
        </div>
      </section>

      <Section
        id="districts"
        title="Reported cases by district"
        description="Observed counts, not forecasts. NIH lists dengue by district only in weeks when it is among a province's most reported diseases."
        actions={
          <RegionTabs
            value={area}
            onChange={(c) => {
              setWeek(undefined);
              setArea(c);
            }}
            options={DISTRICT_REGIONS}
          />
        }
      >
        {districts.error ? (
          <ErrorState error={districts.error} onRetry={districts.reload} />
        ) : !d || !shaded || districts.loading ? (
          <LoadingState label="Loading districts…" />
        ) : (
          <>
            <label className="block w-56 space-y-1 text-xs">
              <span className="font-medium text-ink-soft">Week ({d.weeks.length} available)</span>
              <select
                aria-label="District week"
                value={d.week ?? ""}
                onChange={(e) => setWeek(e.target.value)}
                className="field w-full text-xs focus-visible:outline-none"
              >
                {[...d.weeks].reverse().map((w) => (
                  <option key={w} value={w}>
                    {formatWeek(w)}
                  </option>
                ))}
              </select>
            </label>
            <div className="grid items-start gap-6 lg:grid-cols-[1.3fr_1fr]">
              <div className="rounded-lg border border-hair p-3">
                <DistrictMap region={area} fills={shaded.fills} />
                <p className="pt-2 text-[12px] text-ink-soft">
                  Darker red: more cases (steps at {shaded.steps.map(formatCases).join(", ")}). Pale green: none reported.
                  Grey: not listed.
                </p>
              </div>
              <div className="max-h-[460px] overflow-auto rounded-lg border border-hair">
                <table className="data-table tabular-nums" data-testid="district-table">
                  <thead>
                    <tr>
                      <th>District</th>
                      <th className="text-right">Suspected cases</th>
                    </tr>
                  </thead>
                  <tbody>
                    {d.districts.map((x) => (
                      <tr key={x.name}>
                        <td>{x.name}</td>
                        <td className="text-right">{x.cases === null ? "not reported" : formatCases(x.cases)}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </div>
            {area === "sindh" && (
              <p className="callout max-w-4xl text-[13px] leading-relaxed" data-testid="karachi-note">
                <strong>Karachi:</strong>{" "}
                {d.karachi && `${formatCases(d.karachi.cases)} suspected cases in the listed districts this week. `}
                Only {d.weeks.length} weeks have district figures for Sindh, far too few to fit or test a Karachi
                forecast, so none is shown and nothing is estimated from the provincial total.
              </p>
            )}
          </>
        )}
      </Section>

      <p className="text-[12px] text-ink-muted">
        Boundaries: OCHA HDX (cod-ab-pak, CC BY-IGO), simplified for display. They do not express a position on any
        border.
      </p>
    </div>
  );
}
