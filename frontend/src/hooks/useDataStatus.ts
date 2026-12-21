import { api } from "../api/client";
import { dataFreshness, observedRows, type DataFreshness } from "../lib/situation";
import { useApiQuery } from "./useApi";

/** Latest reported week and whether the data is historical, shared by the shell and pages. */
export function useDataStatus(): { status: DataFreshness | null; loading: boolean } {
  const cases = useApiQuery(() => api.getCases(), []);
  const obs = observedRows(cases.data ?? []);
  const latest = obs[obs.length - 1];
  return { status: latest ? dataFreshness(latest.week) : null, loading: cases.loading };
}
