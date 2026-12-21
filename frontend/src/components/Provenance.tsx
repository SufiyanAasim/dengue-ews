import type { ReactNode } from "react";
import { Link } from "react-router-dom";
import { formatWeek, type DataFreshness, type Reliability } from "../lib/situation";

export const WEATHER_ASSUMPTION: Record<string, string> = {
  climatology: "10-year average weather for each future week (not a weather forecast)",
  persistence: "the start week's weather repeated for every future week",
  observed: "the weather that actually happened (hindcast: not known at the start week)",
};

/** A heading and short text block, the page's basic unit instead of a bordered card. */
export function Section({
  title,
  description,
  actions,
  children,
  id,
}: {
  title: string;
  description?: ReactNode;
  actions?: ReactNode;
  children?: ReactNode;
  id?: string;
}) {
  return (
    <section aria-labelledby={id} className="space-y-3">
      <div className="flex flex-wrap items-end justify-between gap-2">
        <div className="min-w-0">
          <h2 id={id} className="text-[15px] font-semibold text-ink">
            {title}
          </h2>
          {description && <p className="mt-0.5 max-w-3xl text-[13px] leading-relaxed text-ink-soft">{description}</p>}
        </div>
        {actions}
      </div>
      {children}
    </section>
  );
}

/** Notice shown wherever the data could be mistaken for current surveillance. */
export function HistoricalNotice({ status }: { status: DataFreshness | null }) {
  if (!status?.historical) return null;
  return (
    <div className="callout callout-warning text-[13px]" data-testid="historical-notice">
      <strong>Historical demonstration mode.</strong> The latest data in this system is the week of{" "}
      {formatWeek(status.latestWeek)}, {status.ageText} ago. Everything below shows what the system reported at
      that point; it is not current surveillance and should not be used for present-day decisions.
    </div>
  );
}

function Row({ k, children }: { k: string; children: ReactNode }) {
  return (
    <div className="grid grid-cols-[minmax(8.5rem,11rem)_1fr] gap-3 border-b border-hair py-2 last:border-b-0">
      <dt className="text-ink-muted">{k}</dt>
      <dd className="text-ink">{children}</dd>
    </div>
  );
}

/** Where a prediction comes from and how far to trust it. */
export function PredictionProvenance({
  regionName,
  latestWeek,
  origin,
  horizon,
  weatherMode,
  reliability,
  runId,
}: {
  regionName: string;
  latestWeek: string | null;
  origin: string;
  horizon: number;
  weatherMode: string | null;
  reliability: Reliability | null;
  runId?: string;
}) {
  return (
    <dl className="text-[12.5px]" data-testid="prediction-provenance">
      <Row k="Area">{regionName}, weekly confirmed cases (national totals)</Row>
      <Row k="Case data">
        OpenDengue V1.4, reported weeks up to {latestWeek ? formatWeek(latestWeek) : "—"}
      </Row>
      <Row k="Forecast made from">
        data up to the week of {formatWeek(origin)}
        {runId && <span className="text-ink-muted"> · stored run {runId}</span>}
      </Row>
      <Row k="Forecast period">{horizon} weeks after that week</Row>
      <Row k="Model">
        Temperature-driven host–vector model (human SIR, mosquito SI), fitted to the last 8 reported weeks.{" "}
        <Link to="/methodology/models" className="text-telemetry underline-offset-2 hover:underline">
          How it works
        </Link>
      </Row>
      <Row k="Weather">
        Karachi daily weather (NASA POWER) as a stand-in for the whole country; future weeks use{" "}
        {weatherMode ? (WEATHER_ASSUMPTION[weatherMode] ?? weatherMode) : "—"}.
      </Row>
      <Row k="Validation">
        {reliability ? (
          <>
            {reliability.label}, from {reliability.nOrigins ?? "—"} past forecasts checked against what happened.
            {reliability.holdoutBeatsPersistence === false &&
              " On seasons the model was not fitted to, it does not beat the simple rule “next week = this week”."}{" "}
            <Link to="/methodology/backtesting" className="text-telemetry underline-offset-2 hover:underline">
              Details
            </Link>
          </>
        ) : (
          "Back-test results not available."
        )}
      </Row>
      <Row k="Uncertainty">
        The shaded range is the spread of past forecast errors at the same distance ahead (10th–90th percentile),
        not a probability interval.
      </Row>
    </dl>
  );
}
