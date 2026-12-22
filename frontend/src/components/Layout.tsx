import { Fragment, useCallback, useEffect, useState, type CSSProperties } from "react";
import { Link, NavLink, Outlet, useLocation, useNavigate } from "react-router-dom";
import { ChevronRight, Menu, Moon, PanelLeftClose, PanelLeftOpen, Sun, TrendingUp, X } from "lucide-react";
import { ErrorBoundary } from "./ErrorBoundary";
import { NAV_ITEMS, crumbsForPath, isGroup, isTypingTarget, type NavItem, type NavLeaf } from "./nav";
import { api, subscribeServerWaking } from "../api/client";
import { useApiQuery } from "../hooks/useApi";
import { weekEnd } from "../lib/regional";
import { useMediaQuery } from "../hooks/useMediaQuery";
import { formatWeek } from "../lib/situation";

const RAIL_KEY = "dengue-ews-rail";
const RAIL_EXPANDED = 244;
const RAIL_COLLAPSED = 52;

/** Release codename shown next to the version in the rail footer. */
const RELEASE_NAME = "Painkiller";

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

const inSection = (pathname: string, item: NavItem) =>
  item.to === "/" ? pathname === "/" : pathname === item.to || pathname.startsWith(`${item.to}/`);

function SubLink({ leaf, depth }: { leaf: NavLeaf; depth: number }) {
  return (
    <NavLink
      to={leaf.to}
      end
      title={leaf.hint}
      className={({ isActive }) =>
        `nav-row relative flex h-8 items-center rounded-md pr-2 text-[12.5px] ${depth > 1 ? "pl-[3.1rem]" : "pl-[2.55rem]"} ${
          isActive ? "font-semibold text-ink" : "text-ink-soft"
        }`
      }
    >
      {({ isActive }) => (
        <>
          {isActive && (
            <span aria-hidden="true" className="absolute left-[1.6rem] top-2 bottom-2 w-[2px] rounded bg-[var(--telemetry-solid)]" />
          )}
          <span className="truncate">{leaf.label}</span>
        </>
      )}
    </NavLink>
  );
}

function RailItem({
  item,
  expanded,
  open,
  onToggleOpen,
  onFlyout,
}: {
  item: NavItem;
  expanded: boolean;
  open: boolean;
  onToggleOpen: () => void;
  onFlyout: (f: { item: NavItem; top: number; left: number } | null) => void;
}) {
  const location = useLocation();
  const Icon = item.icon;
  const active = inSection(location.pathname, item);
  const hasChildren = expanded && (item.children?.length ?? 0) > 0;
  const [groupOpen, setGroupOpen] = useState<Record<string, boolean>>({});
  const isGroupActive = (items: NavLeaf[]) => items.some((l) => l.to === location.pathname);

  const show = (el: HTMLElement) => {
    if (expanded) return;
    const r = el.getBoundingClientRect();
    onFlyout({ item, top: r.top + r.height / 2, left: r.right + 8 });
  };

  return (
    <li>
      <div className="relative flex items-center">
        <NavLink
          to={item.to}
          end={item.to === "/"}
          aria-label={item.label}
          aria-current={active ? "page" : undefined}
          onMouseEnter={(e) => show(e.currentTarget)}
          onFocus={(e) => show(e.currentTarget)}
          onMouseLeave={() => onFlyout(null)}
          onBlur={() => onFlyout(null)}
          className={`nav-row relative flex h-9 flex-1 items-center gap-3 rounded-md ${
            expanded ? "pl-3 pr-8" : "justify-center"
          } text-[13px] ${active ? "font-semibold text-ink" : "text-ink-soft"}`}
        >
          {active && (
            <span aria-hidden="true" className="absolute left-0 top-1.5 bottom-1.5 w-[3px] rounded-r bg-[var(--telemetry-solid)]" />
          )}
          <Icon
            aria-hidden="true"
            strokeWidth={1.7}
            className={`h-[17px] w-[17px] shrink-0 ${active ? "text-telemetry" : ""}`}
          />
          {expanded && <span className="truncate">{item.label}</span>}
        </NavLink>
        {hasChildren && (
          <button
            type="button"
            onClick={onToggleOpen}
            aria-expanded={open}
            aria-label={`${open ? "Hide" : "Show"} ${item.label} pages`}
            className="absolute right-1 flex h-7 w-7 items-center justify-center rounded text-ink-muted hover:text-ink"
          >
            <ChevronRight aria-hidden="true" className={`h-3.5 w-3.5 transition-transform ${open ? "rotate-90" : ""}`} />
          </button>
        )}
      </div>
      {hasChildren && open && (
        <ul className="mb-1 mt-0.5 space-y-px">
          {item.children!.map((c) =>
            isGroup(c) ? (
              <li key={c.label}>
                <button
                  type="button"
                  onClick={() => setGroupOpen((g) => ({ ...g, [c.label]: !(g[c.label] ?? isGroupActive(c.items)) }))}
                  aria-expanded={groupOpen[c.label] ?? isGroupActive(c.items)}
                  className="nav-row flex h-8 w-full items-center justify-between rounded-md pl-[2.55rem] pr-2 text-left text-[12.5px] text-ink-soft"
                >
                  <span>{c.label}</span>
                  <ChevronRight
                    aria-hidden="true"
                    className={`h-3.5 w-3.5 text-ink-muted transition-transform ${
                      (groupOpen[c.label] ?? isGroupActive(c.items)) ? "rotate-90" : ""
                    }`}
                  />
                </button>
                {(groupOpen[c.label] ?? isGroupActive(c.items)) && (
                  <ul className="space-y-px">
                    {c.items.map((l) => (
                      <li key={l.to}>
                        <SubLink leaf={l} depth={2} />
                      </li>
                    ))}
                  </ul>
                )}
              </li>
            ) : (
              <li key={c.to}>
                <SubLink leaf={c} depth={1} />
              </li>
            ),
          )}
        </ul>
      )}
    </li>
  );

}

function RailNav({ expanded }: { expanded: boolean }) {
  const location = useLocation();
  const [flyout, setFlyout] = useState<{ item: NavItem; top: number; left: number } | null>(null);
  const [open, setOpen] = useState<Record<string, boolean>>({});

  useEffect(() => {
    if (expanded) setFlyout(null);
  }, [expanded]);
  // Opening a section from elsewhere (a link, the address bar) also opens its list.
  useEffect(() => {
    const current = NAV_ITEMS.find((i) => i.children && inSection(location.pathname, i));
    if (current) setOpen((o) => ({ ...o, [current.to]: true }));
  }, [location.pathname]);

  return (
    <nav id="primary-nav" aria-label="Primary Navigation" className="px-2 py-3">
      <ul className="space-y-0.5">
        {NAV_ITEMS.map((item, i) => (
          <Fragment key={item.to}>
            {i === NAV_ITEMS.length - 1 && <li role="separator" className="mx-1 my-2 border-t border-hair" />}
            <RailItem
              item={item}
              expanded={expanded}
              open={open[item.to] ?? false}
              onToggleOpen={() => setOpen((o) => ({ ...o, [item.to]: !o[item.to] }))}
              onFlyout={setFlyout}
            />
          </Fragment>
        ))}
      </ul>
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
      className="btn !px-1.5"
    >
      {dark ? <Moon aria-hidden="true" className="h-4 w-4" /> : <Sun aria-hidden="true" className="h-4 w-4" />}
    </button>
  );
}

export function Layout({ dark, onToggleDark }: { dark: boolean; onToggleDark: () => void }) {
  const location = useLocation();
  const navigate = useNavigate();
  const waking = useServerWaking();
  const apiStatus = useApiStatus();
  const outlook = useApiQuery(() => api.getOutlook(), []);
  // The numerical-method, comparison and back-test pages all run on the 2013–2017 national study.
  const national =
    location.pathname.startsWith("/methodology/") &&
    !["data-sources", "data-quality", "validation"].some((p) => location.pathname === `/methodology/${p}`);

  const isDesktop = useMediaQuery("(min-width: 768px)");
  const [railExpanded, setRailExpanded] = useState(() => readFlag(RAIL_KEY, true));
  const [menuOpen, setMenuOpen] = useState(false);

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

  // Shortcuts: [ sidebar, T theme, Ctrl/Cmd+Enter predictions.
  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      if ((e.ctrlKey || e.metaKey) && e.key === "Enter") {
        e.preventDefault();
        navigate("/predictions");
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
  const crumbs = crumbsForPath(location.pathname);
  const showRailText = !isDesktop || railExpanded;

  return (
    <div className="min-h-screen w-full" style={shellVars}>
      <a
        href="#main-content"
        className="sr-only focus:not-sr-only focus:fixed focus:left-2 focus:top-2 focus:z-[60] focus:rounded focus:bg-[var(--bg-canvas-elevated)] focus:px-3 focus:py-2 focus:text-sm"
      >
        Skip to content
      </a>

      <header className="fixed inset-x-0 top-0 z-40 flex h-12 items-center gap-3 border-b border-hair bg-[var(--glass-tier-1-bg)] px-3">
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
            {menuOpen ? <X aria-hidden="true" className="h-4 w-4" /> : <Menu aria-hidden="true" className="h-4 w-4" />}
          </button>
        )}
        <Link to="/" className="shrink-0 text-[14px] font-bold tracking-tight text-ink">
          Dengue <span className="text-telemetry">EWS</span>
        </Link>
        <span className="hidden min-w-0 truncate text-[13px] text-ink-soft md:inline">
          {crumbs.map((c, i) => (
            <span key={c}>
              <span aria-hidden="true" className="mx-1.5 text-ink-muted">
                /
              </span>
              <span className={i === crumbs.length - 1 ? "font-medium text-ink" : ""}>{c}</span>
            </span>
          ))}
        </span>

        <div className="ml-auto flex items-center gap-3">
          <div className="hidden text-right leading-tight lg:block" data-testid="data-scope">
            <div className="text-[12px] font-medium text-ink">{national ? "National study, 2013–2017" : "Pakistan, by province"}</div>
            <div className="text-[11px] text-ink-muted">
              {national
                ? "Historical data"
                : outlook.data
                  ? `Data to ${formatWeek(weekEnd(outlook.data.latest_week))}`
                  : outlook.error
                    ? "Data status not available"
                    : "Loading data status…"}
            </div>
          </div>
          <Link to="/predictions" className="btn btn-primary hidden sm:inline-flex" title="Predictions (Ctrl/⌘ + Enter)">
            <TrendingUp aria-hidden="true" className="h-3.5 w-3.5" />
            View predictions
          </Link>
          <ThemeSwitch dark={dark} onToggle={onToggleDark} />
        </div>
      </header>

      <aside
        className={`${
          isDesktop
            ? "fixed bottom-0 left-0 top-12 z-30 flex flex-col"
            : menuOpen
              ? "fixed inset-x-0 bottom-0 top-12 z-30 flex flex-col"
              : "hidden"
        } border-r border-hair bg-[var(--glass-tier-1-bg)]`}
        style={isDesktop ? { width: railW } : undefined}
      >
        <div className="min-h-0 flex-1 overflow-y-auto">
          <RailNav expanded={showRailText} />
        </div>
        <div className={`border-t border-hair ${showRailText ? "px-4" : "px-0"} py-2.5 text-[11px] text-ink-muted`}>
          <div
            className={`flex items-center gap-2 ${showRailText ? "" : "justify-center"}`}
            data-testid="api-status"
            title={apiStatus.label}
          >
            <span
              aria-hidden="true"
              className={`pulse-dot ${
                apiStatus.ok === null ? "text-ink-muted" : apiStatus.ok ? "text-positive" : "text-critical"
              }`}
            />
            {showRailText && (
              <>
                <span className="min-w-0 leading-snug">
                  {apiStatus.label}
                  {apiStatus.ms !== null && <span className="tabular-nums"> · {apiStatus.ms} ms</span>}
                </span>
              </>
            )}
          </div>
        </div>
      </aside>

      <div className="pt-12 md:pl-[var(--rail-w)]">
        {waking && (
          <div role="status" aria-live="polite" data-testid="server-waking" className="callout callout-warning m-3 mb-0">
            Waking up the server… The free hosting plan sleeps when idle, so the first request can take up to a
            minute. The page will update on its own.
          </div>
        )}
        <main id="main-content" className="mx-auto min-w-0 max-w-[1280px] p-3 md:p-6">
          <ErrorBoundary resetKey={location.pathname}>
            <Outlet />
          </ErrorBoundary>
        </main>
        <footer className="mx-auto max-w-[1280px] px-3 pb-6 pt-2 text-[11px] text-ink-muted md:px-6">
          Decision-support research tool, not for clinical decisions. Data: NIH Pakistan, OpenDengue,
          NASA POWER, NOAA, Open-Meteo. MIT licence.
        </footer>
      </div>
    </div>
  );
}
