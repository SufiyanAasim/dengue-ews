"""Forecasting, back-testing, error bands, risk rules, and verdict generation."""

from dengue_ews.forecast.backtest import (
    BacktestConfig,
    identify_outbreak_seasons,
    run_ablations,
    run_backtest,
    select_backtest_origins,
)
from dengue_ews.forecast.bands import ErrorBand, compute_backtest_error_bands
from dengue_ews.forecast.baselines import persistence_forecast, seasonal_naive_forecast
from dengue_ews.forecast.forecaster import ForecastResult, WeatherMode, forecast
from dengue_ews.forecast.risk import (
    RiskAssessment,
    RiskLevel,
    RiskRules,
    evaluate_risk_level,
    evaluate_risk_timeline,
    load_risk_rules,
)
from dengue_ews.forecast.verdict import HorizonVerdict, VerdictReport, generate_verdict

__all__ = [
    "BacktestConfig",
    "ErrorBand",
    "ForecastResult",
    "HorizonVerdict",
    "RiskAssessment",
    "RiskLevel",
    "RiskRules",
    "VerdictReport",
    "WeatherMode",
    "compute_backtest_error_bands",
    "evaluate_risk_level",
    "evaluate_risk_timeline",
    "forecast",
    "generate_verdict",
    "identify_outbreak_seasons",
    "load_risk_rules",
    "persistence_forecast",
    "run_ablations",
    "run_backtest",
    "seasonal_naive_forecast",
    "select_backtest_origins",
]
