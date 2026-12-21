import Plotly from "plotly.js-basic-dist-min";
import createPlotlyComponent from "react-plotly.js/factory";
import type { Data, Layout } from "plotly.js";
import type { ReactNode } from "react";

export const Plot = createPlotlyComponent(Plotly);

const UI_FONT = '"Plus Jakarta Sans Variable", Inter, system-ui, sans-serif';
const MONO_FONT = '"JetBrains Mono Variable", "JetBrains Mono", ui-monospace, monospace';

/** Chart colours that follow the theme tokens in index.css (Plotly needs literal values). */
export function chartColors(dark?: boolean) {
  return dark
    ? {
        text: "#f1f5f9",
        soft: "#94a3b8",
        muted: "#64748b",
        grid: "rgba(148,163,184,0.08)",
        axis: "rgba(148,163,184,0.22)",
        crosshair: "rgba(45,212,191,0.55)",
        telemetry: "#2dd4bf",
        telemetryFill: "rgba(20,184,166,0.16)",
        warning: "#f59e0b",
        critical: "#f43f5e",
        solver: "#38bdf8",
        positive: "#10b981",
        reported: "#cbd5e1",
        labelBg: "rgba(18,26,43,0.9)",
      }
    : {
        text: "#0f172a",
        soft: "#475569",
        muted: "#64748b",
        grid: "rgba(15,23,42,0.07)",
        axis: "rgba(15,23,42,0.18)",
        crosshair: "rgba(13,148,136,0.65)",
        telemetry: "#0d9488",
        telemetryFill: "rgba(13,148,136,0.13)",
        warning: "#d97706",
        critical: "#e11d48",
        solver: "#0284c7",
        positive: "#059669",
        reported: "#475569",
        labelBg: "rgba(255,255,255,0.92)",
      };
}

function titleText(title: Layout["title"] | undefined): string | undefined {
  if (!title) return undefined;
  if (typeof title === "string") return title;
  return title.text ?? undefined;
}

/** Base layout: transparent paper, hairline grid, mono tick labels, spike crosshair on x. */
export function themedLayout(
  layout: Partial<Layout>,
  dark: boolean | undefined,
  height: number,
): Partial<Layout> {
  const c = chartColors(dark);
  const axis = {
    gridcolor: c.grid,
    zerolinecolor: c.axis,
    linecolor: c.axis,
    automargin: true,
    tickfont: { color: c.muted, family: MONO_FONT, size: 11 },
  };
  return {
    autosize: true,
    height,
    paper_bgcolor: "rgba(0,0,0,0)",
    plot_bgcolor: "rgba(0,0,0,0)",
    font: { color: c.soft, family: UI_FONT, size: 12 },
    hoverlabel: {
      bgcolor: c.labelBg,
      bordercolor: c.axis,
      font: { family: MONO_FONT, color: c.text, size: 12 },
    },
    ...layout,
    margin: { l: 56, r: 16, t: 28, b: 44, ...(layout.margin ?? {}) },
    xaxis: {
      ...axis,
      showspikes: true,
      spikemode: "across",
      spikethickness: 1,
      spikedash: "dot",
      spikecolor: c.crosshair,
      ...(layout.xaxis ?? {}),
    },
    yaxis: { ...axis, ...(layout.yaxis ?? {}) },
    legend: {
      orientation: "h",
      x: 0,
      y: 1.02,
      yanchor: "bottom",
      bgcolor: "rgba(0,0,0,0)",
      font: { size: 11, color: c.soft },
      ...(layout.legend ?? {}),
    },
  };
}

export function ChartCard({
  title,
  eyebrow,
  actions,
  children,
  className = "",
}: {
  title?: ReactNode;
  eyebrow?: ReactNode;
  actions?: ReactNode;
  children: ReactNode;
  className?: string;
}) {
  return (
    <figure className={`glass w-full min-w-0 p-3 md:p-4 ${className}`}>
      {(title || eyebrow || actions) && (
        <figcaption className="mb-1 flex flex-wrap items-start justify-between gap-2 px-0.5">
          <div className="min-w-0">
            {eyebrow && <div className="eyebrow">{eyebrow}</div>}
            {title && <div className="text-[13.5px] font-semibold text-ink">{title}</div>}
          </div>
          {actions && <div className="flex flex-wrap items-center gap-1.5">{actions}</div>}
        </figcaption>
      )}
      {children}
    </figure>
  );
}

export function PlotlyChart({
  data,
  layout,
  dark,
  height = 360,
}: {
  data: Data[];
  layout: Partial<Layout>;
  dark?: boolean;
  height?: number;
}) {
  // The title is rendered as HTML above the chart so it never collides with the legend.
  const { title, ...rest } = layout;
  const heading = titleText(title);
  return (
    <ChartCard title={heading}>
      <Plot
        data={data}
        layout={themedLayout(rest, dark, height)}
        useResizeHandler
        style={{ width: "100%", height: `${height}px` }}
        config={{
          responsive: true,
          displaylogo: false,
          // On phones the toolbar would cover the legend; pinch-zoom still works without it.
          displayModeBar: typeof window !== "undefined" && window.innerWidth < 640 ? false : "hover",
        }}
      />
    </ChartCard>
  );
}
