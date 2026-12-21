"""Chronological rolling-origin back-test runner, caching, and D6 ablations."""

from __future__ import annotations

import hashlib
import json
import logging
import multiprocessing as mp
import time
from collections.abc import Sequence
from dataclasses import asdict, dataclass, replace
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

from dengue_ews import __version__ as CODE_VERSION
from dengue_ews.data.manifest import REPO_ROOT
from dengue_ews.forecast.bands import compute_backtest_error_bands
from dengue_ews.forecast.baselines import persistence_forecast, seasonal_naive_forecast
from dengue_ews.forecast.forecaster import (
    CalibrationMode,
    WeatherMode,
    WindowCalibrationConfig,
    forecast,
)
from dengue_ews.forecast.risk import (
    RiskRules,
    evaluate_risk_level,
    evaluate_risk_timeline,
    evaluate_warning_skill,
    load_risk_rules,
)
from dengue_ews.forecast.verdict import VerdictReport, generate_verdict
from dengue_ews.model.traits import load_model_parameters
from dengue_ews.numerics.errors import mae, relative_error, rmse

logger = logging.getLogger(__name__)

DEFAULT_BACKTEST_DIR = REPO_ROOT / "data" / "processed" / "backtests"


@dataclass(frozen=True)
class BacktestConfig:
    """Configuration for chronological expanding-window back-testing."""

    horizon_weeks: int = 12
    min_train_obs: int = 12
    min_season_obs: int = 10
    min_season_peak: float = 100.0
    step_h: float = 0.25
    tol: float = 1e-4
    n_scan: int = 25
    beta0_bounds: tuple[float, float] = (0.05, 3.0)
    weather_modes: tuple[WeatherMode, ...] = ("climatology", "persistence", "observed")
    kappa_r: float = 0.0
    lag_weeks: int = 2
    humidity_kappa: float = 0.0
    capacity: float = 500.0
    calibration_mode: CalibrationMode = "window"
    window_weeks: int = 8
    window_decay: float = 0.4
    prior_r0_squared: float = 0.4
    prior_weight: float = 0.03
    half_range_log: float = 1.2
    climatology_years: int = 10

    def window_config(self) -> WindowCalibrationConfig:
        """Recent-window calibration settings carried by this configuration."""
        return WindowCalibrationConfig(
            window_weeks=self.window_weeks,
            decay=self.window_decay,
            prior_r0_squared=self.prior_r0_squared,
            prior_weight=self.prior_weight,
            half_range_log=self.half_range_log,
            climatology_years=self.climatology_years,
        )

    def config_hash(self, data_fingerprint: str) -> str:
        """Compute deterministic SHA-256 hash of configuration + data fingerprint."""
        payload = {
            **asdict(self),
            "code_version": CODE_VERSION,
            "data_fingerprint": data_fingerprint,
        }
        raw = json.dumps(payload, sort_keys=True).encode("utf-8")
        return hashlib.sha256(raw).hexdigest()


def identify_outbreak_seasons(
    table: pd.DataFrame,
    *,
    min_season_obs: int = 10,
    min_season_peak: float = 100.0,
) -> list[int]:
    """Identify outbreak season ISO years with sufficient observations and epidemic peak."""
    df = table.copy()
    df["_ws"] = pd.to_datetime(df["week_start"])
    df["_iso_year"] = df["_ws"].dt.isocalendar().year.astype(int)
    df["_valid"] = df["cases"].notna() & (~df["cases_is_interpolated"].astype(bool))

    seasons: list[int] = []
    for yr, grp in df.groupby("_iso_year"):
        valid = grp.loc[grp["_valid"], "cases"].astype(float)
        if len(valid) >= min_season_obs and float(valid.max()) >= min_season_peak:
            seasons.append(int(yr))
    return sorted(seasons)


def select_backtest_origins(
    table: pd.DataFrame,
    config: BacktestConfig,
) -> list[tuple[int, str]]:
    """Select chronological (season, origin_week_start) pairs with no look-ahead."""
    df = table.copy()
    df["_ws"] = pd.to_datetime(df["week_start"])
    df = df.sort_values("_ws").reset_index(drop=True)
    df["_iso_year"] = df["_ws"].dt.isocalendar().year.astype(int)
    df["_valid_case"] = df["cases"].notna() & (~df["cases_is_interpolated"].astype(bool))

    seasons = identify_outbreak_seasons(
        df,
        min_season_obs=config.min_season_obs,
        min_season_peak=config.min_season_peak,
    )
    ws_to_idx = {ts: idx for idx, ts in enumerate(df["_ws"])}
    origins: list[tuple[int, str]] = []

    for yr in seasons:
        s_rows = df.loc[(df["_iso_year"] == yr) & df["_valid_case"]]
        for _, row in s_rows.iterrows():
            o_ts = pd.to_datetime(row["week_start"])
            prior_valid = int(df.loc[df["_ws"] <= o_ts, "_valid_case"].sum())
            if prior_valid < config.min_train_obs:
                continue

            # Ensure at least 1 valid future target and observed weather for horizon
            has_future_target = False
            has_full_weather = True
            for h in range(1, config.horizon_weeks + 1):
                tw = o_ts + pd.Timedelta(weeks=h)
                if tw not in ws_to_idx:
                    has_full_weather = False
                    break
                t_row = df.iloc[ws_to_idx[tw]]
                if not np.isfinite(float(t_row["avg_temp"])) or not np.isfinite(
                    float(t_row["rainfall"])
                ):
                    has_full_weather = False
                    break
                if bool(t_row["_valid_case"]):
                    has_future_target = True

            if has_future_target and has_full_weather:
                origins.append((yr, str(o_ts.date())))
    return origins


def _run_origin_worker(
    args: tuple[pd.DataFrame, int, str, BacktestConfig, RiskRules, pd.DataFrame | None],
) -> dict[str, Any]:
    """Worker function for multiprocessing back-test execution at one origin."""
    table, season, origin_str, cfg, rules, weather_history = args
    base_params = load_model_parameters()
    params = replace(
        base_params,
        kappa_r=cfg.kappa_r,
        lag_weeks=cfg.lag_weeks,
        humidity_kappa=cfg.humidity_kappa,
    )

    ws_all = pd.to_datetime(table["week_start"])
    origin_ts = pd.to_datetime(origin_str)
    lookup = table.assign(_ws=ws_all).set_index("_ws")

    pers_preds = persistence_forecast(table, origin=origin_str, horizon_weeks=cfg.horizon_weeks)
    sn_preds = seasonal_naive_forecast(table, origin=origin_str, horizon_weeks=cfg.horizon_weeks)

    origin_row = lookup.loc[origin_ts]
    if isinstance(origin_row, pd.DataFrame):
        origin_row = origin_row.iloc[0]
    current_cases = float(origin_row["cases"])
    current_temp = float(origin_row["avg_temp"])

    records: list[dict[str, Any]] = []
    origin_meta: dict[str, Any] = {
        "season": season,
        "origin": origin_str,
        "current_cases": current_cases,
    }

    shared_cal = None
    for mode in cfg.weather_modes:
        fc = forecast(
            table,
            origin=origin_str,
            horizon_weeks=cfg.horizon_weeks,
            weather_mode=mode,
            base_params=params,
            beta0_bounds=cfg.beta0_bounds,
            n_scan=cfg.n_scan,
            tol=cfg.tol,
            step_h=cfg.step_h,
            capacity=cfg.capacity,
            precomputed_calibration=shared_cal,
            calibration_mode=cfg.calibration_mode,
            window_config=cfg.window_config(),
            weather_history=weather_history,
        )
        if shared_cal is None:
            shared_cal = fc.calibration
        assert fc.train_end <= fc.origin

        if mode == "climatology":
            risk = evaluate_risk_level(
                current_cases=current_cases,
                predicted_cases=fc.predicted_cases,
                current_temp_c=current_temp,
                t_low_c=fc.thresholds.t_low_c,
                t_high_c=fc.thresholds.t_high_c,
                rules=rules,
            )
            origin_meta["beta0"] = float(fc.calibration.beta0)
            origin_meta["kappa_hat"] = float(fc.calibration.kappa_hat)
            origin_meta["rho"] = fc.calibration.rho
            origin_meta["calibration_mode"] = fc.calibration.mode
            origin_meta["risk_level"] = risk.level
            origin_meta["risk_growth_ratio"] = risk.growth_ratio
            origin_meta["risk_peak_capacity_ratio"] = risk.peak_capacity_ratio
            origin_meta["pred_peak_week_offset"] = fc.peaks.primary_peak_week
            origin_meta["pred_peak_cases"] = fc.peaks.primary_peak_cases
            origin_meta["pred_burden_simpson"] = fc.burden.total_cases_simpson

        actuals: list[float | None] = []
        for h in range(1, cfg.horizon_weeks + 1):
            tw = origin_ts + pd.Timedelta(weeks=h)
            act_val: float | None = None
            if tw in lookup.index:
                t_row = lookup.loc[tw]
                if isinstance(t_row, pd.DataFrame):
                    t_row = t_row.iloc[0]
                if pd.notna(t_row["cases"]) and not bool(t_row["cases_is_interpolated"]):
                    act_val = float(t_row["cases"])
            actuals.append(act_val)
            records.append(
                {
                    "season": season,
                    "origin": origin_str,
                    "train_end": str(fc.train_end.date()),
                    "mode": mode,
                    "is_hindcast": fc.is_hindcast,
                    "horizon": h,
                    "target_week": str(tw.date()),
                    "actual": act_val,
                    "predicted": float(fc.predicted_cases[h - 1]),
                    "persistence": float(pers_preds[h - 1]),
                    "seasonal_naive": float(sn_preds[h - 1]),
                }
            )

    return {"origin_meta": origin_meta, "records": records}


def _compute_metrics_summary(
    records: Sequence[dict[str, Any]],
    config: BacktestConfig,
) -> list[dict[str, Any]]:
    """Compute per-season, per-horizon, per-mode MAE, RMSE, relative error (>=5), and skill."""
    df = pd.DataFrame(records)
    df_valid = df.loc[df["actual"].notna()].copy()
    summary: list[dict[str, Any]] = []

    for (season, mode, horizon), grp in df_valid.groupby(["season", "mode", "horizon"]):
        y_true = grp["actual"].to_numpy(dtype=np.float64)
        y_pred = grp["predicted"].to_numpy(dtype=np.float64)
        y_pers = grp["persistence"].to_numpy(dtype=np.float64)
        y_sn = grp["seasonal_naive"].to_numpy(dtype=np.float64)

        mae_m = mae(y_true, y_pred)
        rmse_m = rmse(y_true, y_pred)
        mae_p = mae(y_true, y_pers)
        mae_sn = mae(y_true, y_sn)

        skill_p = 1.0 - (mae_m / mae_p) if mae_p > 0.0 else 0.0
        skill_sn = 1.0 - (mae_m / mae_sn) if mae_sn > 0.0 else 0.0

        ge5_mask = y_true >= 5.0
        if np.any(ge5_mask):
            rel = relative_error(y_true[ge5_mask], y_pred[ge5_mask], zero_policy="raise")
            mean_rel: float | None = float(np.mean(rel))
            n_ge5 = int(np.sum(ge5_mask))
        else:
            mean_rel = None
            n_ge5 = 0

        summary.append(
            {
                "season": int(season),
                "mode": str(mode),
                "horizon": int(horizon),
                "n_eval": int(len(y_true)),
                "mae": mae_m,
                "rmse": rmse_m,
                "mae_persistence": mae_p,
                "mae_seasonal_naive": mae_sn,
                "skill_vs_persistence": skill_p,
                "skill_vs_seasonal_naive": skill_sn,
                "mean_relative_error_ge5": mean_rel,
                "n_ge5": n_ge5,
            }
        )
    summary.sort(key=lambda r: (r["mode"], r["season"], r["horizon"]))
    return summary


_FINGERPRINT_COLUMNS = (
    "week_start",
    "cases",
    "cases_is_interpolated",
    "avg_temp",
    "rainfall",
    "humidity",
    "weather_is_interpolated",
)


def data_fingerprint(table: pd.DataFrame, weather_history: pd.DataFrame | None = None) -> str:
    """SHA-256 of the modelling columns only.

    Source-id labels differ between the processed CSV and the database copy, so
    they are left out: the same numbers then reuse the same cached back-test.
    """
    cols = [c for c in _FINGERPRINT_COLUMNS if c in table.columns]
    frame = table[cols].copy()
    frame["week_start"] = frame["week_start"].astype(str)
    data_bytes = frame.to_csv(index=False, lineterminator="\n").encode("utf-8")
    if weather_history is not None:
        hist = weather_history[["week_start", "avg_temp", "rainfall", "humidity"]].copy()
        hist["week_start"] = hist["week_start"].astype(str)
        data_bytes += hist.to_csv(index=False, lineterminator="\n").encode("utf-8")
    return hashlib.sha256(data_bytes).hexdigest()


def _config_as_json(cfg: BacktestConfig) -> dict[str, Any]:
    """Return the configuration as it is stored in a back-test payload."""
    return json.loads(json.dumps(asdict(cfg)))  # type: ignore[no-any-return]


def load_cached_backtest(
    config: BacktestConfig | None = None,
    cache_dir: Path = DEFAULT_BACKTEST_DIR,
) -> dict[str, Any] | None:
    """Load the newest cached back-test run with exactly this configuration.

    Ablation runs write caches to the same folder, so picking the newest file
    alone could serve an experiment instead of the default model.
    """
    wanted = _config_as_json(BacktestConfig() if config is None else config)
    files = sorted(cache_dir.glob("backtest_*.json"), key=lambda f: f.stat().st_mtime)
    for path in reversed(files):
        try:
            payload = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            continue
        if payload.get("code_version") == CODE_VERSION and payload.get("config") == wanted:
            return payload  # type: ignore[no-any-return]
    return None


def run_backtest(
    table: pd.DataFrame,
    *,
    config: BacktestConfig | None = None,
    cache_dir: Path = DEFAULT_BACKTEST_DIR,
    n_workers: int | None = None,
    force: bool = False,
    rules: RiskRules | None = None,
    weather_history: pd.DataFrame | None = None,
) -> dict[str, Any]:
    """Run or load cached chronological rolling-origin back-test."""
    cfg = BacktestConfig() if config is None else config
    r_rules = load_risk_rules() if rules is None else rules

    data_fp = data_fingerprint(table, weather_history)
    cfg_hash = cfg.config_hash(data_fp)
    cache_dir.mkdir(parents=True, exist_ok=True)
    cache_path = cache_dir / f"backtest_{CODE_VERSION}_{cfg_hash[:12]}.json"

    if cache_path.exists() and not force:
        logger.info("Loading cached back-test from %s", cache_path)
        return json.loads(cache_path.read_text(encoding="utf-8"))  # type: ignore[no-any-return]

    t0 = time.perf_counter()
    origins = select_backtest_origins(table, cfg)
    tasks = [(table, season, o_str, cfg, r_rules, weather_history) for season, o_str in origins]

    workers = max(1, min((mp.cpu_count() or 2) - 1, len(tasks))) if n_workers is None else n_workers
    if workers <= 1 or len(tasks) <= 1:
        results = [_run_origin_worker(t) for t in tasks]
    else:
        with mp.Pool(processes=workers) as pool:
            results = pool.map(_run_origin_worker, tasks)

    origin_metas = [r["origin_meta"] for r in results]
    records = [rec for r in results for rec in r["records"]]

    summary = _compute_metrics_summary(records, cfg)
    seasons = sorted({int(s) for s, _ in origins})
    risk_timeline = evaluate_risk_timeline(origin_metas, table, seasons=seasons, rules=r_rules)
    warning_skill = evaluate_warning_skill(origin_metas, table, rules=r_rules)
    verdict: VerdictReport = generate_verdict(
        summary, headline_mode="climatology", max_horizon=cfg.horizon_weeks
    )

    # Compute causal error bands at the final origin for demonstration & verification
    final_origin = origins[-1][1] if origins else None
    sample_bands: list[dict[str, Any]] = []
    if final_origin is not None:
        clim_recs = [r for r in records if r["mode"] == "climatology"]
        last_preds = [
            r["predicted"] for r in clim_recs if r["origin"] == final_origin
        ]
        if len(last_preds) == cfg.horizon_weeks:
            bands = compute_backtest_error_bands(
                clim_recs, origin=final_origin, predicted_cases=last_preds
            )
            sample_bands = [asdict(b) for b in bands]

    elapsed = time.perf_counter() - t0
    logger.info(
        "Back-test completed %d origins in %.2fs (workers=%d)",
        len(origins),
        elapsed,
        workers,
    )

    cfg_dict = _config_as_json(cfg)

    payload: dict[str, Any] = {
        "code_version": CODE_VERSION,
        "config_hash": cfg_hash,
        "config": cfg_dict,
        "runtime_seconds": round(elapsed, 3),
        "n_workers": workers,
        "seasons": seasons,
        "n_origins": len(origins),
        "origin_summaries": origin_metas,
        "records": records,
        "per_season_horizon": summary,
        "risk_timeline": {str(k): v for k, v in risk_timeline.items()},
        "warning_skill": warning_skill,
        "verdict": {
            "headline_mode": verdict.headline_mode,
            "verdict_label": verdict.verdict_label,
            "summary_text": verdict.summary_text,
            "per_horizon": [asdict(hv) for hv in verdict.per_horizon],
        },
        "final_origin_error_bands": sample_bands,
    }
    cache_path.write_text(json.dumps(payload, indent=2), encoding="utf-8", newline="\n")
    return payload


def run_ablations(
    table: pd.DataFrame,
    *,
    cache_dir: Path = DEFAULT_BACKTEST_DIR,
    n_workers: int | None = None,
    force: bool = False,
    weather_history: pd.DataFrame | None = None,
) -> dict[str, Any]:
    """Evaluate D6 rainfall and humidity ablations on out-of-sample climatology MAE."""
    variants = {
        "baseline_off": BacktestConfig(kappa_r=0.0, humidity_kappa=0.0),
        "rainfall_on": BacktestConfig(kappa_r=0.5, lag_weeks=2, humidity_kappa=0.0),
        "humidity_on": BacktestConfig(kappa_r=0.0, humidity_kappa=0.5),
    }
    out: dict[str, Any] = {}
    for name, cfg in variants.items():
        res = run_backtest(
            table,
            config=cfg,
            cache_dir=cache_dir,
            n_workers=n_workers,
            force=force,
            weather_history=weather_history,
        )
        clim_rows = [r for r in res["per_season_horizon"] if r["mode"] == "climatology"]
        mean_mae = float(np.mean([r["mae"] for r in clim_rows])) if clim_rows else float("nan")
        mean_rmse = float(np.mean([r["rmse"] for r in clim_rows])) if clim_rows else float("nan")
        out[name] = {
            "mean_climatology_mae": mean_mae,
            "mean_climatology_rmse": mean_rmse,
            "config_hash": res["config_hash"],
            "runtime_seconds": res["runtime_seconds"],
        }

    base_mae = out["baseline_off"]["mean_climatology_mae"]
    out["decisions"] = {
        "keep_rainfall": bool(out["rainfall_on"]["mean_climatology_mae"] < base_mae),
        "keep_humidity": bool(out["humidity_on"]["mean_climatology_mae"] < base_mae),
    }
    return out
