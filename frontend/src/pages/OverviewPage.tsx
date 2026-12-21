import { useCallback, useEffect, useMemo, useRef, useState, type ReactNode } from "react";
import type { Data, Layout, PlotHoverEvent, PlotRelayoutEvent } from "plotly.js";
import { Check, ChevronDown, ChevronUp, Copy, LineChart, RotateCcw, Table2, Thermometer } from "lucide-react";
import { api, type CaseRow, type LatestForecastResponse, type WeatherRow } from "../api/client";
import { KatexBlock } from "../components/KatexBlock";
import { GrowthGauge, MiniBars, SkillMeter, Sparkline } from "../components/MicroViz";
import { ChartCard, Plot, chartColors, themedLayout } from "../components/PlotlyChart";
import { Popover } from "../components/Popover";
import { PageHeader, StatCard, fmtInt, fmtPct, fmtSigned } from "../components/StatCard";
import { EmptyState, ErrorState, LoadingState, RiskBadge } from "../components/StateViews";
import { TopbarSlot } from "../components/TopbarSlot";
import { isTypingTarget } from "../components/nav";
import { useApiQuery } from "../hooks/useApi";
import { useMediaQuery } from "../hooks/useMediaQuery";

const RISK_TONE: Record<string, "default" | "good" | "warn" | "bad"> = {
  Low: "good",
  Moderate: "warn",
  High: "warn",
  Critical: "bad",
};

const RISK_COLOR: Record<string, string> = {
  Low: "var(--positive-solid)",
  Moderate: "var(--warning-solid)",
  High: "var(--warning-solid)",
  Critical: "var(--critical-solid)",
};

/** Calibration window of the stored forecast (see model/calibration.py). */
const FIT_WINDOW_WEEKS = 8;

const ODE_TEX = String.raw`\begin{aligned}
\tfrac{ds}{dt} &= -\beta_h(t)\,s\,y \\
\tfrac{di}{dt} &= \beta_h(t)\,s\,y-\gamma\,i \\
\tfrac{dr}{dt} &= \gamma\,i \\
\tfrac{dy}{dt} &= \beta_v(t)\,(1-y)\,i-\mu(t)\,y
\end{aligned}`;

const CITATION =
  "Clarke J. et al. OpenDengue: data from the OpenDengue database, Version 1.4 (CC BY 4.0); " +
  "NASA Langley Research Center POWER Project, daily weather for 24.86 N, 67.01 E; " +
  "Mordecai E. A. et al. (2017), PLOS Neglected Tropical Diseases, doi:10.1371/journal.pntd.0005568.";

type SeriesKey = "reported" | "forecast" | "band" | "capacity";
type ViewMode = "series" | "table" | "weather";
type RangeKey = "26" | "52" | "all";

const SERIES: { key: SeriesKey; label: string; pill: string; swatch: string }[] = [
  { key: "reported", label: "Reported cases", pill: "", swatch: "var(--text-secondary)" },
  { key: "forecast", label: "Forecast", pill: "pill-telemetry", swatch: "var(--telemetry-bright)" },
  { key: "band", label: "Back-test error range", pill: "pill-telemetry", swatch: "var(--telemetry-soft-bg)" },
  { key: "capacity", label: "Capacity", pill: "pill-critical", swatch: "var(--critical-solid)" },
];

/** ISO-8601 week number of a YYYY-MM-DD Monday. */
function isoWeek(iso: string): number {
  const d = new Date(`${iso}T00:00:00Z`);
  const day = d.getUTCDay() || 7;
  d.setUTCDate(d.getUTCDate() + 4 - day);
  const yearStart = new Date(Date.UTC(d.getUTCFullYear(), 0, 1));
  return Math.ceil(((d.getTime() - yearStart.getTime()) / 86400000 + 1) / 7);
}

const shortDate = (iso: string) =>
  new Date(`${iso}T00:00:00Z`).toLocaleDateString("en-GB", {
    day: "2-digit",
    month: "short",
    timeZone: "UTC",
  });

function Segmented<T extends string>({
  value,
  onChange,
  options,
  label,
}: {
  value: T;
  onChange: (v: T) => void;
  options: { value: T; label: string; icon?: ReactNode }[];
  label: string;
}) {
  return (
    <div
      role="radiogroup"
      aria-label={label}
      className="inline-flex rounded-lg border border-hair-strong bg-well p-0.5"
    >
      {options.map((o) => (
        <button
          key={o.value}
          type="button"
          role="radio"
          aria-checked={value === o.value}
          onClick={() => onChange(o.value)}
          className={`inline-flex items-center gap-1.5 rounded-md px-2.5 py-1 text-[11.5px] font-semibold transition-colors duration-150 ${
            value === o.value
              ? "bg-[var(--glass-tier-1-bg-hover)] text-ink shadow-[var(--glass-tier-1-specular)] ring-1 ring-[var(--telemetry-border)]"
              : "text-ink-muted hover:text-ink"
          }`}
        >
          {o.icon}
          {o.label}
        </button>
      ))}
    </div>
  );
}

function Chip({ k, v, title }: { k: string; v: ReactNode; title?: string }) {
  return (
    <span className="pill !gap-1.5 !py-1" title={title}>
      <span className="text-ink-muted">{k}</span>
      <span className="font-mono text-ink">{v}</span>
    </span>
  );
}

interface Row {
  week: string;
  reported: number | null;
  forecast: number | null;
  lower: number | null;
  upper: number | null;
  risk: string | null;
}

function buildRows(cases: CaseRow[], fc: LatestForecastResponse): Row[] {
  const rows = new Map<string, Row>();
  for (const c of cases)
    rows.set(c.week_start, {
      week: c.week_start,
      reported: c.reported_cases,
      forecast: null,
      lower: null,
      upper: null,
      risk: null,
    });
  for (const f of fc.forecasts) {
    const r = rows.get(f.week_start) ?? {
      week: f.week_start,
      reported: null,
      forecast: null,
      lower: null,
      upper: null,
      risk: null,
    };
    rows.set(f.week_start, {
      ...r,
      forecast: f.predicted_cases,
      lower: f.lower,
      upper: f.upper,
      risk: f.risk_level,
    });
  }
  return [...rows.values()].sort((a, b) => a.week.localeCompare(b.week));
}

function TimeSeriesChart({
  rows,
  fc,
  capacity,
  dark,
  visible,
  setVisible,
  range,
  setRange,
  observedCount,
}: {
  rows: Row[];
  fc: LatestForecastResponse;
  capacity: number;
  dark: boolean;
  visible: Record<SeriesKey, boolean>;
  setVisible: (k: SeriesKey) => void;
  range: RangeKey;
  setRange: (r: RangeKey) => void;
  observedCount: number;
}) {
  const c = chartColors(dark);
  const [focus, setFocus] = useState<SeriesKey | null>(null);
  const [zoomed, setZoomed] = useState(false);
  const [revision, setRevision] = useState(0);
  const [tip, setTip] = useState<{ x: number; y: number; week: string } | null>(null);
  const box = useRef<HTMLDivElement>(null);
  const isPhone = useMediaQuery("(max-width: 639px)");
  const height = isPhone ? 300 : 400;

  const byWeek = useMemo(() => new Map(rows.map((r, i) => [r.week, { r, prev: rows[i - 1] }])), [rows]);
  const fcRows = rows.filter((r) => r.forecast !== null);
  const obsRows = rows.filter((r) => r.forecast === null || r.reported !== null);
  const span = range === "all" ? obsRows.length : Number(range);
  const shownObs = obsRows.slice(-span);
  const hasBand = fcRows.some((r) => r.lower !== null && r.upper !== null);
  const op = (k: SeriesKey) => (focus === null || focus === k ? 1 : 0.18);

  const data: Data[] = [];
  if (hasBand && visible.band) {
    const xs = fcRows.map((r) => r.week);
    data.push(
      {
        x: [...xs, ...[...xs].reverse()],
        y: [
          ...fcRows.map((r) => r.upper ?? r.forecast),
          ...fcRows.map((r) => r.lower ?? r.forecast).reverse(),
        ],
        type: "scatter",
        fill: "toself",
        fillcolor: c.telemetryFill,
        line: { width: 0 },
        hoverinfo: "skip",
        opacity: op("band"),
        showlegend: false,
        name: "Back-test error range",
      },
      {
        x: xs,
        y: fcRows.map((r) => r.upper),
        type: "scatter",
        mode: "lines",
        line: { color: c.telemetry, width: 1, dash: "dash" },
        opacity: 0.55 * op("band"),
        hoverinfo: "none",
        showlegend: false,
      },
      {
        x: xs,
        y: fcRows.map((r) => r.lower),
        type: "scatter",
        mode: "lines",
        line: { color: c.telemetry, width: 1, dash: "dash" },
        opacity: 0.55 * op("band"),
        hoverinfo: "none",
        showlegend: false,
      },
    );
  }
  if (visible.reported) {
    data.push({
      x: shownObs.map((r) => r.week),
      y: shownObs.map((r) => r.reported),
      type: "scatter",
      mode: "lines",
      fill: "tozeroy",
      // Plotly ≥ 2.29 supports a vertical gradient under the line.
      ...({
        fillgradient: {
          type: "vertical",
          colorscale: [
            [0, "rgba(100,116,139,0)"],
            [1, dark ? "rgba(203,213,225,0.22)" : "rgba(71,85,105,0.2)"],
          ],
        },
      } as object),
      line: { color: c.reported, width: 1.8, shape: "linear" },
      opacity: op("reported"),
      hoverinfo: "none",
      showlegend: false,
      name: "Reported cases",
    } as Data);
  }
  if (visible.forecast) {
    const x = fcRows.map((r) => r.week);
    const y = fcRows.map((r) => r.forecast);
    data.push(
      {
        x,
        y,
        type: "scatter",
        mode: "lines",
        line: { color: c.telemetry, width: 9, shape: "spline" },
        opacity: 0.16 * op("forecast"),
        hoverinfo: "none",
        showlegend: false,
      },
      {
        x,
        y,
        type: "scatter",
        mode: "lines+markers",
        line: { color: c.telemetry, width: 2.4, shape: "spline" },
        marker: { size: 5, color: c.telemetry, line: { width: 1.5, color: dark ? "#060911" : "#eef2f6" } },
        opacity: op("forecast"),
        hoverinfo: "none",
        showlegend: false,
        name: "Forecast",
      },
    );
  }
  // An invisible trace on every week so the crosshair and tooltip work across the whole axis.
  const allX = [
    ...shownObs.map((r) => r.week),
    ...fcRows.filter((r) => r.reported === null).map((r) => r.week),
  ];
  data.push({
    x: allX,
    y: allX.map(() => 0),
    type: "scatter",
    mode: "markers",
    marker: { opacity: 0 },
    hoverinfo: "none",
    showlegend: false,
  });

  const origin = fc.forecast_origin;
  const layout: Partial<Layout> = {
    ...themedLayout(
      {
        margin: { l: 52, r: 12, t: 12, b: 36 },
        hovermode: "x",
        dragmode: "zoom",
        uirevision: revision,
        showlegend: false,
        xaxis: { type: "date", tickformat: "%d %b\n%Y" },
        yaxis: { rangemode: "tozero", title: { text: "Cases / week", font: { size: 11 } }, fixedrange: true },
        shapes: [
          ...(origin
            ? [
                {
                  type: "line" as const,
                  xref: "x" as const,
                  yref: "paper" as const,
                  x0: origin,
                  x1: origin,
                  y0: 0,
                  y1: 1,
                  line: { color: c.muted, width: 1, dash: "dot" as const },
                },
              ]
            : []),
          ...(visible.capacity
            ? [
                {
                  type: "line" as const,
                  xref: "paper" as const,
                  x0: 0,
                  x1: 1,
                  y0: capacity,
                  y1: capacity,
                  line: { color: c.critical, width: 1.4, dash: "dash" as const },
                  opacity: op("capacity"),
                },
              ]
            : []),
        ],
        annotations: [
          ...(origin
            ? [
                {
                  xref: "x" as const,
                  yref: "paper" as const,
                  x: origin,
                  y: 1,
                  xanchor: "right" as const,
                  yanchor: "top" as const,
                  text: "FORECAST ORIGIN ",
                  showarrow: false,
                  font: { size: 9.5, color: c.muted, family: '"JetBrains Mono Variable", monospace' },
                },
              ]
            : []),
          ...(visible.capacity
            ? [
                {
                  xref: "paper" as const,
                  x: 0.995,
                  y: capacity,
                  xanchor: "right" as const,
                  yanchor: "bottom" as const,
                  yshift: 4,
                  text: `CAPACITY THRESHOLD · ${fmtInt(capacity)} / WK`,
                  showarrow: false,
                  bgcolor: c.labelBg,
                  bordercolor: c.critical,
                  borderwidth: 1,
                  borderpad: 4,
                  opacity: op("capacity"),
                  font: { size: 10, color: c.critical, family: '"JetBrains Mono Variable", monospace' },
                },
              ]
            : []),
        ],
      },
      dark,
      height,
    ),
  };

  const onHover = (e: PlotHoverEvent) => {
    const p = e.points[0];
    const host = box.current;
    if (!p || !host) return;
    const r = host.getBoundingClientRect();
    const ev = e.event as MouseEvent;
    setTip({ x: ev.clientX - r.left, y: ev.clientY - r.top, week: String(p.x).slice(0, 10) });
  };
  const onRelayout = (e: PlotRelayoutEvent) => {
    if (e["xaxis.autorange"]) setZoomed(false);
    else if (e["xaxis.range[0]"] !== undefined) setZoomed(true);
  };
  const resetZoom = () => {
    setZoomed(false);
    setRevision((v) => v + 1);
  };

  const t = tip ? byWeek.get(tip.week) : undefined;
  const tipValue = t?.r.reported ?? t?.r.forecast ?? null;
  const delta =
    t && t.r.reported !== null && t.prev?.reported != null && t.prev.reported > 0
      ? t.r.reported / t.prev.reported - 1
      : null;
  const width = box.current?.clientWidth ?? 800;

  return (
    <ChartCard
      eyebrow="Weekly confirmed cases · Pakistan (National)"
      title={`Last ${range === "all" ? observedCount : range} weeks and the stored ${fcRows.length}-week forecast`}
      actions={
        <>
          {zoomed && (
            <button type="button" className="btn pop-in" onClick={resetZoom}>
              <RotateCcw aria-hidden="true" className="h-3.5 w-3.5" /> Reset zoom
            </button>
          )}
          <Segmented<RangeKey>
            label="Time window"
            value={range}
            onChange={setRange}
            options={[
              { value: "26", label: "26 wk" },
              { value: "52", label: "52 wk" },
              { value: "all", label: "All" },
            ]}
          />
        </>
      }
    >
      <div className="mb-1 flex flex-wrap gap-1.5" role="group" aria-label="Chart series">
        {SERIES.map((s) => (
          <button
            key={s.key}
            type="button"
            aria-pressed={visible[s.key]}
            onClick={() => setVisible(s.key)}
            onPointerEnter={() => visible[s.key] && setFocus(s.key)}
            onPointerLeave={() => setFocus(null)}
            className={`pill ${visible[s.key] ? s.pill : "pill-off"} !py-0.5 text-[11px]`}
            disabled={s.key === "band" && !hasBand}
          >
            <span
              aria-hidden="true"
              className="h-2 w-3.5 rounded-sm"
              style={{
                background: s.swatch,
                border: s.key === "band" ? "1px dashed var(--telemetry-bright)" : undefined,
                height: s.key === "capacity" ? 2 : undefined,
              }}
            />
            {s.label}
          </button>
        ))}
      </div>
      <div ref={box} className="relative" onPointerLeave={() => setTip(null)}>
        <Plot
          data={data}
          layout={layout}
          useResizeHandler
          style={{ width: "100%", height }}
          config={{ responsive: true, displaylogo: false, displayModeBar: false, doubleClick: "autosize" }}
          onHover={onHover}
          onUnhover={() => setTip(null)}
          onRelayout={onRelayout}
        />
        {tip && t && (
          <div
            className="glass-2 pointer-events-none absolute z-20 w-56 px-3 py-2 text-[11.5px]"
            style={{
              left: Math.min(Math.max(tip.x + 14, 4), width - 232),
              top: Math.max(tip.y - 96, 4),
            }}
          >
            <div className="flex items-baseline justify-between">
              <span className="font-mono font-semibold text-ink">EW {isoWeek(tip.week)}</span>
              <span className="font-mono text-ink-muted">{tip.week}</span>
            </div>
            <div className="my-1.5 border-t border-hair" />
            {t.r.reported !== null && (
              <div className="flex justify-between">
                <span className="text-ink-soft">Reported</span>
                <span className="font-mono text-ink">
                  {fmtInt(t.r.reported)}
                  {delta !== null && (
                    <span className={delta >= 0 ? "text-warning" : "text-positive"}>
                      {" "}
                      {delta >= 0 ? "▲" : "▼"}
                      {Math.abs(Math.round(delta * 100))}%
                    </span>
                  )}
                </span>
              </div>
            )}
            {t.r.forecast !== null && (
              <div className="flex justify-between">
                <span className="text-ink-soft">Forecast</span>
                <span className="font-mono text-telemetry">{fmtInt(t.r.forecast)}</span>
              </div>
            )}
            {t.r.lower !== null && t.r.upper !== null && (
              <div className="flex justify-between">
                <span className="text-ink-soft">Error range</span>
                <span className="font-mono text-ink">
                  {fmtInt(t.r.lower)}–{fmtInt(t.r.upper)}
                </span>
              </div>
            )}
            {tipValue !== null && (
              <div className="flex justify-between">
                <span className="text-ink-soft">Of capacity</span>
                <span className={`font-mono ${tipValue >= capacity ? "text-critical" : "text-ink"}`}>
                  {Math.round((tipValue / capacity) * 100)}%
                </span>
              </div>
            )}
            {t.r.risk && (
              <div className="flex justify-between">
                <span className="text-ink-soft">Warning</span>
                <span className="font-mono" style={{ color: RISK_COLOR[t.r.risk] }}>
                  {t.r.risk}
                </span>
              </div>
            )}
          </div>
        )}
      </div>
      <p className="mt-1 px-0.5 text-[11px] text-ink-muted">
        Drag across the chart to zoom into a period; double-click or Reset zoom to go back. Keys{" "}
        <span className="kbd">1</span> <span className="kbd">2</span> <span className="kbd">3</span> switch
        the forecast, error range and capacity line.
      </p>
    </ChartCard>
  );
}

function ComparativeTable({ rows, capacity }: { rows: Row[]; capacity: number }) {
  const shown = [
    ...rows.filter((r) => r.forecast === null).slice(-12),
    ...rows.filter((r) => r.forecast !== null),
  ];
  const maxV = Math.max(capacity, ...shown.map((r) => r.upper ?? r.forecast ?? r.reported ?? 0));
  return (
    <ChartCard eyebrow="Comparative table" title="Last 12 reported weeks, then the stored forecast">
      <div className="max-h-[460px] overflow-auto rounded-lg border border-hair">
        <table className="data-table tabular-nums">
          <thead>
            <tr>
              <th>Week</th>
              <th>EW</th>
              <th className="text-right">Reported</th>
              <th className="text-right">Forecast</th>
              <th className="text-right">Error range</th>
              <th className="w-[28%]">Load vs capacity</th>
              <th>Warning</th>
            </tr>
          </thead>
          <tbody>
            {shown.map((r) => {
              const v = r.reported ?? r.forecast ?? 0;
              return (
                <tr key={r.week}>
                  <td className="font-mono">{r.week}</td>
                  <td className="font-mono text-ink-muted">{isoWeek(r.week)}</td>
                  <td className="text-right font-mono">{fmtInt(r.reported)}</td>
                  <td className="text-right font-mono text-telemetry">{fmtInt(r.forecast)}</td>
                  <td className="text-right font-mono text-ink-soft">
                    {r.lower !== null && r.upper !== null ? `${fmtInt(r.lower)}–${fmtInt(r.upper)}` : "—"}
                  </td>
                  <td>
                    <div className="flex items-center gap-2">
                      <div className="relative h-1.5 flex-1 overflow-hidden rounded-full bg-well">
                        <span
                          className="absolute inset-y-0 left-0 rounded-full"
                          style={{
                            width: `${(v / maxV) * 100}%`,
                            background: r.forecast !== null ? "var(--telemetry-solid)" : "var(--text-muted)",
                          }}
                        />
                        <span
                          aria-hidden="true"
                          className="absolute inset-y-0 w-px bg-[var(--critical-solid)]"
                          style={{ left: `${(capacity / maxV) * 100}%` }}
                        />
                      </div>
                      <span className="w-9 text-right font-mono text-[10.5px] text-ink-muted">
                        {Math.round((v / capacity) * 100)}%
                      </span>
                    </div>
                  </td>
                  <td>
                    {r.risk ? (
                      <span style={{ color: RISK_COLOR[r.risk] }}>{r.risk}</span>
                    ) : (
                      <span className="text-ink-muted">observed</span>
                    )}
                  </td>
                </tr>
              );
            })}
          </tbody>
        </table>
      </div>
      <p className="mt-2 text-[11px] text-ink-muted">
        The red tick in each bar marks the capacity of {fmtInt(capacity)} cases per week.
      </p>
    </ChartCard>
  );
}

function WeatherView({ cases, weather, dark }: { cases: CaseRow[]; weather: WeatherRow[]; dark: boolean }) {
  const c = chartColors(dark);
  const isPhone = useMediaQuery("(max-width: 639px)");
  const recentCases = cases.slice(-104);
  const from = recentCases[0]?.week_start ?? "";
  const w = weather.filter((r) => r.week_start >= from);
  return (
    <ChartCard
      eyebrow="Weather driver · Karachi proxy"
      title="Cases against weekly temperature and rainfall, last 104 weeks"
    >
      <Plot
        data={[
          {
            x: recentCases.map((r) => r.week_start),
            y: recentCases.map((r) => r.reported_cases),
            type: "scatter",
            mode: "lines",
            fill: "tozeroy",
            fillcolor: dark ? "rgba(203,213,225,0.08)" : "rgba(71,85,105,0.08)",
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
            line: { color: c.warning, width: 1.6 },
            name: "Mean temperature (°C)",
            hovertemplate: "%{y:.1f} °C<extra></extra>",
          },
          {
            x: w.map((r) => r.week_start),
            y: w.map((r) => r.rainfall),
            type: "bar",
            yaxis: "y3",
            marker: { color: c.solver, opacity: 0.75 },
            name: "Rainfall (mm/week)",
            hovertemplate: "%{y:.0f} mm<extra></extra>",
          },
        ]}
        layout={themedLayout(
          {
            margin: { l: 52, r: 48, t: 24, b: 36 },
            hovermode: "x unified",
            showlegend: true,
            xaxis: { type: "date" },
            yaxis: {
              title: { text: "Cases / week", font: { size: 11 } },
              domain: [0.3, 1],
              rangemode: "tozero",
            },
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
              gridcolor: c.grid,
            },
          } as Partial<Layout>,
          dark,
          isPhone ? 320 : 420,
        )}
        useResizeHandler
        style={{ width: "100%", height: isPhone ? 320 : 420 }}
        config={{ responsive: true, displaylogo: false, displayModeBar: false }}
      />
      <p className="mt-1 text-[11px] text-ink-muted">
        NASA POWER daily weather at 24.86 N, 67.01 E averaged per week. The model uses temperature through the
        mosquito trait curves; rainfall is shown for context.
      </p>
    </ChartCard>
  );
}

function EvidencePill({
  label,
  pill,
  on,
  onToggle,
  hotkey,
  children,
}: {
  label: string;
  pill: string;
  on: boolean;
  onToggle: () => void;
  hotkey: string;
  children: ReactNode;
}) {
  return (
    <Popover
      width={380}
      trigger={(p) => (
        <button
          type="button"
          aria-pressed={on}
          aria-expanded={p["aria-expanded"]}
          aria-controls={p["aria-controls"]}
          onClick={onToggle}
          title={`Show or hide on the chart (${hotkey})`}
          className={`pill ${on ? pill : "pill-off"} !py-1`}
        >
          <span className="kbd !border-current !text-current opacity-70">{hotkey}</span>
          <span>{label}</span>
        </button>
      )}
    >
      {children}
    </Popover>
  );
}

function ProvenanceDock({
  open,
  onToggle,
  limitation,
  proxy,
  runId,
}: {
  open: boolean;
  onToggle: () => void;
  limitation: string;
  proxy: string;
  runId: string;
}) {
  const [copied, setCopied] = useState(false);
  const copy = async () => {
    try {
      await navigator.clipboard.writeText(CITATION);
      setCopied(true);
      window.setTimeout(() => setCopied(false), 1600);
    } catch {
      setCopied(false);
    }
  };
  return (
    <section
      aria-label="Data provenance"
      className={`glass overflow-hidden !rounded-xl ${open ? "" : "sticky bottom-2 z-10 shadow-[var(--glass-tier-2-shadow)]"}`}
    >
      <div className="flex h-[38px] items-center gap-3 px-3">
        <button
          type="button"
          onClick={onToggle}
          aria-expanded={open}
          className="flex min-w-0 flex-1 items-center gap-2 text-left"
          title="Show or hide (D)"
        >
          <span className="eyebrow shrink-0">Provenance</span>
          <span className="truncate font-mono text-[11px] text-ink-soft">
            OpenDengue V1.4 · NASA POWER · NOAA GHCN-Daily · run {runId}
          </span>
          {open ? (
            <ChevronDown aria-hidden="true" className="ml-auto h-4 w-4 shrink-0 text-ink-muted" />
          ) : (
            <ChevronUp aria-hidden="true" className="ml-auto h-4 w-4 shrink-0 text-ink-muted" />
          )}
        </button>
        <button type="button" onClick={copy} className="btn !py-1">
          {copied ? (
            <Check aria-hidden="true" className="h-3.5 w-3.5 text-positive" />
          ) : (
            <Copy aria-hidden="true" className="h-3.5 w-3.5" />
          )}
          {copied ? "Copied" : "Copy citation"}
        </button>
      </div>
      {open && (
        <div className="grid gap-3 border-t border-hair px-3 py-3 text-xs text-ink-soft md:grid-cols-2">
          <p className="callout callout-warning !text-xs">
            <strong>Dataset limitation:</strong> {limitation}
          </p>
          <p className="callout !text-xs">
            <strong>Weather proxy:</strong> {proxy}
          </p>
        </div>
      )}
    </section>
  );
}

export function OverviewPage({ dark }: { dark: boolean }) {
  const regions = useApiQuery(() => api.getRegions(), []);
  const risk = useApiQuery(() => api.getCurrentRisk(), []);
  const latestFc = useApiQuery(() => api.getLatestForecast(), []);
  const cases = useApiQuery(() => api.getCases(), []);
  const weather = useApiQuery(() => api.getWeather(), []);
  const backtest = useApiQuery(() => api.getBacktestSummary(), []);
  const isDesktop = useMediaQuery("(min-width: 768px)");

  const [view, setView] = useState<ViewMode>("series");
  const [range, setRange] = useState<RangeKey>("26");
  const [visible, setVisibleState] = useState<Record<SeriesKey, boolean>>({
    reported: true,
    forecast: true,
    band: true,
    capacity: true,
  });
  const [dockOpen, setDockOpen] = useState(true);
  const toggle = useCallback((k: SeriesKey) => setVisibleState((v) => ({ ...v, [k]: !v[k] })), []);

  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      if (e.ctrlKey || e.metaKey || e.altKey || isTypingTarget(e.target)) return;
      if (e.key === "1") toggle("forecast");
      else if (e.key === "2") toggle("band");
      else if (e.key === "3") toggle("capacity");
      else if (e.key === "d" || e.key === "D") setDockOpen((o) => !o);
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [toggle]);

  if (regions.loading || risk.loading || latestFc.loading || cases.loading) {
    return <LoadingState label="Loading the latest forecast…" />;
  }
  if (regions.error) return <ErrorState error={regions.error} onRetry={regions.reload} />;
  if (risk.error) return <ErrorState error={risk.error} onRetry={risk.reload} />;
  if (latestFc.error) return <ErrorState error={latestFc.error} onRetry={latestFc.reload} />;
  if (cases.error) return <ErrorState error={cases.error} onRetry={cases.reload} />;

  const region = regions.data?.[0];
  const caseRows = cases.data ?? [];
  const fcData = latestFc.data;
  const riskData = risk.data;

  if (!region || !fcData || !riskData) {
    return (
      <EmptyState message="No stored forecast yet. Run `python -m dengue_ews.cli bootstrap` on the server." />
    );
  }

  const rows = buildRows(caseRows, fcData);
  const observed = caseRows.filter((c) => c.reported_cases !== null);
  const latestObs = observed[observed.length - 1];
  const prevObs = observed[observed.length - 2];
  const fc = fcData.forecasts;
  const next4 = fc.slice(0, 4);
  const next4Total = next4.reduce((s, f) => s + f.predicted_cases, 0);
  const firstPred = fc[0]?.predicted_cases ?? null;
  const lastPred = fc[fc.length - 1]?.predicted_cases ?? null;
  const trend =
    firstPred !== null && lastPred !== null
      ? lastPred > firstPred * 1.1
        ? "rising"
        : lastPred < firstPred * 0.9
          ? "falling"
          : "flat"
      : "unknown";
  const weekChange =
    latestObs?.reported_cases != null && prevObs?.reported_cases != null && prevObs.reported_cases > 0
      ? latestObs.reported_cases / prevObs.reported_cases - 1
      : null;

  const perHorizon = backtest.data?.params.verdict?.per_horizon ?? [];
  const meanSkill = (key: "mean_skill_vs_persistence" | "mean_skill_vs_seasonal_naive") =>
    perHorizon.length > 0 ? perHorizon.reduce((s, r) => s + r[key], 0) / perHorizon.length : null;
  const skillP = meanSkill("mean_skill_vs_persistence");
  const skillSn = meanSkill("mean_skill_vs_seasonal_naive");
  const warn4 = backtest.data?.warning_skill?.["4"];
  const capacity = riskData.capacity_per_week;
  const hasBand = fc.some((f) => f.lower !== null && f.upper !== null);
  const growth = riskData.growth_ratio ?? 0;
  const riskColor = RISK_COLOR[riskData.risk_level] ?? "var(--text-muted)";

  const switcher = (
    <Segmented<ViewMode>
      label="View"
      value={view}
      onChange={setView}
      options={[
        {
          value: "series",
          label: "Time series",
          icon: <LineChart aria-hidden="true" className="h-3.5 w-3.5" />,
        },
        { value: "table", label: "Table", icon: <Table2 aria-hidden="true" className="h-3.5 w-3.5" /> },
        {
          value: "weather",
          label: "Weather",
          icon: <Thermometer aria-hidden="true" className="h-3.5 w-3.5" />,
        },
      ]}
    />
  );

  return (
    <div className="space-y-3">
      {isDesktop && <TopbarSlot>{switcher}</TopbarSlot>}
      <PageHeader
        title="Overview — Dengue Early Warning System"
        subtitle={
          <>
            {region.name} ({region.admin_level}) weekly confirmed cases with Karachi weather. Latest reported
            week: <span className="font-mono">{latestObs ? latestObs.week_start : "N/A"}</span>.
          </>
        }
      >
        {!isDesktop && switcher}
      </PageHeader>

      {/* Evidence ribbon: what kind of claim each layer is, and the settings behind it.
          `glass` has a backdrop-filter, which makes its own stacking context, so the ribbon is
          lifted (relative z-20) to keep its popovers above the KPI cards that follow. */}
      <section
        aria-label="Evidence classification"
        className="glass relative z-20 flex flex-wrap items-center gap-2 px-3 py-2"
      >
        <span className="eyebrow mr-1">Evidence</span>
        <EvidencePill
          label="Mathematical Simulation (ODE SIR/SI)"
          pill="pill-solver"
          on={visible.forecast}
          onToggle={() => toggle("forecast")}
          hotkey="1"
        >
          <div className="eyebrow mb-1 text-solver">Host–vector model · RK4, h = 0.25 week</div>
          <KatexBlock bare tex={ODE_TEX} />
          <p className="mt-2 leading-relaxed">
            s, i, r are the human susceptible, infectious and recovered fractions; y is the infectious
            mosquito fraction. β_h, β_v and μ follow Karachi temperature through the Mordecai (2017) trait
            curves. Weekly cases are the new infections times a reporting scale.
          </p>
        </EvidencePill>
        <EvidencePill
          label="Forecast with Measured Error (Back-Test Range)"
          pill="pill-telemetry"
          on={visible.band && hasBand}
          onToggle={() => toggle("band")}
          hotkey="2"
        >
          <div className="eyebrow mb-1 text-telemetry">Back-test error range</div>
          <p className="leading-relaxed">
            The shaded band is the spread of past forecast errors at the same horizon, measured by the rolling
            back-test ({backtest.data?.params.n_origins ?? "—"} origins). It is not a probability interval.
          </p>
        </EvidencePill>
        <EvidencePill
          label="Heuristic Warning (Rule-Based Risk)"
          pill="pill-warning"
          on={visible.capacity}
          onToggle={() => toggle("capacity")}
          hotkey="3"
        >
          <div className="eyebrow mb-1 text-warning">Warning rules (not clinical triage)</div>
          <ul className="space-y-1 leading-relaxed">
            <li>
              <strong className="text-critical">Critical</strong>: forecast peak ≥ capacity and growth ≥ 1.25×
            </li>
            <li>
              <strong className="text-warning">High</strong>: peak ≥ 50% of capacity in the thermal band, or
              growth ≥ 1.5× with peak ≥ 100
            </li>
            <li>
              <strong className="text-warning">Moderate</strong>: growth ≥ 1.15× in the thermal band, or peak
              ≥ 20% of capacity
            </li>
          </ul>
          <p className="mt-2 font-mono text-[11px] text-ink">Fired now: {riskData.reasons.join("; ")}</p>
        </EvidencePill>
        <span
          className="mx-1 hidden h-5 w-px bg-[var(--glass-tier-1-border-strong)] lg:inline-block"
          aria-hidden="true"
        />
        <div className="flex flex-wrap gap-1.5">
          <Chip
            k="β₀"
            v={fcData.beta0 !== null ? fcData.beta0.toFixed(4) : "—"}
            title="Transmission scale fitted to the calibration window"
          />
          <Chip k="Horizon" v={`${fc.length} wk`} />
          <Chip k="Window" v={`${FIT_WINDOW_WEEKS} wk`} title="Weeks used to fit β₀" />
          <Chip k="Threshold" v={`${fmtInt(capacity)}/wk`} title="Capacity in reported cases per week" />
          <Chip k="Weather" v={fcData.weather_mode ?? "—"} />
        </div>
      </section>

      <section className="grid grid-cols-1 gap-3 sm:grid-cols-2 xl:grid-cols-4" aria-label="Key figures">
        <StatCard
          label="Current warning"
          testId="stat-risk"
          tone={RISK_TONE[riskData.risk_level] ?? "default"}
          value={<RiskBadge level={riskData.risk_level} />}
          hint={
            <span title={riskData.reasons.join("; ")}>
              Rule-based, from the stored forecast at {fcData.forecast_origin}
            </span>
          }
        >
          <div className="flex items-center gap-3">
            <GrowthGauge
              value={growth}
              color={riskColor}
              ticks={[
                { at: 1.15, label: "Moderate 1.15×" },
                { at: 1.5, label: "High 1.5×" },
              ]}
            />
            <div className="min-w-0 text-[11px] leading-snug text-ink-soft">
              <div>
                Growth <span className="font-mono text-ink">{growth.toFixed(2)}×</span>
                <span className="text-ink-muted"> (peak ÷ this week)</span>
              </div>
              <div>
                Peak at <span className="font-mono text-ink">{fmtPct(riskData.peak_capacity_ratio)}</span> of
                capacity
              </div>
            </div>
          </div>
        </StatCard>
        <StatCard
          label="Last reported week"
          testId="stat-last-week"
          value={fmtInt(latestObs?.reported_cases)}
          hint={
            <>
              cases in week of {latestObs?.week_start ?? "—"}
              {weekChange !== null && (
                <>
                  {" "}
                  · {weekChange >= 0 ? "+" : ""}
                  {Math.round(weekChange * 100)}% vs previous week
                </>
              )}
            </>
          }
        >
          <Sparkline
            color="var(--text-secondary)"
            points={observed
              .slice(-8)
              .map((r) => ({ label: shortDate(r.week_start), value: r.reported_cases }))}
            formatValue={(v) => `${fmtInt(v)} cases`}
          />
        </StatCard>
        <StatCard
          label="Next 4 weeks (forecast)"
          testId="stat-next4"
          tone="default"
          value={fmtInt(next4Total)}
          hint={
            <>
              total cases · trend over {fc.length} weeks: {trend}
            </>
          }
        >
          <MiniBars
            color="var(--telemetry-solid)"
            bars={next4.map((f) => ({ label: shortDate(f.week_start), value: f.predicted_cases }))}
            formatValue={(v) => `${fmtInt(v)} cases`}
          />
        </StatCard>
        <StatCard
          label="Back-test skill vs persistence"
          testId="stat-skill"
          tone={skillP !== null && skillP > 0 ? "good" : "warn"}
          value={fmtSigned(skillP)}
          hint={
            <>
              Model error vs two simple baselines; above 0 is better
              {warn4 && <> · 4-week warnings right {fmtPct(warn4.precision)}</>}
            </>
          }
        >
          <SkillMeter
            rows={[
              { label: "model vs persistence (next week = this week)", value: skillP },
              { label: "model vs seasonal naive (same week last year)", value: skillSn },
            ]}
          />
        </StatCard>
      </section>

      {view === "series" && (
        <TimeSeriesChart
          rows={rows}
          fc={fcData}
          capacity={capacity}
          dark={dark}
          visible={visible}
          setVisible={toggle}
          range={range}
          setRange={setRange}
          observedCount={observed.length}
        />
      )}
      {view === "table" && <ComparativeTable rows={rows} capacity={capacity} />}
      {view === "weather" &&
        (weather.loading ? (
          <LoadingState label="Loading weather…" />
        ) : weather.error ? (
          <ErrorState error={weather.error} onRetry={weather.reload} />
        ) : (
          <WeatherView cases={caseRows} weather={weather.data ?? []} dark={dark} />
        ))}

      <p className="px-0.5 text-xs text-ink-soft">
        Stored run <span className="font-mono">{fcData.run_id}</span> · weather:{" "}
        {fcData.weather_mode ?? "N/A"} · transmission scale β₀ ={" "}
        <span className="font-mono">{fcData.beta0 !== null ? fcData.beta0.toFixed(4) : "N/A"}</span> (fitted
        to the last {FIT_WINDOW_WEEKS} weeks). The shaded band is the spread of past forecast errors at the
        same horizon, not a probability interval.
      </p>

      <ProvenanceDock
        open={dockOpen}
        onToggle={() => setDockOpen((o) => !o)}
        limitation={region.limitation_statement}
        proxy={region.weather_proxy}
        runId={fcData.run_id}
      />
    </div>
  );
}
