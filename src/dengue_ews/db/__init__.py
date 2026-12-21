"""Database package: SQLAlchemy 2.0 models, session, loaders, and run persistence."""

from dengue_ews.db.base import Base
from dengue_ews.db.loaders import (
    fetch_weekly_dataframe,
    load_data_sources_and_region,
    load_processed_weekly_data,
)
from dengue_ews.db.models import (
    BurdenResultRow,
    CalibrationTrace,
    DataSource,
    DengueCase,
    ErrorMetric,
    ForecastRow,
    ModelRun,
    PeakResult,
    Region,
    ThresholdResult,
    WeatherData,
)
from dengue_ews.db.persist import (
    persist_backtest_summary,
    persist_calibration_run,
    persist_forecast_run,
)
from dengue_ews.db.session import create_db_engine, get_session_factory, session_scope

__all__ = [
    "Base",
    "BurdenResultRow",
    "CalibrationTrace",
    "DataSource",
    "DengueCase",
    "ErrorMetric",
    "ForecastRow",
    "ModelRun",
    "PeakResult",
    "Region",
    "ThresholdResult",
    "WeatherData",
    "create_db_engine",
    "fetch_weekly_dataframe",
    "get_session_factory",
    "load_data_sources_and_region",
    "load_processed_weekly_data",
    "persist_backtest_summary",
    "persist_calibration_run",
    "persist_forecast_run",
    "session_scope",
]
