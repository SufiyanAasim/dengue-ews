import { useState, type PointerEvent } from "react";

/**
 * Half-ring gauge for the warning rule's growth ratio (forecast peak / current week).
 * Tick marks sit at the rule thresholds so the reader sees how close the next level is.
 */
export function GrowthGauge({
  value,
  max = 2,
  ticks,
  color,
}: {
  value: number;
  max?: number;
  ticks: { at: number; label: string }[];
  color: string;
}) {
  const r = 34;
  const cx = 44;
  const cy = 40;
  const clamp = Math.max(0, Math.min(value, max)) / max;
  const angle = (f: number) => Math.PI * (1 - f);
  const pt = (f: number, rad = r) => [cx + rad * Math.cos(angle(f)), cy - rad * Math.sin(angle(f))];
  const [ex, ey] = pt(clamp);
  const arc = (to: number) => {
    const [x, y] = pt(to);
    return `M ${cx - r} ${cy} A ${r} ${r} 0 0 1 ${x.toFixed(2)} ${y.toFixed(2)}`;
  };
  return (
    <svg
      viewBox="0 0 88 48"
      className="h-12 w-[88px] shrink-0"
      role="img"
      aria-label={`Growth ratio ${value.toFixed(2)}`}
    >
      <path
        d={arc(0.9999)}
        fill="none"
        stroke="var(--glass-tier-1-border-strong)"
        strokeWidth="6"
        strokeLinecap="round"
      />
      <path
        d={arc(Math.max(clamp, 0.001))}
        fill="none"
        stroke={color}
        strokeWidth="6"
        strokeLinecap="round"
      />
      {ticks.map((t) => {
        const [x1, y1] = pt(t.at / max, r - 6);
        const [x2, y2] = pt(t.at / max, r + 6);
        return (
          <line key={t.label} x1={x1} y1={y1} x2={x2} y2={y2} stroke="var(--text-muted)" strokeWidth="1.2">
            <title>{t.label}</title>
          </line>
        );
      })}
      <circle cx={ex} cy={ey} r="3.2" fill={color} stroke="var(--bg-canvas-base)" strokeWidth="1.5" />
    </svg>
  );
}

/** Sparkline with pointer scrubbing: the nearest week and its value show under the line. */
export function Sparkline({
  points,
  color,
  formatValue = (v) => String(v),
}: {
  points: { label: string; value: number | null }[];
  color: string;
  formatValue?: (v: number) => string;
}) {
  const [idx, setIdx] = useState<number | null>(null);
  const w = 200;
  const h = 40;
  const vals = points.map((p) => p.value ?? 0);
  const maxV = Math.max(1, ...vals);
  const minV = Math.min(0, ...vals);
  const x = (i: number) => (points.length <= 1 ? w / 2 : (i / (points.length - 1)) * (w - 6) + 3);
  const y = (v: number) => h - 4 - ((v - minV) / (maxV - minV || 1)) * (h - 10);
  const line = points
    .map((p, i) => `${i === 0 ? "M" : "L"} ${x(i).toFixed(1)} ${y(p.value ?? 0).toFixed(1)}`)
    .join(" ");
  const area = `${line} L ${x(points.length - 1).toFixed(1)} ${h} L ${x(0).toFixed(1)} ${h} Z`;
  const shown = idx ?? points.length - 1;
  const onMove = (e: PointerEvent<SVGSVGElement>) => {
    const box = e.currentTarget.getBoundingClientRect();
    const f = (e.clientX - box.left) / box.width;
    setIdx(Math.max(0, Math.min(points.length - 1, Math.round(f * (points.length - 1)))));
  };
  const gid = `spark-${color.replace(/[^a-z0-9]/gi, "")}`;
  const p = points[shown];
  return (
    <div>
      <svg
        viewBox={`0 0 ${w} ${h}`}
        preserveAspectRatio="none"
        className="h-10 w-full cursor-crosshair touch-none"
        onPointerMove={onMove}
        onPointerDown={onMove}
        onPointerLeave={() => setIdx(null)}
        role="img"
        aria-label={`Last ${points.length} weeks of reported cases`}
      >
        <defs>
          <linearGradient id={gid} x1="0" x2="0" y1="0" y2="1">
            <stop offset="0%" stopColor={color} stopOpacity="0.28" />
            <stop offset="100%" stopColor={color} stopOpacity="0" />
          </linearGradient>
        </defs>
        <path d={area} fill={`url(#${gid})`} />
        <path
          d={line}
          fill="none"
          stroke={color}
          strokeWidth="1.6"
          vectorEffect="non-scaling-stroke"
          strokeLinejoin="round"
        />
        <line
          x1={x(shown)}
          x2={x(shown)}
          y1={0}
          y2={h}
          stroke={color}
          strokeOpacity="0.45"
          strokeDasharray="2 2"
          vectorEffect="non-scaling-stroke"
        />
      </svg>
      <div className="mt-1 flex justify-between font-mono text-[10.5px] text-ink-muted">
        <span>{p?.label ?? ""}</span>
        <span className="text-ink">{p && p.value !== null ? formatValue(p.value) : "—"}</span>
      </div>
    </div>
  );
}

/** Small bars (one per forecast week) with a value tooltip on hover or focus. */
export function MiniBars({
  bars,
  color,
  formatValue = (v) => String(v),
}: {
  bars: { label: string; value: number }[];
  color: string;
  formatValue?: (v: number) => string;
}) {
  const [hover, setHover] = useState<number | null>(null);
  const maxV = Math.max(1, ...bars.map((b) => b.value));
  return (
    <div>
      <div className="flex h-10 items-end gap-1.5" role="list" aria-label="Forecast by week">
        {bars.map((b, i) => (
          <div
            key={b.label}
            role="listitem"
            tabIndex={0}
            aria-label={`${b.label}: ${formatValue(b.value)}`}
            onPointerEnter={() => setHover(i)}
            onPointerLeave={() => setHover(null)}
            onFocus={() => setHover(i)}
            onBlur={() => setHover(null)}
            className="relative flex h-full flex-1 items-end outline-none"
          >
            <div
              className="w-full rounded-t-[3px] transition-[opacity,height] duration-200"
              style={{
                height: `${Math.max(6, (b.value / maxV) * 100)}%`,
                background: `linear-gradient(180deg, ${color}, color-mix(in srgb, ${color} 35%, transparent))`,
                opacity: hover === null || hover === i ? 1 : 0.4,
              }}
            />
            {hover === i && (
              <div className="glass-2 pointer-events-none absolute bottom-full left-1/2 z-10 mb-1 -translate-x-1/2 whitespace-nowrap px-2 py-1 font-mono text-[10.5px] text-ink">
                {formatValue(b.value)}
              </div>
            )}
          </div>
        ))}
      </div>
      <div className="mt-1 flex gap-1.5 font-mono text-[10px] text-ink-muted">
        {bars.map((b) => (
          <span key={b.label} className="flex-1 truncate text-center">
            {b.label}
          </span>
        ))}
      </div>
    </div>
  );
}

/** Skill score bars on a −1…+1 scale with 0 (no better than the baseline) in the middle. */
export function SkillMeter({ rows }: { rows: { label: string; value: number | null }[] }) {
  return (
    <div className="space-y-1.5">
      {rows.map((r) => {
        const v = r.value ?? 0;
        const f = Math.max(-1, Math.min(1, v));
        const good = v > 0;
        return (
          <div
            key={r.label}
            className="grid grid-cols-[minmax(0,1fr)_auto] items-center gap-x-2 text-[10.5px]"
          >
            <div className="relative h-1.5 overflow-hidden rounded-full bg-well">
              <span
                aria-hidden="true"
                className="absolute left-1/2 top-0 h-full w-px bg-[var(--text-muted)] opacity-60"
              />
              <span
                aria-hidden="true"
                className="absolute top-0 h-full rounded-full"
                style={{
                  left: f >= 0 ? "50%" : `${50 + f * 50}%`,
                  width: `${Math.abs(f) * 50}%`,
                  background: good ? "var(--positive-solid)" : "var(--critical-solid)",
                }}
              />
            </div>
            <span className="font-mono text-ink">
              {r.value === null ? "—" : `${v >= 0 ? "+" : ""}${v.toFixed(3)}`}
            </span>
            <span className="col-span-2 -mt-0.5 text-ink-muted">{r.label}</span>
          </div>
        );
      })}
    </div>
  );
}
