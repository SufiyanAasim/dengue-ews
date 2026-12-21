import type { ReactNode } from "react";
import { api } from "../../api/client";
import { Section } from "../../components/Provenance";
import { ErrorState, LoadingState } from "../../components/StateViews";
import { useApiQuery } from "../../hooks/useApi";
import { formatWeek, observedRows } from "../../lib/situation";

function Table({ rows }: { rows: Array<[string, ReactNode, string?]> }) {
  return (
    <div className="overflow-x-auto rounded-lg border border-hair">
      <table className="data-table">
        <tbody>
          {rows.map(([k, v, note]) => (
            <tr key={k}>
              <td className="w-56 text-ink-muted">{k}</td>
              <td className="font-mono text-ink">{v}</td>
              <td className="text-ink-soft">{note ?? ""}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

const num = (v: unknown, digits = 4) => (typeof v === "number" && Number.isFinite(v) ? v.toFixed(digits) : "—");

export function ParametersPage() {
  const regions = useApiQuery(() => api.getRegions(), []);
  const latest = useApiQuery(() => api.getLatestForecast(), []);
  const risk = useApiQuery(() => api.getCurrentRisk(), []);
  const cases = useApiQuery(() => api.getCases(), []);
  const bt = useApiQuery(() => api.getBacktestSummary(), []);
  const health = useApiQuery(() => api.getHealth(), []);

  if (latest.loading || cases.loading) return <LoadingState label="Loading run settings…" />;
  if (latest.error) return <ErrorState error={latest.error} onRetry={latest.reload} />;

  const fc = latest.data;
  const rows = cases.data ?? [];
  const obs = observedRows(rows);
  const p = fc?.params ?? {};

  return (
    <div className="space-y-8">
      <header>
        <h1 className="text-[1.5rem] font-semibold tracking-tight text-ink">Technical Parameters</h1>
        <p className="mt-1 max-w-3xl text-[13px] leading-relaxed text-ink-soft">
          The stored runs and settings behind the figures on the Overview, Predictions and Early Warnings pages,
          as returned by the API.
        </p>
      </header>

      <Section id="scope" title="Scope">
        <Table
          rows={[
            ["Series", regions.data?.[0]?.name ?? "—", regions.data?.[0]?.admin_level],
            ["Weather input", "Karachi, 24.86 N 67.01 E", "NASA POWER daily, averaged per week"],
            [
              "Weeks in database",
              rows.length ? `${rows[0].week_start} → ${rows[rows.length - 1].week_start}` : "—",
              `${obs.length} with a reported count`,
            ],
          ]}
        />
      </Section>

      <Section id="forecast" title="Stored forecast">
        <Table
          rows={[
            ["Run id", fc?.run_id ?? "—"],
            ["Forecast origin", fc?.forecast_origin ? fc.forecast_origin : "—", fc?.forecast_origin ? formatWeek(fc.forecast_origin) : undefined],
            ["Horizon", fc ? `${fc.forecasts.length} weeks` : "—"],
            ["Weather mode", fc?.weather_mode ?? "—"],
            ["β₀ (transmission scale)", num(fc?.beta0), "Golden Section Search on log β₀"],
            ["κ̂ (reporting scale)", typeof p.kappa_hat === "number" ? p.kappa_hat.toExponential(3) : "—"],
            ["Calibration", String(p.calibration_mode ?? "—"), "fitted to the last 8 reported weeks"],
            ["Peak status", String(p.peak_status ?? "—"), `peak week offset ${num(p.primary_peak_week, 2)}`],
            ["ODE solver", "Classical RK4, h = 0.25 week"],
            ["Code version", fc ? `v${fc.code_version}` : "—"],
          ]}
        />
      </Section>

      <Section id="warning" title="Warning rules" description="From risk_rules.yaml on the server (heuristic, calibrated on training seasons only).">
        <Table
          rows={[
            ["Capacity", risk.data ? `${risk.data.capacity_per_week} cases/week` : "—", "national reported cases"],
            ["Critical", "peak ≥ 1.0 × capacity", "and growth ≥ 1.25×, or current ≥ capacity"],
            ["High", "peak ≥ 0.5 × capacity in thermal band", "or growth ≥ 1.5× with peak ≥ 100"],
            ["Moderate", "growth ≥ 1.15× in thermal band", "or peak ≥ 0.2 × capacity"],
            ["Growth", risk.data?.growth_ratio != null ? `${risk.data.growth_ratio.toFixed(3)}×` : "—", "predicted peak ÷ cases at origin"],
            ["Peak / capacity", num(risk.data?.peak_capacity_ratio, 3)],
          ]}
        />
      </Section>

      <Section id="backtest" title="Back-test run">
        {bt.error ? (
          <ErrorState error={bt.error} onRetry={bt.reload} />
        ) : (
          <Table
            rows={[
              ["Run id", bt.data?.run_id ?? "—"],
              ["Start weeks tested", String(bt.data?.params.n_origins ?? "—")],
              ["Seasons", (bt.data?.params.seasons ?? []).join(", ") || "—"],
              ["Verdict", bt.data?.params.verdict?.verdict_label ?? "—"],
            ]}
          />
        )}
      </Section>

      <Section id="service" title="Service">
        <Table
          rows={[
            ["API version", health.data ? `v${health.data.code_version}` : "—"],
            ["Database", health.data?.database ?? "—"],
          ]}
        />
      </Section>
    </div>
  );
}
