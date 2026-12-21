import { Link } from "react-router-dom";
import { api } from "../../api/client";
import { Section } from "../../components/Provenance";
import { NAV_ITEMS, isGroup, type NavLeaf } from "../../components/nav";
import { ErrorState, LoadingState } from "../../components/StateViews";
import { useApiQuery } from "../../hooks/useApi";

const GROUPS: Array<{ title: string; text: string; paths: string[] }> = [
  {
    title: "Data",
    text: "Where the case and weather numbers come from, and how gaps and errors in them are handled.",
    paths: ["/methodology/data-sources", "/methodology/data-quality"],
  },
  {
    title: "Models",
    text: "The host–vector equations, how they depend on temperature, and what each kind of output means.",
    paths: ["/methodology/models", "/methodology/critical-temperature", "/methodology/parameters"],
  },
  {
    title: "Validation",
    text: "How well past forecasts matched what was later reported, against two simple baselines.",
    paths: ["/methodology/validation", "/methodology/model-comparison", "/methodology/backtesting", "/methodology/error-analysis"],
  },
];

function leaves(): Map<string, NavLeaf> {
  const m = new Map<string, NavLeaf>();
  const section = NAV_ITEMS.find((i) => i.to === "/methodology");
  for (const c of section?.children ?? []) {
    if (isGroup(c)) c.items.forEach((l) => m.set(l.to, l));
    else m.set(c.to, c);
  }
  return m;
}

export function MethodologyPage() {
  const map = useApiQuery(() => api.getMethodMap(), []);
  const pages = leaves();
  const methods = NAV_ITEMS.find((i) => i.to === "/methodology")
    ?.children?.filter(isGroup)
    .filter((g) => g.label === "Numerical Methods")
    .flatMap((g) => g.items) ?? [];

  return (
    <div className="space-y-8">
      <header>
        <h1 className="text-[1.5rem] font-semibold tracking-tight text-ink">Data &amp; Methodology</h1>
        <p className="mt-1 max-w-3xl text-[13px] leading-relaxed text-ink-soft">
          The technical workspace: data, mathematical models, the from-scratch numerical methods, and how the
          forecasts were validated. The current provincial forecasts are checked under Forecast Validation; the
          host–vector pages use the older national study of 2013–2017. Each method page shows its formula, inputs, numerical output and a cross-check
          against SciPy.
        </p>
      </header>

      <Section
        id="outputs"
        title="Three kinds of output"
        description="The system produces three different things. Keeping them apart is what stops a figure being read as more than it is."
      >
        <div className="grid gap-4 md:grid-cols-3">
          {[
            {
              name: "Mathematical simulation",
              text: "The host–vector equations solved with fixed or fitted parameters (Euler, RK4). Shows how the model behaves; not a prediction of real cases.",
            },
            {
              name: "Forecast with measured error",
              text: "Provincial cases for the next 1–12 weeks from a regression on recent growth and season, tested week by week on past data. Its range comes from past forecast errors.",
            },
            {
              name: "Rule-based warning",
              text: "Issued when the forecast, or the top of its range, reaches a high level for that province. A planning signal with a published record, not a clinical assessment.",
            },
          ].map((k) => (
            <div key={k.name} className="border-l-2 border-[var(--telemetry-border)] pl-3">
              <div className="text-[13.5px] font-semibold text-ink">{k.name}</div>
              <p className="mt-1 text-[12.5px] leading-relaxed text-ink-soft">{k.text}</p>
            </div>
          ))}
        </div>
      </Section>

      <div className="grid gap-8 md:grid-cols-3">
        {GROUPS.map((g) => (
          <Section key={g.title} id={`g-${g.title}`} title={g.title} description={g.text}>
            <ul className="space-y-2">
              {g.paths.map((p) => {
                const l = pages.get(p);
                return l ? (
                  <li key={p}>
                    <Link to={p} className="text-[13.5px] font-medium text-telemetry underline-offset-2 hover:underline">
                      {l.label}
                    </Link>
                    <div className="text-[12px] text-ink-soft">{l.hint}</div>
                  </li>
                ) : null;
              })}
            </ul>
          </Section>
        ))}
      </div>

      <Section
        id="methods"
        title="Numerical methods"
        description="Each method is implemented from scratch in Python, used by the forecast pipeline, tested, and cross-checked against SciPy."
      >
        <ul className="grid gap-x-8 gap-y-2 sm:grid-cols-2">
          {methods.map((m) => (
            <li key={m.to}>
              <Link to={m.to} className="text-[13.5px] font-medium text-telemetry underline-offset-2 hover:underline">
                {m.label}
              </Link>
              <div className="text-[12px] text-ink-soft">{m.hint}</div>
            </li>
          ))}
          <li>
            <Link to="/methodology/error-analysis" className="text-[13.5px] font-medium text-telemetry underline-offset-2 hover:underline">
              Error Analysis
            </Link>
            <div className="text-[12px] text-ink-soft">MAE, RMSE and relative error worked by hand</div>
          </li>
        </ul>
      </Section>

      <Section id="trace" title="Where each method is used" description="From the server's method registry.">
        {map.loading ? (
          <LoadingState label="Loading method registry…" />
        ) : map.error ? (
          <ErrorState error={map.error} onRetry={map.reload} />
        ) : (
          <div className="overflow-x-auto rounded-lg border border-hair">
            <table className="data-table">
              <thead>
                <tr>
                  <th>Method</th>
                  <th>Used for</th>
                  <th>Code</th>
                  <th>Tests</th>
                </tr>
              </thead>
              <tbody>
                {(map.data ?? []).map((r) => (
                  <tr key={r.method}>
                    <td className="font-medium text-ink">{r.method}</td>
                    <td>{r.dashboard_use}</td>
                    <td className="font-mono text-[11px] text-ink-soft">{r.code_file}</td>
                    <td className="font-mono text-[11px] text-ink-soft">{r.test_file}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </Section>
    </div>
  );
}
