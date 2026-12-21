import { useState } from "react";
import type { Data, Layout } from "plotly.js";
import type { CaseRow } from "../api/client";
import { useMediaQuery } from "../hooks/useMediaQuery";
import { Plot, chartColors, themedLayout } from "./PlotlyChart";

export interface PredictedPoint {
  week: string;
  cases: number;
  lower: number | null;
  upper: number | null;
}

type RangeKey = "26" | "52" | "all";

const RANGE_LABEL: Record<RangeKey, string> = { "26": "6 months", "52": "1 year", all: "All" };

/**
 * Reported cases up to the forecast start and predicted cases after it, on one time axis.
 * Observed values are a solid grey line; predictions are a dashed coloured line inside a shaded
 * "predicted" zone, so the two can never be mistaken for each other.
 */
export function ForecastChart({
  cases,
  predicted,
  origin,
  dark,
  capacity,
  capacityLabel = "Planning capacity",
  actualAfter = true,
  defaultRange = "26",
  showRange = true,
  height,
  predictedLabel = "Predicted cases",
}: {
  cases: CaseRow[];
  predicted: PredictedPoint[];
  origin: string;
  dark: boolean;
  capacity?: number;
  capacityLabel?: string;
  /** Also plot reported weeks after the start week (only exists for past start weeks). */
  actualAfter?: boolean;
  defaultRange?: RangeKey;
  showRange?: boolean;
  height?: number;
  predictedLabel?: string;
}) {
  const c = chartColors(dark);
  const isPhone = useMediaQuery("(max-width: 639px)");
  const h = height ?? (isPhone ? 300 : 380);
  const [range, setRange] = useState<RangeKey>(defaultRange);

  const observed = cases
    .filter((r) => r.reported_cases !== null && r.week_start <= origin)
    .sort((a, b) => a.week_start.localeCompare(b.week_start));
  // The window is in calendar weeks back from the start week, so gaps in reporting do not stretch it.
  const since =
    range === "all"
      ? ""
      : new Date(Date.parse(`${origin}T00:00:00Z`) - Number(range) * 7 * 86_400_000).toISOString().slice(0, 10);
  const shown = observed.filter((r) => r.week_start > since);
  const predWeeks = new Set(predicted.map((p) => p.week));
  const after = actualAfter
    ? cases.filter((r) => r.reported_cases !== null && predWeeks.has(r.week_start))
    : [];
  const hasBand = predicted.some((p) => p.lower !== null && p.upper !== null);
  const lastWeek = predicted[predicted.length - 1]?.week ?? origin;
  const anchor = observed.find((r) => r.week_start === origin);

  const data: Data[] = [];
  if (hasBand) {
    data.push({
      x: [...predicted.map((p) => p.week), ...[...predicted].reverse().map((p) => p.week)],
      y: [...predicted.map((p) => p.upper ?? p.cases), ...[...predicted].reverse().map((p) => p.lower ?? p.cases)],
      type: "scatter",
      mode: "lines",
      fill: "toself",
      fillcolor: c.telemetryFill,
      line: { width: 0 },
      hoverinfo: "skip",
      name: "Range of past forecast errors",
    });
  }
  data.push({
    x: shown.map((r) => r.week_start),
    y: shown.map((r) => r.reported_cases),
    type: "scatter",
    mode: "lines",
    line: { color: c.reported, width: 2 },
    name: "Reported cases",
    hovertemplate: "%{y:,.0f} reported<extra></extra>",
  });
  // The dashed prediction starts at the last reported week so the two lines join.
  const predX = [...(anchor ? [anchor.week_start] : []), ...predicted.map((p) => p.week)];
  const predY = [...(anchor ? [anchor.reported_cases] : []), ...predicted.map((p) => p.cases)];
  data.push({
    x: predX,
    y: predY,
    type: "scatter",
    mode: "lines+markers",
    line: { color: c.telemetry, width: 2.4, dash: "dash" },
    marker: { size: 5, color: c.telemetry },
    name: predictedLabel,
    hovertemplate: "%{y:,.0f} predicted<extra></extra>",
  });
  if (after.length > 0) {
    data.push({
      x: after.map((r) => r.week_start),
      y: after.map((r) => r.reported_cases),
      type: "scatter",
      mode: "markers",
      marker: { color: c.warning, size: 7, symbol: "diamond" },
      name: "Reported later (what happened)",
      hovertemplate: "%{y:,.0f} reported later<extra></extra>",
    });
  }

  const layout: Partial<Layout> = themedLayout(
    {
      margin: { l: 52, r: 12, t: 36, b: 40 },
      hovermode: "x unified",
      showlegend: true,
      legend: { orientation: "h", x: 0, y: 1.12, font: { size: 11 } },
      xaxis: { type: "date", tickformat: "%b %Y" },
      yaxis: { rangemode: "tozero", title: { text: "Cases per week", font: { size: 11 } }, fixedrange: true },
      shapes: [
        {
          type: "rect",
          xref: "x",
          yref: "paper",
          x0: origin,
          x1: lastWeek,
          y0: 0,
          y1: 1,
          fillcolor: dark ? "rgba(148,163,184,0.06)" : "rgba(15,23,42,0.035)",
          line: { width: 0 },
          layer: "below",
        },
        {
          type: "line",
          xref: "x",
          yref: "paper",
          x0: origin,
          x1: origin,
          y0: 0,
          y1: 1,
          line: { color: c.muted, width: 1, dash: "dot" },
        },
        ...(capacity !== undefined
          ? [
              {
                type: "line" as const,
                xref: "paper" as const,
                x0: 0,
                x1: 1,
                y0: capacity,
                y1: capacity,
                line: { color: c.critical, width: 1, dash: "dot" as const },
              },
            ]
          : []),
      ],
      annotations: [
        {
          xref: "x",
          yref: "paper",
          x: origin,
          y: 1,
          xanchor: "right",
          yanchor: "top",
          text: "Reported ",
          showarrow: false,
          font: { size: 11, color: c.soft },
        },
        {
          xref: "x",
          yref: "paper",
          x: origin,
          y: 1,
          xanchor: "left",
          yanchor: "top",
          text: " Predicted",
          showarrow: false,
          font: { size: 11, color: c.telemetry },
        },
        ...(capacity !== undefined
          ? [
              {
                xref: "paper" as const,
                x: 0.005,
                y: capacity,
                xanchor: "left" as const,
                yanchor: "bottom" as const,
                text: `${capacityLabel}: ${Math.round(capacity).toLocaleString("en-US")} cases/week`,
                showarrow: false,
                font: { size: 10.5, color: c.critical },
              },
            ]
          : []),
      ],
    },
    dark,
    h,
  );

  return (
    <div>
      {showRange && (
        <div className="mb-1 flex justify-end">
          <div role="radiogroup" aria-label="Time window" className="inline-flex rounded-md border border-hair-strong p-0.5">
            {(Object.keys(RANGE_LABEL) as RangeKey[]).map((k) => (
              <button
                key={k}
                type="button"
                role="radio"
                aria-checked={range === k}
                onClick={() => setRange(k)}
                className={`rounded px-2.5 py-0.5 text-[11.5px] font-medium ${
                  range === k ? "bg-[var(--telemetry-soft-bg)] text-ink" : "text-ink-muted hover:text-ink"
                }`}
              >
                {RANGE_LABEL[k]}
              </button>
            ))}
          </div>
        </div>
      )}
      <Plot
        data={data}
        layout={layout}
        useResizeHandler
        style={{ width: "100%", height: h }}
        config={{ responsive: true, displaylogo: false, displayModeBar: false }}
      />
    </div>
  );
}
