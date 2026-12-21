"""CLI for database migrations, data loading, calibration, forecasting, and back-testing."""

from __future__ import annotations

import argparse
import logging

import pandas as pd
from alembic import command
from alembic.config import Config
from sqlalchemy import select

from dengue_ews.config import get_settings
from dengue_ews.data.build import build_canonical_dataset, build_weather_history
from dengue_ews.data.manifest import REPO_ROOT
from dengue_ews.db.loaders import (
    DEFAULT_WEATHER_HISTORY_CSV_PATH,
    DEFAULT_WEEKLY_CSV_PATH,
    fetch_weather_history,
    fetch_weekly_dataframe,
    load_processed_weekly_data,
    load_weather_history,
)
from dengue_ews.db.models import Region
from dengue_ews.db.persist import (
    persist_backtest_summary,
    persist_calibration_run,
    persist_forecast_run,
)
from dengue_ews.db.regional import load_regional_data
from dengue_ews.db.session import session_scope
from dengue_ews.forecast.backtest import (
    DEFAULT_BACKTEST_DIR,
    BacktestConfig,
    load_cached_backtest,
    run_backtest,
)
from dengue_ews.forecast.bands import compute_backtest_error_bands
from dengue_ews.forecast.forecaster import forecast, window_calibration_kwargs
from dengue_ews.forecast.regional_backtest import evaluate
from dengue_ews.forecast.risk import evaluate_risk_level
from dengue_ews.model.calibration import calibrate_beta0
from dengue_ews.model.traits import load_model_parameters

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
logger = logging.getLogger(__name__)


def cmd_migrate() -> None:
    """Run Alembic migrations up to head."""
    cfg = Config(str(REPO_ROOT / "alembic.ini"))
    migrations = REPO_ROOT / "src" / "dengue_ews" / "db" / "migrations"
    cfg.set_main_option("script_location", str(migrations))
    cfg.set_main_option("sqlalchemy.url", get_settings().database_url)
    command.upgrade(cfg, "head")
    logger.info("Alembic upgrade head completed")


def cmd_load_data() -> dict[str, int]:
    """Load provenance, region, and canonical weekly observations into PostgreSQL."""
    with session_scope() as session:
        stats = load_processed_weekly_data(session)
        if DEFAULT_WEATHER_HISTORY_CSV_PATH.exists():
            stats["weather_history_upserted"] = load_weather_history(session)
        stats.update(load_regional_data(session))
    logger.info("Loaded weekly data: %s", stats)
    return stats


def cmd_run_calibration(*, train_end: str | None = None, step_h: float = 0.25) -> str:
    """Run Golden Section calibration on DB data and persist the run."""
    with session_scope() as session:
        df = fetch_weekly_dataframe(session)
        if df.empty:
            raise RuntimeError("No weekly data in database; run load-data first")
        region = session.execute(
            select(Region).where(Region.code == "pakistan_national")
        ).scalar_one()

        valid_dates = df.loc[
            df["cases"].notna() & (~df["cases_is_interpolated"].astype(bool)), "week_start"
        ]
        t_end = (
            pd.to_datetime(train_end).date()
            if train_end is not None
            else pd.to_datetime(valid_dates.iloc[-1]).date()
        )
        params = load_model_parameters()
        win = window_calibration_kwargs(params)
        hist = df.loc[pd.to_datetime(df["week_start"]).dt.date <= t_end]
        cal = calibrate_beta0(
            hist, base_params=params, train_end=str(t_end), step_h=step_h, **win
        )
        t_start = (pd.to_datetime(t_end) - pd.Timedelta(weeks=int(win["window_weeks"]))).date()
        run_id = f"cal_{t_end.isoformat()}"
        persist_calibration_run(
            session,
            run_id=run_id,
            region_id=region.id,
            cal=cal,
            step_h=step_h,
            train_start=t_start,
            train_end=t_end,
        )
    logger.info("Persisted calibration run %s (beta0=%.6f)", run_id, cal.beta0)
    return run_id


def cmd_run_backtest() -> str:
    """Run or load cached chronological back-test and persist summary metrics."""
    with session_scope() as session:
        df = fetch_weekly_dataframe(session)
        if df.empty:
            raise RuntimeError("No weekly data in database; run load-data first")
        region = session.execute(
            select(Region).where(Region.code == "pakistan_national")
        ).scalar_one()
        payload = run_backtest(
            df,
            config=BacktestConfig(),
            cache_dir=DEFAULT_BACKTEST_DIR,
            weather_history=fetch_weather_history(session),
            n_workers=get_settings().backtest_workers,
        )
        run_id = f"bt_{payload['config_hash'][:12]}"
        persist_backtest_summary(
            session, run_id=run_id, region_id=region.id, backtest_payload=payload
        )
    logger.info("Persisted backtest run %s", run_id)
    return run_id


def cmd_run_forecast(*, origin: str | None = None, horizon_weeks: int = 12) -> str:
    """Run forecast from origin (default latest valid case week) and persist."""
    with session_scope() as session:
        df = fetch_weekly_dataframe(session)
        if df.empty:
            raise RuntimeError("No weekly data in database; run load-data first")
        region = session.execute(
            select(Region).where(Region.code == "pakistan_national")
        ).scalar_one()
        valid_dates = df.loc[
            df["cases"].notna() & (~df["cases_is_interpolated"].astype(bool)), "week_start"
        ]
        origin_str = origin or str(valid_dates.iloc[-1])
        fc = forecast(
            df,
            origin=origin_str,
            horizon_weeks=horizon_weeks,
            weather_mode="climatology",
            weather_history=fetch_weather_history(session),
        )

        # Attach empirical back-test error range if cached back-test exists
        bands = None
        bt_payload = load_cached_backtest(BacktestConfig(), DEFAULT_BACKTEST_DIR)
        if bt_payload is not None:
            clim_recs = [r for r in bt_payload["records"] if r["mode"] == "climatology"]
            bands = compute_backtest_error_bands(
                clim_recs, origin=origin_str, predicted_cases=fc.predicted_cases.tolist()
            )

        origin_row = df.loc[df["week_start"] == origin_str].iloc[0]
        risk = evaluate_risk_level(
            current_cases=float(origin_row["cases"]),
            predicted_cases=fc.predicted_cases,
            current_temp_c=float(origin_row["avg_temp"]),
            t_low_c=fc.thresholds.t_low_c,
            t_high_c=fc.thresholds.t_high_c,
        )
        run_id = f"fc_{origin_str}_h{horizon_weeks}_{fc.weather_mode}"
        persist_forecast_run(
            session,
            run_id=run_id,
            region_id=region.id,
            fc=fc,
            bands=bands,
            risk=risk,
        )
    logger.info("Persisted forecast run %s (risk=%s)", run_id, risk.level)
    return run_id


def cmd_evaluate_regional() -> None:
    """Back-test the regional forecasts and warnings and write evaluation.json."""
    payload = evaluate()
    logger.info(
        "Regional evaluation up to %s, validation skill %s",
        payload["last_week"],
        payload["validation_mean_log_skill"],
    )


def cmd_bootstrap() -> None:
    """Run data build (if needed) -> migrate -> load-data -> calibration -> backtest -> forecast."""
    if not DEFAULT_WEEKLY_CSV_PATH.exists():
        logger.info("Processed weekly dataset missing; building from data/raw ...")
        build_canonical_dataset()
    if not DEFAULT_WEATHER_HISTORY_CSV_PATH.exists():
        logger.info("Weekly weather history missing; building from data/raw ...")
        build_weather_history()
    cmd_migrate()
    cmd_load_data()
    cmd_run_calibration()
    cmd_run_backtest()
    cmd_run_forecast()
    logger.info("Bootstrap complete")


def main() -> None:
    """CLI entrypoint."""
    parser = argparse.ArgumentParser(prog="python -m dengue_ews.cli")
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("migrate")
    sub.add_parser("load-data")

    p_cal = sub.add_parser("run-calibration")
    p_cal.add_argument("--train-end", default=None)
    p_cal.add_argument("--step-h", type=float, default=0.25)

    p_fc = sub.add_parser("run-forecast")
    p_fc.add_argument("--origin", default=None)
    p_fc.add_argument("--horizon", type=int, default=12)

    sub.add_parser("run-backtest")
    sub.add_parser("evaluate-regional")
    sub.add_parser("bootstrap")

    args = parser.parse_args()
    if args.command == "migrate":
        cmd_migrate()
    elif args.command == "load-data":
        cmd_load_data()
    elif args.command == "run-calibration":
        cmd_run_calibration(train_end=args.train_end, step_h=args.step_h)
    elif args.command == "run-forecast":
        cmd_run_forecast(origin=args.origin, horizon_weeks=args.horizon)
    elif args.command == "run-backtest":
        cmd_run_backtest()
    elif args.command == "evaluate-regional":
        cmd_evaluate_regional()
    elif args.command == "bootstrap":
        cmd_bootstrap()


if __name__ == "__main__":
    main()
