import {
  Activity,
  Crosshair,
  Database,
  GitCompareArrows,
  History,
  LayoutDashboard,
  Map as MapIcon,
  Ruler,
  ShieldCheck,
  Sigma,
  SlidersHorizontal,
  Spline,
  Split,
  Target,
  Thermometer,
  TrendingUp,
  type LucideIcon,
} from "lucide-react";

export interface NavItem {
  to: string;
  label: string;
  icon: LucideIcon;
  /** One line shown in the collapsed rail's flyout. */
  hint: string;
  /** Short mono tag shown in the expanded rail. */
  tag?: string;
}

export const NAV_ITEMS: NavItem[] = [
  { to: "/", label: "Overview", icon: LayoutDashboard, hint: "Current warning, latest forecast and skill" },
  { to: "/data", label: "Data", icon: Database, hint: "Weekly cases with Karachi weather" },
  {
    to: "/quality",
    label: "Data Quality",
    icon: ShieldCheck,
    hint: "Gaps, filled weeks, station cross-check",
  },
  { to: "/forecast", label: "Forecast", icon: TrendingUp, hint: "4–12 week forecast, peak and burden" },
  {
    to: "/compare",
    label: "Forecast vs Actual",
    icon: GitCompareArrows,
    hint: "Past forecasts against what happened",
  },
  { to: "/thresholds", label: "Critical Temp", icon: Thermometer, hint: "Temperature band where R₀ > 1" },
  { to: "/scenario", label: "Scenario", icon: SlidersHorizontal, hint: "Warmer or wetter what-if runs" },
  { to: "/backtest", label: "Back-Test", icon: History, hint: "Skill per season and horizon" },
];

export const METHOD_NAV_ITEMS: NavItem[] = [
  {
    to: "/methods/interpolation",
    label: "Interpolation",
    icon: Spline,
    hint: "Newton divided differences",
    tag: "NDD",
  },
  {
    to: "/methods/ode",
    label: "Euler vs RK4",
    icon: Activity,
    hint: "Step-size convergence, O(h) vs O(h⁴)",
    tag: "RK4",
  },
  {
    to: "/methods/golden-section",
    label: "Golden Section",
    icon: Target,
    hint: "β₀ calibration, φ ≈ 0.618",
    tag: "GSS",
  },
  {
    to: "/methods/newton",
    label: "Newton-Raphson",
    icon: Crosshair,
    hint: "Critical temperatures, R₀²(T) = 1",
    tag: "NR",
  },
  {
    to: "/methods/bisection-peak",
    label: "Bisection Peak",
    icon: Split,
    hint: "Peak week where the slope is 0",
    tag: "BIS",
  },
  {
    to: "/methods/integration",
    label: "Integration",
    icon: Sigma,
    hint: "Burden by Trapezoid and Simpson",
    tag: "∫",
  },
  {
    to: "/methods/errors",
    label: "Error Analysis",
    icon: Ruler,
    hint: "MAE, RMSE and relative error",
    tag: "MAE",
  },
  { to: "/methods/map", label: "Method Map", icon: MapIcon, hint: "Where each method is used" },
];

export function labelForPath(pathname: string): string {
  const all = [...NAV_ITEMS, ...METHOD_NAV_ITEMS];
  const exact = all.find((i) => i.to === pathname);
  if (exact) return exact.label;
  const prefix = all.filter((i) => i.to !== "/" && pathname.startsWith(i.to));
  return prefix[0]?.label ?? "Not found";
}

/** True when a key press should be left to a form control. */
export function isTypingTarget(target: EventTarget | null): boolean {
  if (!(target instanceof HTMLElement)) return false;
  const tag = target.tagName;
  return tag === "INPUT" || tag === "TEXTAREA" || tag === "SELECT" || target.isContentEditable;
}
