import type { paths } from "./schema";

export type OpenApiPaths = paths;

export class ApiError extends Error {
  status: number;
  title: string;
  detail: string;
  requestId?: string;

  constructor(status: number, title: string, detail: string, requestId?: string) {
    super(detail);
    this.status = status;
    this.title = title;
    this.detail = detail;
    this.requestId = requestId;
  }
}

const API_BASE = (import.meta.env.VITE_API_BASE_URL ?? "").replace(/\/+$/, "");

// ---------------------------------------------------------------------------
// Cold-start awareness. Free hosting puts the API to sleep; the first request
// can take up to a minute. Requests that are slow or hit a gateway error while
// the server wakes are retried, and the layout shows a notice meanwhile.
// ---------------------------------------------------------------------------
type WakeListener = (waking: boolean) => void;
const wakeListeners = new Set<WakeListener>();
let pendingSlow = 0;

function emitWaking(): void {
  const waking = pendingSlow > 0;
  wakeListeners.forEach((fn) => fn(waking));
}

export function subscribeServerWaking(fn: WakeListener): () => void {
  wakeListeners.add(fn);
  return () => {
    wakeListeners.delete(fn);
  };
}

const SLOW_REQUEST_MS = 4000;
const WAKE_RETRY_STATUSES = new Set([502, 503, 504]);
const MAX_WAKE_WAIT_MS = 90_000;

const sleep = (ms: number) => new Promise((resolve) => setTimeout(resolve, ms));

async function requestJson<T>(path: string, init?: RequestInit): Promise<T> {
  const started = Date.now();
  let markedSlow = false;
  const slowTimer = setTimeout(() => {
    markedSlow = true;
    pendingSlow += 1;
    emitWaking();
  }, SLOW_REQUEST_MS);

  try {
    let attempt = 0;
    for (;;) {
      attempt += 1;
      let res: Response;
      try {
        res = await fetch(`${API_BASE}${path}`, {
          ...init,
          headers: {
            "Content-Type": "application/json",
            ...(init?.headers ?? {}),
          },
        });
      } catch {
        if (Date.now() - started < MAX_WAKE_WAIT_MS) {
          await sleep(Math.min(2000 * attempt, 8000));
          continue;
        }
        throw new ApiError(
          0,
          "Network Error",
          "Unable to reach the backend API. Check your connection or try again in a minute.",
        );
      }

      // A 504 in our own error format comes from an API that is awake: the calculation took too long.
      const ownTimeout =
        res.status === 504 && (res.headers.get("content-type") ?? "").includes("application/problem+json");
      if (!ownTimeout && WAKE_RETRY_STATUSES.has(res.status) && Date.now() - started < MAX_WAKE_WAIT_MS) {
        await sleep(Math.min(2000 * attempt, 8000));
        continue;
      }

      if (!res.ok) {
        let title = `HTTP ${res.status}`;
        let detail = res.statusText || "Request failed";
        let requestId: string | undefined = res.headers.get("x-request-id") ?? undefined;
        try {
          const body = (await res.json()) as {
            title?: string;
            detail?: unknown;
            request_id?: string;
          };
          if (body.title) title = body.title;
          if (typeof body.detail === "string") detail = body.detail;
          if (body.request_id) requestId = body.request_id;
        } catch {
          // Ignore non-JSON error bodies
        }
        throw new ApiError(res.status, title, detail, requestId);
      }

      return (await res.json()) as T;
    }
  } finally {
    clearTimeout(slowTimer);
    if (markedSlow) {
      pendingSlow -= 1;
      emitWaking();
    }
  }
}

export interface RegionInfo {
  id: number;
  code: string;
  name: string;
  admin_level: string;
  weather_proxy: string;
  limitation_statement: string;
}

export interface CaseRow {
  week_start: string;
  reported_cases: number | null;
  is_interpolated: boolean;
  case_definition: string;
  source_id: string;
}

export interface WeatherRow {
  week_start: string;
  avg_temp: number;
  rainfall: number;
  humidity: number;
  is_interpolated: boolean;
  source_id: string;
}

export interface QualityYearRow {
  year: number;
  calendar_weeks: number;
  cases_missing_raw: number;
  cases_filled: number;
  cases_missing_after_fill: number;
  cases_outliers_flagged: number;
  weather_missing_raw: number;
  weather_filled: number;
  weather_outliers_flagged: number;
}

export interface QualityReport {
  region: string;
  temporal_resolution: string;
  case_definition: string;
  gap_fill_method: string;
  date_range: [string, string];
  total_calendar_weeks: number;
  observed_case_weeks: number;
  observed_weather_weeks: number;
  content_sha256: string;
  by_year: QualityYearRow[];
  longest_gaps_gt_2_weeks: Array<{
    variable: string;
    start_week: string;
    end_week: string;
    length_weeks: number;
  }>;
  weather_cross_check_noaa_ghcnd?: {
    station: string;
    temp_pearson_r: number;
    temp_overlap_weeks: number;
    rainfall_pearson_r: number;
  };
}

export interface LatestForecastResponse {
  run_id: string;
  forecast_origin: string | null;
  weather_mode: string | null;
  beta0: number | null;
  reporting_frac: number | null;
  code_version: string;
  params: Record<string, unknown>;
  forecasts: Array<{
    week_start: string;
    predicted_cases: number;
    lower: number | null;
    upper: number | null;
    risk_level: string;
  }>;
}

export interface CurrentRiskResponse {
  run_id: string;
  forecast_origin: string | null;
  risk_level: string;
  reasons: string[];
  growth_ratio: number | null;
  peak_capacity_ratio: number | null;
  capacity_per_week: number;
  is_heuristic: boolean;
}

export interface ForecastResponse {
  origin: string;
  weather_mode: "climatology" | "persistence" | "observed";
  weather_mode_label: string;
  is_hindcast: boolean;
  beta0: number;
  kappa_hat: number;
  risk_level: string;
  risk_reasons: string[];
  risk_growth_ratio: number;
  risk_peak_capacity_ratio: number;
  target_weeks: string[];
  predicted_cases: number[];
  error_bands: Array<{
    horizon: number;
    label: string;
    n_samples: number;
    lower: number | null;
    upper: number | null;
  }>;
  peak_status: "peak_found" | "peak_beyond_horizon" | "already_past_peak" | string;
  primary_peak_week: number;
  primary_peak_cases: number;
  burden_trapezoid: number;
  burden_simpson: number;
  burden_ode_cumulative: number;
  capacity_per_week: number;
  discrete_weeks_above_capacity: number;
  refined_weeks_above_capacity: number;
}

export interface ThresholdsResponse {
  status: string;
  beta0: number;
  t_opt_c: number;
  max_r0_squared: number;
  t_low_c: number | null;
  t_high_c: number | null;
}

export interface ScenarioResponse {
  origin: string;
  target_weeks: string[];
  baseline_cases: number[];
  scenario_cases: number[];
  baseline_peak_week: number;
  scenario_peak_week: number;
  baseline_burden_simpson: number;
  scenario_burden_simpson: number;
  peak_week_diff: number;
  peak_cases_diff: number;
  burden_simpson_diff: number;
}

export interface BacktestOriginItem {
  season: number;
  origin: string;
}

export interface BacktestCompareResponse {
  origin: string;
  weather_mode: string;
  is_hindcast: boolean;
  target_weeks: string[];
  predicted_cases: number[];
  actual_cases: Array<number | null>;
  persistence: number[];
  seasonal_naive: number[];
  mae: number | null;
  rmse: number | null;
  mean_relative_error_ge5: number | null;
}

export interface BacktestSummaryResponse {
  run_id: string;
  status: string;
  params: {
    verdict?: {
      headline_mode: string;
      verdict_label: string;
      summary_text: string;
      per_horizon: Array<{
        horizon: number;
        n_seasons: number;
        seasons_beating_both: number;
        mean_skill_vs_persistence: number;
        mean_skill_vs_seasonal_naive: number;
        beats_both_in_majority: boolean;
      }>;
    };
    seasons?: number[];
    n_origins?: number;
    risk_timeline?: Record<
      string,
      {
        actual_peak_week: string;
        actual_peak_cases: number;
        actual_capacity_crossing_week: string | null;
        first_fired: Record<string, string | null>;
        lead_to_peak_weeks: Record<string, number | null>;
        lead_to_capacity_weeks?: Record<string, number | null>;
        false_alarms_high_or_critical: number;
        n_origins: number;
      }
    >;
  };
  warning_skill?: Record<
    string,
    {
      window_weeks: number;
      hits: number;
      false_alarms: number;
      misses: number;
      correct_negatives: number;
      skipped_no_data: number;
      precision: number | null;
      recall: number | null;
      false_alarm_ratio: number | null;
    }
  > | null;
  season_holdout?: {
    mean_skill_vs_persistence: number;
    mean_skill_vs_seasonal_naive: number;
    per_season: Array<{
      season: number;
      skill_vs_persistence: number;
      skill_vs_seasonal_naive: number;
    }>;
  } | null;
  per_season_horizon: Array<{
    season: number;
    mode: string;
    horizon: number;
    n_eval: number;
    mae: number;
    rmse: number;
    mae_persistence: number;
    mae_seasonal_naive: number;
    skill_vs_persistence: number;
    skill_vs_seasonal_naive: number;
    mean_relative_error_ge5: number | null;
  }>;
}

// Read-only reference data changes only when the server re-runs its pipeline, so the shell and
// the pages share one in-flight request per path for a short time instead of refetching.
const GET_CACHE_MS = 60_000;
const getCache = new Map<string, { at: number; promise: Promise<unknown> }>();

function cachedGet<T>(path: string): Promise<T> {
  const hit = getCache.get(path);
  if (hit && Date.now() - hit.at < GET_CACHE_MS) return hit.promise as Promise<T>;
  const promise = requestJson<T>(path).catch((err: unknown) => {
    getCache.delete(path);
    throw err;
  });
  getCache.set(path, { at: Date.now(), promise });
  return promise;
}

export interface HealthResponse {
  status: string;
  database: string;
  code_version: string;
}

export type Level = "Normal" | "Elevated" | "High" | "Critical";
export type WarningState = "none" | "watch" | "alert" | "warning";
export type RegionCode = "sindh" | "kp" | "balochistan" | "punjab" | "islamabad";

export interface RegionalForecastPoint {
  week_start: string;
  weeks_ahead: number;
  cases: number;
  lower: number | null;
  upper: number | null;
  reported: number | null;
}

export interface RegionOutlook {
  region: RegionCode;
  name: string;
  /** "trial": the model runs, but expecting no cases was the better guess in the back-test. */
  basis: "model" | "trial";
  population: number;
  origin: string;
  current_cases: number;
  previous_cases: number | null;
  four_week_mean: number | null;
  previous_four_week_mean: number | null;
  cases_per_100k: number;
  same_season: { years: number; mean: number | null; last_year: number | null };
  highest_on_record: number;
  highest_week: string;
  limits: Record<Exclude<Level, "Normal">, number>;
  current_level: Level;
  expected_level: Level;
  possible_level: Level;
  trend: "increasing" | "decreasing" | "stable";
  warning: WarningState;
  /** Share of past forecast errors that would lift one of the next four weeks to High. */
  high_chance: number | null;
  first_week_high: string | null;
  peak_week: string | null;
  forecast: RegionalForecastPoint[];
}

export interface OutlookResponse {
  latest_week: string;
  days_since_week_end: number;
  interval: number;
  warning_window_weeks: number;
  alert_chance: number;
  level_percentiles: Record<Exclude<Level, "Normal">, number>;
  level_minimum: Record<Exclude<Level, "Normal">, number>;
  model: string;
  regions: RegionOutlook[];
  reference: ReferenceRegion[];
}

/** A region whose reports have too many gaps for a forecast: its last full season instead. */
export interface ReferenceRegion {
  region: RegionCode;
  name: string;
  population: number;
  last_reported_week: string | null;
  last_reported_cases: number | null;
  weeks_reported: number;
  weeks_in_run: number;
  last_season: {
    years_back: number;
    weeks: Array<{ week_start: string; reported_in: string; cases: number }>;
    typical_factor: [number, number] | null;
  } | null;
}

export interface RegionalForecastResponse extends RegionOutlook {
  recent: Array<{ week_start: string; cases: number | null }>;
  training_weeks: number;
}

export interface RegionalSeries {
  region: RegionCode;
  name: string;
  population: number;
  weeks: string[];
  cases: Array<number | null>;
  temperature: Array<number | null>;
  rainfall: Array<number | null>;
  humidity: Array<number | null>;
}

export type HorizonGroup = "1-4" | "5-8" | "9-12";
export interface ModelScore {
  n: number;
  mae: number;
  rmse: number;
  smape: number;
  bias: number;
  log_mae: number;
  mae_skill: number;
  log_skill: number;
}
export interface Confusion {
  hits: number;
  false_alarms: number;
  misses: number;
  correct_quiet: number;
  sensitivity: number | null;
  precision: number | null;
  false_alarm_rate: number | null;
}
export type ScoreTable = Record<HorizonGroup, Record<string, ModelScore>>;

export interface RegionalEvaluation {
  region: RegionCode;
  last_week: string;
  first_origin: string;
  test_start: string;
  interval: number;
  models: Record<string, string>;
  selected: string;
  validation_mean_log_skill: Record<string, number>;
  validation: ScoreTable;
  test: ScoreTable;
  all: ScoreTable;
  outbreak_weeks: Record<string, Omit<ModelScore, "mae_skill" | "log_skill">>;
  always_zero_mae: Record<HorizonGroup, number>;
  coverage: Record<HorizonGroup, { n: number; coverage: number | null }>;
  warnings: {
    weeks_checked: number;
    warning: Confusion;
    alert_or_warning: Confusion;
    any_signal: Confusion;
    current_level_only: Confusion;
    from_quiet_weeks: Record<"warning" | "alert_or_warning" | "any_signal", Confusion>;
    outbreak_starts: Array<{
      week_start: string;
      lead_weeks: Record<"warning" | "alert_or_warning" | "any_signal", number>;
    }>;
  };
  warning_history: Array<{
    week_start: string;
    warning: WarningState;
    current_level: Level;
    expected_level: Level;
    high_limit: number;
    peak_next_4: number | null;
    high_reached: boolean | null;
  }>;
  candidates: {
    labels: Record<string, string>;
    scores: Record<string, Record<"validation" | "test", { log_skill: number; mae_skill: number }>>;
    chosen_model: string;
    chosen_alert: number | null;
    locked_from: string;
  };
  host_vector: { failed_fits: number; all: ScoreTable } | null;
}

export interface DistrictsResponse {
  region: RegionCode;
  weeks: string[];
  week: string | null;
  districts: Array<{ name: string; shape: string; cases: number | null }>;
  karachi: { cases: number; population: number } | null;
}

export interface EnvironmentDay {
  date: string;
  temperature: number | null;
  temperature_min: number | null;
  temperature_max: number | null;
  rainfall: number | null;
  humidity: number | null;
  suitability: number | null;
}

export interface EnvironmentResponse {
  region: RegionCode;
  name: string;
  places: string[];
  normal_years: [number, number];
  observed: Array<{
    week_start: string;
    temperature: number | null;
    rainfall: number | null;
    humidity: number | null;
    temperature_normal: number;
    rainfall_normal: number;
    humidity_normal: number;
    suitability: number | null;
  }>;
  normals: Array<{ week: number; temperature: number; rainfall: number; humidity: number }>;
  forecast: { available: boolean; retrieved_at: string | null; places: string[]; days: EnvironmentDay[] };
  best_temperature: number;
  weather_test: Record<HorizonGroup, { seasonal_growth: number; with_weather: number }> | null;
}

export interface RegionalQuality {
  bulletins_read: number;
  bulletins_with_dengue_row: number;
  first_week: string;
  unbroken_run_start: string;
  last_week: string;
  weeks_without_dengue_row: string[];
  checksum_mismatches: Array<{ week_start: string; file: string; detail: string[] }>;
  punjab_zero_weeks_treated_as_missing: string[];
  opendengue_check: {
    months: number;
    nih_total: number;
    opendengue_total: number;
    monthly_correlation: number;
  } | null;
  district_weeks: Record<string, number>;
  karachi_weeks: string[];
  lab_weeks: number;
  regions: Record<
    RegionCode,
    { weeks_in_run: number; weeks_reported: number; weeks_missing: number; total_cases: number; max_cases: number | null }
  >;
}

export const api = {
  getOutlook: () => cachedGet<OutlookResponse>("/api/v1/regional/outlook"),
  getSeries: (region: RegionCode) => cachedGet<RegionalSeries>(`/api/v1/regional/series?region=${region}`),
  getEvaluation: (region: RegionCode) =>
    cachedGet<RegionalEvaluation>(`/api/v1/regional/evaluation?region=${region}`),
  getDistricts: (region: RegionCode, week?: string) =>
    cachedGet<DistrictsResponse>(`/api/v1/regional/districts?region=${region}${week ? `&week=${week}` : ""}`),
  getEnvironment: (region: RegionCode) =>
    requestJson<EnvironmentResponse>(`/api/v1/regional/environment?region=${region}`),
  getRegionalQuality: () => cachedGet<RegionalQuality>("/api/v1/regional/quality"),
  runRegionalForecast: (body: { region: RegionCode; origin?: string; horizon_weeks: number }) =>
    requestJson<RegionalForecastResponse>("/api/v1/regional/forecast", {
      method: "POST",
      body: JSON.stringify(body),
    }),
  getHealth: () => requestJson<HealthResponse>("/api/v1/health"),
  getRegions: () => cachedGet<RegionInfo[]>("/api/v1/regions"),
  getCases: () => cachedGet<CaseRow[]>("/api/v1/data/cases"),
  getWeather: () => cachedGet<WeatherRow[]>("/api/v1/data/weather"),
  getQuality: () => cachedGet<QualityReport>("/api/v1/data/quality"),
  getLatestForecast: () => cachedGet<LatestForecastResponse>("/api/v1/forecast/latest"),
  getCurrentRisk: () => cachedGet<CurrentRiskResponse>("/api/v1/risk/current"),
  postForecast: (body: {
    origin?: string;
    horizon_weeks: number;
    weather_mode: "climatology" | "persistence" | "observed";
    capacity_per_week: number;
  }) =>
    requestJson<ForecastResponse>("/api/v1/forecast", {
      method: "POST",
      body: JSON.stringify(body),
    }),
  postThresholds: (body: { beta0?: number; tol?: number }) =>
    requestJson<ThresholdsResponse>("/api/v1/thresholds", {
      method: "POST",
      body: JSON.stringify(body),
    }),
  postScenario: (body: {
    origin?: string;
    horizon_weeks: number;
    temp_delta_c: number;
    rain_scale: number;
    capacity_per_week: number;
  }) =>
    requestJson<ScenarioResponse>("/api/v1/scenario", {
      method: "POST",
      body: JSON.stringify(body),
    }),
  getBacktestSummary: () => cachedGet<BacktestSummaryResponse>("/api/v1/backtest/summary"),
  getBacktestOrigins: () => requestJson<BacktestOriginItem[]>("/api/v1/backtest/origins"),
  getBacktestCompare: (origin: string, weatherMode: string) =>
    requestJson<BacktestCompareResponse>(
      `/api/v1/backtest/compare?origin=${encodeURIComponent(origin)}&weather_mode=${encodeURIComponent(weatherMode)}`,
    ),
  postMethodInterpolationDengue: (runge_degree: number) =>
    requestJson<InterpolationDengueResponse>("/api/v1/methods/interpolation/dengue", {
      method: "POST",
      body: JSON.stringify({ runge_degree }),
    }),
  postMethodOdeCompare: (body: { origin?: string; horizon_weeks: number; beta0?: number }) =>
    requestJson<OdeCompareResponse>("/api/v1/methods/ode-compare", {
      method: "POST",
      body: JSON.stringify(body),
    }),
  postMethodGoldenDengue: (body: { train_end: string; tol: number }) =>
    requestJson<GoldenDengueResponse>("/api/v1/methods/golden-section/dengue", {
      method: "POST",
      body: JSON.stringify(body),
    }),
  postMethodThresholdsDemo: (body: { beta0?: number; tol: number }) =>
    requestJson<ThresholdsDemoResponse>("/api/v1/methods/thresholds-demo", {
      method: "POST",
      body: JSON.stringify(body),
    }),
  postMethodPeakBisection: (body: { origin?: string; horizon_weeks: number; tol: number }) =>
    requestJson<PeakBisectionResponse>("/api/v1/methods/peak-bisection", {
      method: "POST",
      body: JSON.stringify(body),
    }),
  postMethodIntegrationDengue: (body: {
    origin?: string;
    horizon_weeks: number;
    capacity_per_week: number;
  }) =>
    requestJson<IntegrationDengueResponse>("/api/v1/methods/integration/dengue", {
      method: "POST",
      body: JSON.stringify(body),
    }),
  getMethodErrorsWorked: (origin: string, weatherMode: string) =>
    requestJson<ErrorsWorkedResponse>(
      `/api/v1/methods/errors-worked?origin=${encodeURIComponent(origin)}&weather_mode=${encodeURIComponent(weatherMode)}`,
    ),
  getMethodMap: () => requestJson<MethodMapRow[]>("/api/v1/methods/map"),
};

export interface InterpolationDengueResponse {
  window_weeks: string[];
  stored_cases: Array<number | null>;
  is_interpolated: boolean[];
  linear_fill: number[];
  newton_fill: number[];
  scipy_linear_fill: number[];
  max_abs_diff_vs_scipy: number;
  divided_difference_table: number[][];
  runge: {
    degree: number;
    x_dense: number[];
    y_true: number[];
    y_newton_poly: number[];
    max_abs_error: number;
  };
}

export interface OdeCompareSeries {
  h: number;
  n_evals: number;
  max_abs_error: number;
  weekly_infected: number[];
}

export interface OdeCompareResponse {
  origin: string;
  t_weeks: number[];
  scipy_dop853_infected: number[];
  euler: OdeCompareSeries[];
  rk4: OdeCompareSeries[];
  euler_observed_order: number;
  rk4_observed_order: number;
  rk4_finest_abs_diff_vs_scipy: number;
}

export interface GoldenDengueResponse {
  train_end: string;
  beta0_opt: number;
  kappa_hat: number;
  sse_opt: number;
  n_evals: number;
  iterations: number;
  is_unimodal: boolean;
  n_local_minima: number;
  coarse_beta0: number[];
  coarse_sse: number[];
  scipy_grid_beta0: number;
  abs_diff_vs_grid: number;
  trace: Array<{
    iteration: number;
    a: number;
    b: number;
    c: number;
    d: number;
    error_c: number;
    error_d: number;
  }>;
}

export interface ThresholdRootDetail {
  newton_root: number;
  bisection_root: number;
  scipy_brentq_root: number;
  abs_diff_vs_scipy: number;
  newton_trace: Array<{ iteration: number; x: number; fx: number; dfx: number }>;
  bisection_trace: Array<{ iteration: number; mid: number; f_mid: number; width: number }>;
}

export interface ThresholdsDemoResponse {
  status: string;
  t_opt_c: number;
  max_r0_squared: number;
  t_low_c: number | null;
  t_high_c: number | null;
  temps: number[];
  r0_squared_minus_1: number[];
  lower: ThresholdRootDetail | null;
  upper: ThresholdRootDetail | null;
}

export interface BisectionTraceRow {
  iteration: number;
  week_low: number;
  week_high: number;
  mid: number;
  slope: number;
}

export interface PeakBisectionResponse {
  origin: string;
  status: string;
  peak_week: number;
  peak_cases: number;
  peak_at_knot: boolean;
  scipy_brentq_peak_week: number;
  abs_diff_vs_scipy: number;
  t_grid: number[];
  incidence: number[];
  slope: number[];
  trace: BisectionTraceRow[];
  prevalence: {
    status: string;
    peak_week: number;
    scipy_brentq_peak_week: number;
    abs_diff_vs_scipy: number;
    trace: BisectionTraceRow[];
  };
}

export interface IntegrationDengueResponse {
  origin: string;
  t_weekly: number[];
  weekly_incidence: number[];
  trapezoid_total: number;
  simpson_total: number;
  ode_cumulative_total: number;
  scipy_trapezoid: number;
  scipy_simpson: number;
  abs_diff_trapezoid: number;
  abs_diff_simpson: number;
  convergence: Array<{
    n_intervals: number;
    trapezoid_abs_err: number;
    simpson_abs_err: number;
  }>;
}

export interface ErrorsWorkedResponse {
  origin: string;
  weather_mode: string;
  mae: number | null;
  rmse: number | null;
  mean_relative_error_ge5: number | null;
  rows: Array<{
    horizon: number;
    target_week: string;
    actual: number | null;
    predicted: number;
    abs_error: number | null;
    sq_error: number | null;
    rel_error_ge5: number | null;
  }>;
}

export interface MethodMapRow {
  method: string;
  module: string;
  dashboard_use: string;
  code_file: string;
  test_file: string;
}
