"""Unit conversions for the ODE solver clock in weeks (Decision D13)."""

from __future__ import annotations

DAYS_PER_WEEK: float = 7.0


def per_day_to_per_week(rate_per_day: float) -> float:
    """Convert a per-day rate (1/day) to a per-week rate (1/week) by multiplying by 7."""
    if rate_per_day < 0.0:
        raise ValueError(f"Rate must be non-negative, got {rate_per_day}")
    return float(rate_per_day) * DAYS_PER_WEEK


def days_to_weeks(duration_days: float) -> float:
    """Convert a duration in days (e.g. EIP tau) to weeks by dividing by 7."""
    if duration_days < 0.0:
        raise ValueError(f"Duration must be non-negative, got {duration_days}")
    return float(duration_days) / DAYS_PER_WEEK
