import { api } from "../../api/client";
import { EmptyState, ErrorState, LoadingState } from "../../components/StateViews";
import { useApiQuery } from "../../hooks/useApi";

export function MethodMapPage() {
  const res = useApiQuery(() => api.getMethodMap(), []);

  if (res.loading) return <LoadingState label="Loading method map..." />;
  if (res.error) return <ErrorState error={res.error} onRetry={res.reload} />;

  const rows = res.data ?? [];
  if (rows.length === 0) return <EmptyState message="No methods registered." />;

  return (
    <div className="space-y-5">
      <header className="pb-1">
        <h1 className="page-title">Method 8: Numerical Methods Architecture Map</h1>
        <p className="page-sub mt-1">
          Traceability from each from-scratch numerical algorithm to its Python module, dashboard page, and
          test suite.
        </p>
      </header>

      <div className="glass overflow-x-auto">
        <table className="w-full text-xs text-left">
          <thead>
            <tr>
              <th className="p-2.5">Method</th>
              <th className="p-2.5">Module</th>
              <th className="p-2.5">Dashboard Use</th>
              <th className="p-2.5">Code File</th>
              <th className="p-2.5">Test File</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-hair">
            {rows.map((r) => (
              <tr key={r.method} data-testid="trace-row">
                <td className="p-2.5 font-medium">{r.method}</td>
                <td className="p-2.5 font-mono">{r.module}</td>
                <td className="p-2.5">{r.dashboard_use}</td>
                <td className="p-2.5 font-mono text-ink-soft">{r.code_file}</td>
                <td className="p-2.5 font-mono text-ink-soft">{r.test_file}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
}
