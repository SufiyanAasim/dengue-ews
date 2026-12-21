import map from "../assets/pakistan-map.json";

export interface AreaFill {
  fill: string;
  opacity?: number;
  /** Read out and shown as a tooltip. */
  label: string;
}

interface Shape {
  name: string;
  path: string;
  centre: number[];
}

const PROVINCES = map.provinces as Array<Shape & { code: string }>;
const DISTRICTS = map.districts as Array<Shape & { region: string }>;

/** Bounding box of a set of outlines, used to zoom to one province. */
function viewBox(paths: string[]): string {
  let [x0, y0, x1, y1] = [Infinity, Infinity, -Infinity, -Infinity];
  for (const m of paths.join("").matchAll(/([\d.]+) ([\d.]+)/g)) {
    const [x, y] = [Number(m[1]), Number(m[2])];
    x0 = Math.min(x0, x);
    x1 = Math.max(x1, x);
    y0 = Math.min(y0, y);
    y1 = Math.max(y1, y);
  }
  return `${x0 - 4} ${y0 - 4} ${x1 - x0 + 8} ${y1 - y0 + 8}`;
}

const EMPTY: AreaFill = { fill: "var(--text-muted)", opacity: 0.12, label: "No weekly data in this system" };

/** Provinces shaded by level; clicking a province with data selects it. */
export function ProvinceMap({
  fills,
  selected,
  onSelect,
}: {
  fills: Record<string, AreaFill>;
  selected: string;
  onSelect: (code: string) => void;
}) {
  return (
    <svg viewBox={`0 0 ${map.width} ${map.height}`} className="h-auto w-full" role="group" aria-label="Map of provinces">
      {PROVINCES.map((p) => {
        const f = fills[p.code] ?? EMPTY;
        const active = p.code in fills;
        const text = `${p.name}: ${f.label}`;
        return (
          <path
            key={p.code}
            d={p.path}
            fill={f.fill}
            fillOpacity={f.opacity ?? 0.75}
            stroke={p.code === selected ? "var(--text-primary)" : "var(--glass-tier-2-bg)"}
            strokeWidth={p.code === selected ? 2.5 : 1}
            role={active ? "button" : "img"}
            tabIndex={active ? 0 : undefined}
            aria-label={text}
            aria-pressed={active ? p.code === selected : undefined}
            className={active ? "cursor-pointer focus-visible:outline-none" : ""}
            onClick={active ? () => onSelect(p.code) : undefined}
            onKeyDown={
              active
                ? (e) => {
                    if (e.key === "Enter" || e.key === " ") {
                      e.preventDefault();
                      onSelect(p.code);
                    }
                  }
                : undefined
            }
          >
            <title>{text}</title>
          </path>
        );
      })}
    </svg>
  );
}

/** Districts of one province shaded by reported cases. */
export function DistrictMap({ region, fills }: { region: string; fills: Record<string, AreaFill> }) {
  const shapes = DISTRICTS.filter((d) => d.region === region);
  return (
    <svg
      viewBox={viewBox(shapes.map((s) => s.path))}
      className="mx-auto h-auto max-h-[460px] w-full"
      role="img"
      aria-label="Map of districts shaded by reported cases; the table lists the same figures"
    >
      {shapes.map((d) => {
        const f = fills[d.name] ?? { ...EMPTY, label: "not listed" };
        return (
          <path
            key={d.name}
            d={d.path}
            fill={f.fill}
            fillOpacity={f.opacity ?? 0.75}
            stroke="var(--text-muted)"
            strokeWidth={0.4}
          >
            <title>{`${d.name}: ${f.label}`}</title>
          </path>
        );
      })}
    </svg>
  );
}
