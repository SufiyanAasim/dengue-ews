import { useCallback, useEffect, useState, type CSSProperties } from "react";
import { Link, NavLink, Outlet, useLocation, useNavigate } from "react-router-dom";
import {
  ChevronDown,
  Clock,
  Globe,
  Menu,
  Moon,
  PanelLeftClose,
  PanelLeftOpen,
  Play,
  Sun,
  X,
} from "lucide-react";
import { AnimatedBackground } from "./AnimatedBackground";
import { ErrorBoundary } from "./ErrorBoundary";
import { Popover } from "./Popover";
import { TOPBAR_SLOT_ID } from "./TopbarSlot";
import { METHOD_NAV_ITEMS, NAV_ITEMS, isTypingTarget, labelForPath, type NavItem } from "./nav";
import { api, subscribeServerWaking } from "../api/client";
import { useApiQuery } from "../hooks/useApi";
import { useMediaQuery } from "../hooks/useMediaQuery";

const RAIL_KEY = "dengue-ews-rail";
const RAIL_EXPANDED = 236;
const RAIL_COLLAPSED = 52;
const IS_MAC = typeof navigator !== "undefined" && /Mac|iPhone|iPad/.test(navigator.platform);

function readFlag(key: string, fallback: boolean): boolean {
  try {
    const v = window.localStorage.getItem(key);
    return v === null ? fallback : v === "1";
  } catch {
    return fallback;
  }
}

function writeFlag(key: string, value: boolean) {
  try {
    window.localStorage.setItem(key, value ? "1" : "0");
  } catch {
    // Storage can be unavailable (private mode).
  }
}

function useServerWaking(): boolean {
  const [waking, setWaking] = useState(false);
  useEffect(() => subscribeServerWaking(setWaking), []);
  return waking;
}

/** Release codename shown next to the version in the rail footer. */
const RELEASE_NAME = "Tablet";

/** Health check with its measured round-trip time. */
function useApiStatus(): { label: string; ok: boolean | null; ms: number | null } {
  const [status, setStatus] = useState<{ label: string; ok: boolean | null; ms: number | null }>({
    label: "Connecting…",
    ok: null,
    ms: null,
  });
  useEffect(() => {
    let cancelled = false;
    const t0 = performance.now();
    api
      .getHealth()
      .then((h) => {
        if (!cancelled)
          setStatus({
            label: `Dengue-EWS v${h.code_version} '${RELEASE_NAME}' · ${h.database === "connected" ? "online" : h.database}`,
            ok: h.database === "connected",
            ms: Math.round(performance.now() - t0),
          });
      })
      .catch(() => {
        if (!cancelled) setStatus({ label: "API unreachable", ok: false, ms: null });
      });
    return () => {
      cancelled = true;
    };
  }, []);
  return status;
}

/** Moves the border light of `.glass-interactive` cards with the pointer. */
function useSpotlight() {
  useEffect(() => {
    let frame = 0;
    const onMove = (e: PointerEvent) => {
      if (frame) return;
      frame = requestAnimationFrame(() => {
        frame = 0;
        const el = (e.target as Element | null)?.closest?.(".glass-interactive") as HTMLElement | null;
        if (!el) return;
        const r = el.getBoundingClientRect();
        el.style.setProperty("--mouse-x", `${e.clientX - r.left}px`);
        el.style.setProperty("--mouse-y", `${e.clientY - r.top}px`);
      });
    };
    document.addEventListener("pointermove", onMove, { passive: true });
    return () => {
      document.removeEventListener("pointermove", onMove);
      cancelAnimationFrame(frame);
    };
  }, []);
}

const RISK_PILL: Record<string, string> = {
  Low: "pill-positive",
  Moderate: "pill-warning",
  High: "pill-warning",
  Critical: "pill-critical",
};

interface Flyout {
  item: NavItem;
  top: number;
  left: number;
}

function RailLink({
  item,
  expanded,
  badge,
  onFlyout,
}: {
  item: NavItem;
  expanded: boolean;
  badge?: React.ReactNode;
  onFlyout: (f: Flyout | null) => void;
}) {
  const Icon = item.icon;
  const show = (el: HTMLElement) => {
    if (expanded) return;
    const r = el.getBoundingClientRect();
    onFlyout({ item, top: r.top + r.height / 2, left: r.right + 8 });
  };
  return (
    <NavLink
      to={item.to}
      end={item.to === "/"}
      aria-label={item.label}
      onMouseEnter={(e) => show(e.currentTarget)}
      onFocus={(e) => show(e.currentTarget)}
      onMouseLeave={() => onFlyout(null)}
      onBlur={() => onFlyout(null)}
      className={({ isActive }) =>
        `nav-row group relative isolate flex items-center gap-3 ${expanded ? "pl-4 pr-3" : "justify-center"} h-9 text-[13px] ${
          isActive
            ? "text-ink font-semibold bg-[linear-gradient(90deg,var(--telemetry-soft-bg)_0%,transparent_100%)]"
            : "text-ink-soft"
        }`
      }
    >
      {({ isActive }) => (
        <>
          {isActive && (
            <span
              aria-hidden="true"
              className="absolute left-0 top-1 bottom-1 w-[3px] rounded-r bg-[var(--telemetry-bright)] shadow-[var(--telemetry-glow)]"
            />
          )}
          <Icon
            aria-hidden="true"
            strokeWidth={1.6}
            className={`h-[17px] w-[17px] shrink-0 transition-transform duration-150 group-hover:translate-x-[2px] ${
              isActive ? "text-telemetry" : ""
            }`}
          />
          {expanded ? (
            <>
              <span className="truncate">{item.label}</span>
              <span className="ml-auto flex items-center gap-1">
                {badge}
                {item.tag && (
                  <span className="font-mono text-[10px] text-ink-muted border border-hair rounded px-1">
                    {item.tag}
                  </span>
                )}
              </span>
            </>
          ) : null}
        </>
      )}
    </NavLink>
  );
}

function RailNav({ expanded, riskLevel }: { expanded: boolean; riskLevel: string | null }) {
  const [flyout, setFlyout] = useState<Flyout | null>(null);
  useEffect(() => {
    if (expanded) setFlyout(null);
  }, [expanded]);
  const riskBadge =
    riskLevel !== null ? (
      <span className={`pill ${RISK_PILL[riskLevel] ?? ""} !px-1.5 !py-0 text-[10px] uppercase`}>
        <span className="pulse-dot !h-[5px] !w-[5px]" aria-hidden="true" />
        {riskLevel}
      </span>
    ) : null;
  return (
    <nav id="primary-nav" aria-label="Primary Navigation" className="py-2">
      {expanded ? (
        <div className="eyebrow px-4 pb-1 pt-1">Planning</div>
      ) : (
        <div className="mx-3 mb-1 border-t border-hair" aria-hidden="true" />
      )}
      {NAV_ITEMS.map((item) => (
        <RailLink
          key={item.to}
          item={item}
          expanded={expanded}
          onFlyout={setFlyout}
          badge={item.to === "/forecast" ? riskBadge : undefined}
        />
      ))}
      {expanded ? (
        <div className="eyebrow px-4 pb-1 pt-4">Numerical methods</div>
      ) : (
        <div className="mx-3 my-2 border-t border-hair" aria-hidden="true" />
      )}
      {METHOD_NAV_ITEMS.map((item) => (
        <RailLink key={item.to} item={item} expanded={expanded} onFlyout={setFlyout} />
      ))}
      {flyout && (
        <span
          role="tooltip"
          className="glass-2 pointer-events-none fixed z-50 w-60 -translate-y-1/2 px-3 py-2 text-left"
          style={{ top: flyout.top, left: flyout.left }}
        >
          <span className="block text-[13px] font-semibold text-ink">{flyout.item.label}</span>
          <span className="block text-[11px] text-ink-soft">{flyout.item.hint}</span>
        </span>
      )}
    </nav>
  );
}

function ThemeSwitch({ dark, onToggle }: { dark: boolean; onToggle: () => void }) {
  return (
    <button
      type="button"
      role="switch"
      aria-checked={dark}
      onClick={onToggle}
      aria-label={dark ? "Switch to light theme" : "Switch to dark theme"}
      title="Theme (T)"
      className="relative inline-flex h-7 w-[58px] shrink-0 items-center rounded-full border border-hair-strong bg-well transition-colors"
    >
      <span
        aria-hidden="true"
        className="absolute top-[2px] h-[22px] w-[26px] rounded-full bg-[var(--glass-tier-1-bg-hover)] shadow-[var(--glass-tier-1-specular)] border border-hair-strong transition-[left] duration-200"
        style={{ left: dark ? 28 : 2, transitionTimingFunction: "var(--ease-out-expo)" }}
      />
      <Sun
        aria-hidden="true"
        className={`relative z-10 ml-[8px] h-3.5 w-3.5 ${dark ? "text-ink-muted" : "text-warning"}`}
      />
      <Moon
        aria-hidden="true"
        className={`relative z-10 ml-[14px] h-3.5 w-3.5 ${dark ? "text-telemetry" : "text-ink-muted"}`}
      />
    </button>
  );
}

function KV({ k, v }: { k: string; v: React.ReactNode }) {
  return (
    <div className="flex items-baseline justify-between gap-3 py-1">
      <span className="text-ink-muted">{k}</span>
      <span className="font-mono text-ink text-right">{v}</span>
    </div>
  );
}

/** Run details: the run, scope and settings behind every number on screen (header run popover). */
function RunDetails() {
  const regions = useApiQuery(() => api.getRegions(), []);
  const latest = useApiQuery(() => api.getLatestForecast(), []);
  const cases = useApiQuery(() => api.getCases(), []);
  const bt = useApiQuery(() => api.getBacktestSummary(), []);
  const region = regions.data?.[0];
  const rows = cases.data ?? [];
  const observed = rows.filter((c) => c.reported_cases !== null && !c.is_interpolated).length;
  const fc = latest.data;
  return (
    <div className="max-h-[70vh] overflow-y-auto pr-1 text-xs">
      <div className="eyebrow mb-1">Spatial scope</div>
      <KV k="Series" v={region ? region.name : "—"} />
      <KV k="Level" v={region?.admin_level ?? "—"} />
      <KV k="Weather" v="Karachi (24.86 N, 67.01 E)" />
      <div className="eyebrow mb-1 mt-4">Time window</div>
      <KV k="Weeks" v={rows.length ? `${rows[0].week_start} → ${rows[rows.length - 1].week_start}` : "—"} />
      <KV k="Observed" v={rows.length ? `${observed} of ${rows.length}` : "—"} />
      <div className="eyebrow mb-1 mt-4">Stored forecast</div>
      <KV k="Run" v={fc?.run_id ?? "—"} />
      <KV k="Origin" v={fc?.forecast_origin ?? "—"} />
      <KV k="Weather" v={fc?.weather_mode ?? "—"} />
      <KV k="β₀" v={fc?.beta0 != null ? fc.beta0.toFixed(4) : "—"} />
      <KV k="β₀ fit" v="last 8 weeks" />
      <KV k="Horizon" v={fc ? `${fc.forecasts.length} weeks` : "—"} />
      <KV k="Code" v={fc ? `v${fc.code_version}` : "—"} />
      <div className="eyebrow mb-1 mt-4">Solver</div>
      <KV k="ODE" v="RK4, h = 0.25 wk" />
      <KV k="Peak root" v="Bisection" />
      <KV k="Burden" v="Simpson 1/3 + 3/8" />
      <div className="eyebrow mb-1 mt-4">Back-test</div>
      <KV k="Run" v={bt.data?.run_id ?? "—"} />
      <KV k="Origins" v={bt.data?.params.n_origins != null ? String(bt.data.params.n_origins) : "—"} />
      <p className="mt-4 text-[11px] leading-relaxed text-ink-muted">
        Settings come from the stored runs on the server. Change them on the Forecast, Scenario or method
        pages.
      </p>
    </div>
  );
}

export function Layout({ dark, onToggleDark }: { dark: boolean; onToggleDark: () => void }) {
  const location = useLocation();
  const navigate = useNavigate();
  const waking = useServerWaking();
  const apiStatus = useApiStatus();
  useSpotlight();

  const isDesktop = useMediaQuery("(min-width: 768px)");
  const [railExpanded, setRailExpanded] = useState(() => readFlag(RAIL_KEY, true));
  const [menuOpen, setMenuOpen] = useState(false);

  const risk = useApiQuery(() => api.getCurrentRisk(), []);
  const regions = useApiQuery(() => api.getRegions(), []);
  const latest = useApiQuery(() => api.getLatestForecast(), []);
  const cases = useApiQuery(() => api.getCases(), []);
  const region = regions.data?.[0];
  const observedWeeks = (cases.data ?? []).filter(
    (c) => c.reported_cases !== null && !c.is_interpolated,
  ).length;

  const toggleRail = useCallback(() => {
    setRailExpanded((v) => {
      writeFlag(RAIL_KEY, !v);
      return !v;
    });
  }, []);

  useEffect(() => {
    setMenuOpen(false);
    window.scrollTo({ top: 0 });
  }, [location.pathname]);

  // Global shortcuts: [ menu, T theme, Ctrl/Cmd+Enter run a forecast.
  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      if ((e.ctrlKey || e.metaKey) && e.key === "Enter") {
        e.preventDefault();
        navigate("/forecast");
        return;
      }
      if (e.ctrlKey || e.metaKey || e.altKey || isTypingTarget(e.target)) return;
      if (e.key === "[") toggleRail();
      else if (e.key === "t" || e.key === "T") onToggleDark();
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [navigate, onToggleDark, toggleRail]);

  const railW = isDesktop ? (railExpanded ? RAIL_EXPANDED : RAIL_COLLAPSED) : 0;
  const shellVars = { "--rail-w": `${railW}px` } as CSSProperties;
  const pageLabel = labelForPath(location.pathname);
  const runForecastKey = IS_MAC ? "⌘↵" : "Ctrl ↵";

  return (
    <div className="min-h-screen w-full" style={shellVars}>
      <AnimatedBackground />
      <a
        href="#main-content"
        className="sr-only focus:not-sr-only focus:fixed focus:left-2 focus:top-2 focus:z-[60] focus:rounded focus:bg-[var(--bg-canvas-elevated)] focus:px-3 focus:py-2 focus:text-sm"
      >
        Skip to content
      </a>

      {/* Zone 1: full-width command bar */}
      <header className="fixed inset-x-0 top-0 z-40 flex h-11 items-center gap-2 border-b border-hair bg-[var(--glass-tier-1-bg)] px-2.5 backdrop-blur-xl [backdrop-filter:var(--glass-tier-1-blur)]">
        <div className="flex min-w-0 items-center gap-2">
          {isDesktop ? (
            <button
              type="button"
              onClick={toggleRail}
              className="btn !px-1.5"
              aria-label={railExpanded ? "Collapse sidebar" : "Expand sidebar"}
              title="Sidebar ( [ )"
            >
              {railExpanded ? (
                <PanelLeftClose aria-hidden="true" className="h-4 w-4" />
              ) : (
                <PanelLeftOpen aria-hidden="true" className="h-4 w-4" />
              )}
            </button>
          ) : (
            <button
              type="button"
              aria-expanded={menuOpen}
              aria-controls="primary-nav"
              aria-label={menuOpen ? "Close menu" : "Open menu"}
              onClick={() => setMenuOpen((o) => !o)}
              className="btn !px-1.5"
            >
              {menuOpen ? (
                <X aria-hidden="true" className="h-4 w-4" />
              ) : (
                <Menu aria-hidden="true" className="h-4 w-4" />
              )}
            </button>
          )}
          <Link to="/" className="font-mono text-[12px] font-bold tracking-[0.08em] text-telemetry">
            DENGUE&nbsp;EWS
          </Link>
          <span className="hidden text-ink-muted sm:inline" aria-hidden="true">
            /
          </span>
          <span className="hidden truncate text-[13px] font-semibold text-ink sm:inline">{pageLabel}</span>

          <Popover
            className="hidden lg:block"
            width={400}
            trigger={(p) => (
              <button type="button" {...p} className="pill ml-1 !py-1" aria-label="Spatial scope">
                <Globe aria-hidden="true" className="h-3.5 w-3.5 text-telemetry" />
                <span className="text-ink">{region ? region.name : "Pakistan"}</span>
                <span className="font-mono text-[10px] text-ink-muted">
                  {region?.admin_level ?? "Admin0"}
                </span>
                <ChevronDown aria-hidden="true" className="h-3 w-3" />
              </button>
            )}
          >
            <div className="eyebrow mb-2">Spatial scope</div>
            <div className="flex items-center justify-between rounded-lg border border-[var(--telemetry-border)] bg-[var(--telemetry-soft-bg)] px-3 py-2">
              <div>
                <div className="font-semibold text-ink">{region?.name ?? "Pakistan (National)"}</div>
                <div className="font-mono text-[10.5px] text-ink-muted">
                  {region?.admin_level ?? "Admin0"} · active
                </div>
              </div>
              <span className="pill pill-positive font-mono">{observedWeeks} weeks observed</span>
            </div>
            <div
              aria-disabled="true"
              className="mt-2 flex items-center justify-between rounded-lg border border-dashed border-hair-strong px-3 py-2"
            >
              <div>
                <div className="font-semibold text-ink-soft">Sindh, Karachi and other provinces</div>
                <div className="text-[10.5px] text-ink-muted">
                  Not available: fewer than 3 outbreak seasons
                </div>
              </div>
              <span className="pill pill-warning font-mono">D1</span>
            </div>
            <p className="mt-2 leading-relaxed">{region?.weather_proxy}</p>
          </Popover>
        </div>

        <div id={TOPBAR_SLOT_ID} className="mx-auto hidden min-w-0 items-center md:flex" />

        <div className="ml-auto flex items-center gap-2">
          <Popover
            className="hidden xl:block"
            align="right"
            width={300}
            trigger={(p) => (
              <button type="button" {...p} className="pill !py-1" aria-label="Run details">
                <Clock aria-hidden="true" className="h-3.5 w-3.5" />
                <span className="font-mono text-[11px] text-ink">
                  {latest.data ? latest.data.run_id : "No stored run"}
                </span>
                <ChevronDown aria-hidden="true" className="h-3 w-3" />
              </button>
            )}
          >
            <div className="eyebrow mb-2 text-ink">Run details</div>
            <RunDetails />
          </Popover>
          <Link
            to="/forecast"
            className="btn btn-primary hidden sm:inline-flex"
            title={`Run a forecast (${runForecastKey})`}
          >
            <Play aria-hidden="true" className="h-3.5 w-3.5" />
            Run forecast
            <span className="kbd hidden lg:inline-flex">{runForecastKey}</span>
          </Link>
          <ThemeSwitch dark={dark} onToggle={onToggleDark} />
        </div>
      </header>

      {/* Zone 2: rail (desktop) or overlay menu (phones) */}
      <aside
        className={`${
          isDesktop
            ? "fixed bottom-0 left-0 top-11 z-30 flex flex-col"
            : menuOpen
              ? "fixed inset-x-0 bottom-0 top-11 z-30 flex flex-col"
              : "hidden"
        } border-r border-hair bg-[var(--glass-tier-1-bg)] [backdrop-filter:var(--glass-tier-1-blur)] transition-[width] duration-150`}
        style={isDesktop ? { width: railW } : undefined}
      >
        <div className="min-h-0 flex-1 overflow-y-auto">
          <RailNav expanded={!isDesktop || railExpanded} riskLevel={risk.data?.risk_level ?? null} />
        </div>
        <div
          className={`border-t border-hair ${!isDesktop || railExpanded ? "px-4 py-2.5" : "px-0 py-2.5"} text-[11px] text-ink-muted`}
        >
          <div
            className={`flex items-center gap-2 ${!isDesktop || railExpanded ? "" : "justify-center"}`}
            data-testid="api-status"
            title={apiStatus.label}
          >
            <span
              aria-hidden="true"
              className={`pulse-dot ${
                apiStatus.ok === null ? "text-ink-muted" : apiStatus.ok ? "text-positive" : "text-critical"
              }`}
            />
            {(!isDesktop || railExpanded) && (
              <>
                <span className="font-mono">{apiStatus.label}</span>
                {apiStatus.ms !== null && <span className="ml-auto font-mono">{apiStatus.ms} ms</span>}
              </>
            )}
          </div>
          {(!isDesktop || railExpanded) && (
            <div className="mt-1.5 flex flex-wrap gap-1 font-mono text-[10px]">
              <span className="kbd">[</span> menu <span className="kbd">T</span> theme
            </div>
          )}
        </div>
      </aside>


      {/* Main telemetry stage: everything right of the rail, edge to edge */}
      <div className="pt-11 md:pl-[var(--rail-w)] transition-[padding] duration-150">
        {waking && (
          <div
            role="status"
            aria-live="polite"
            data-testid="server-waking"
            className="callout callout-warning m-2.5 mb-0"
          >
            Waking up the server… The free hosting plan sleeps when idle, so the first request can take up to
            a minute. The page will update on its own.
          </div>
        )}
        <main id="main-content" className="min-w-0 p-2.5 md:p-3">
          <ErrorBoundary resetKey={location.pathname}>
            <Outlet />
          </ErrorBoundary>
        </main>
        <footer className="px-3 pb-4 pt-2 text-[11px] text-ink-muted">
          Heuristic early-warning research tool, not for clinical decisions. Data: OpenDengue V1.4, NASA
          POWER, NOAA GHCN-Daily. MIT licence.
        </footer>
      </div>
    </div>
  );
}
