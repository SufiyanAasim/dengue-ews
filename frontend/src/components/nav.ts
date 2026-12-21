import {
  AlertTriangle,
  BookOpen,
  LayoutDashboard,
  LineChart,
  Map as MapIcon,
  TrendingUp,
  type LucideIcon,
} from "lucide-react";

export interface NavLeaf {
  to: string;
  label: string;
  /** One line shown in the collapsed rail's flyout and on the methodology hub. */
  hint: string;
}

export interface NavGroup {
  label: string;
  items: NavLeaf[];
}

export interface NavItem extends NavLeaf {
  icon: LucideIcon;
  /** Sub-pages listed under the item when it is open. */
  children?: Array<NavLeaf | NavGroup>;
}

export const isGroup = (c: NavLeaf | NavGroup): c is NavGroup => "items" in c;

/** The seven numerical-method pages, from the simplest to the methods built on them. */
export const METHOD_PAGES: NavLeaf[] = [
  {
    to: "/methodology/methods/interpolation",
    label: "Interpolation",
    hint: "Linear and Newton divided differences on real data gaps",
  },
  { to: "/methodology/methods/ode", label: "Euler vs RK4", hint: "ODE solver accuracy against step size" },
  {
    to: "/methodology/methods/golden-section",
    label: "Golden Section",
    hint: "Fits the transmission scale β₀ to recent cases",
  },
  {
    to: "/methodology/methods/newton",
    label: "Newton-Raphson",
    hint: "Critical temperatures where R₀² = 1",
  },
  {
    to: "/methodology/methods/bisection-peak",
    label: "Bisection Peak",
    hint: "The week where predicted cases peak",
  },
  {
    to: "/methodology/methods/integration",
    label: "Integration",
    hint: "Total cases over the forecast (Trapezoid, Simpson)",
  },
  { to: "/methodology/methods/map", label: "Method Map", hint: "Where each method lives in the code and tests" },
];

export const NAV_ITEMS: NavItem[] = [
  { to: "/", label: "Overview", icon: LayoutDashboard, hint: "Current dengue situation and what to expect" },
  { to: "/trends", label: "Dengue Trends", icon: LineChart, hint: "Reported cases by week, season and year" },
  {
    to: "/predictions",
    label: "Predictions",
    icon: TrendingUp,
    hint: "Expected cases for the next 4–12 weeks",
    children: [
      { to: "/predictions", label: "Case forecast", hint: "Expected cases for the next 4–12 weeks" },
      {
        to: "/predictions/scenario",
        label: "Weather scenarios",
        hint: "What if it is warmer or wetter than usual",
      },
    ],
  },
  { to: "/risk-map", label: "Risk Map", icon: MapIcon, hint: "Which areas the system covers and their risk" },
  {
    to: "/warnings",
    label: "Early Warnings",
    icon: AlertTriangle,
    hint: "Warning level, its track record and preparedness",
  },
  {
    to: "/methodology",
    label: "Data & Methodology",
    icon: BookOpen,
    hint: "Data, models, numerical methods and validation",
    children: [
      { to: "/methodology", label: "Overview", hint: "How the system works, for technical readers" },
      { to: "/methodology/data-sources", label: "Data Sources", hint: "Where every number comes from" },
      { to: "/methodology/data-quality", label: "Data Quality", hint: "Gaps, filled weeks and cross-checks" },
      {
        to: "/methodology/models",
        label: "Mathematical Models",
        hint: "Host–vector equations and what each output is",
      },
      {
        to: "/methodology/critical-temperature",
        label: "Critical Temperature",
        hint: "Temperature band where R₀ > 1",
      },
      { label: "Numerical Methods", items: METHOD_PAGES },
      {
        to: "/methodology/model-comparison",
        label: "Model Comparison",
        hint: "Past forecasts against what happened and two baselines",
      },
      { to: "/methodology/backtesting", label: "Back-testing", hint: "Skill per season and horizon" },
      {
        to: "/methodology/error-analysis",
        label: "Error Analysis",
        hint: "MAE, RMSE and relative error worked by hand",
      },
      {
        to: "/methodology/parameters",
        label: "Technical Parameters",
        hint: "Run settings behind every figure",
      },
    ],
  },
];

/** Old addresses, kept working after the restructure. */
export const LEGACY_REDIRECTS: Record<string, string> = {
  "/data": "/methodology/data-sources",
  "/quality": "/methodology/data-quality",
  "/forecast": "/predictions",
  "/scenario": "/predictions/scenario",
  "/compare": "/methodology/model-comparison",
  "/thresholds": "/methodology/critical-temperature",
  "/backtest": "/methodology/backtesting",
  "/methods/interpolation": "/methodology/methods/interpolation",
  "/methods/ode": "/methodology/methods/ode",
  "/methods/golden-section": "/methodology/methods/golden-section",
  "/methods/newton": "/methodology/methods/newton",
  "/methods/bisection-peak": "/methodology/methods/bisection-peak",
  "/methods/integration": "/methodology/methods/integration",
  "/methods/errors": "/methodology/error-analysis",
  "/methods/map": "/methodology/methods/map",
};

function allLeaves(): NavLeaf[] {
  const out: NavLeaf[] = [];
  for (const item of NAV_ITEMS) {
    out.push(item);
    for (const c of item.children ?? []) {
      if (isGroup(c)) out.push(...c.items);
      else out.push(c);
    }
  }
  return out;
}

/** Breadcrumb for the header: the section and, inside it, the page. */
export function crumbsForPath(pathname: string): string[] {
  const section =
    NAV_ITEMS.find((i) => i.to !== "/" && (pathname === i.to || pathname.startsWith(`${i.to}/`))) ??
    (pathname === "/" ? NAV_ITEMS[0] : undefined);
  if (!section) return ["Not found"];
  const leaf = allLeaves().find((l) => l.to === pathname);
  if (!leaf || leaf.to === section.to) return [section.label];
  return [section.label, leaf.label];
}

/** True when a key press should be left to a form control. */
export function isTypingTarget(target: EventTarget | null): boolean {
  if (!(target instanceof HTMLElement)) return false;
  const tag = target.tagName;
  return tag === "INPUT" || tag === "TEXTAREA" || tag === "SELECT" || target.isContentEditable;
}
