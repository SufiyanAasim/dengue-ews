"""Temperature-dependent Aedes aegypti & DENV traits with analytic derivatives (Mordecai 2017)."""

from __future__ import annotations

from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path
from typing import Any

import numpy as np
import yaml  # type: ignore[import-untyped]

from dengue_ews.model.units import days_to_weeks, per_day_to_per_week

DEFAULT_PARAMS_PATH = Path(__file__).resolve().with_name("params.yaml")


@dataclass(frozen=True)
class BriereParams:
    """Briere thermal curve: c * T * (T - T0) * sqrt(Tm - T) on (T0, Tm)."""

    c: float
    T0: float
    Tm: float


@dataclass(frozen=True)
class QuadraticParams:
    """Quadratic thermal curve: c * (T - T0) * (T - Tm) on (T0, Tm) with c < 0."""

    c: float
    T0: float
    Tm: float


@dataclass(frozen=True)
class ModelParameters:
    """Loaded fixed and fitted parameters for the host-vector dengue model."""

    population_nh: float
    seed_i0: float
    gamma_per_week: float
    a_params: BriereParams
    b_params: BriereParams
    c_params: BriereParams
    pdr_params: BriereParams
    lf_params: QuadraticParams
    kappa_r: float
    r_half_mm_week: float
    lag_weeks: int
    beta0: float
    humidity_kappa: float = 0.0
    humidity_half: float = 60.0


@lru_cache(maxsize=4)
def load_model_parameters(path: Path = DEFAULT_PARAMS_PATH) -> ModelParameters:
    """Load model parameters from params.yaml and convert per-day rates to per-week (D13)."""
    raw: dict[str, Any] = yaml.safe_load(path.read_text(encoding="utf-8"))
    tt = raw["thermal_traits"]
    gamma_day = float(raw["human"]["gamma_per_day"]["value"])
    return ModelParameters(
        population_nh=float(raw["study"]["population_nh"]["value"]),
        seed_i0=float(raw["study"]["seed_i0"]["value"]),
        gamma_per_week=per_day_to_per_week(gamma_day),
        a_params=BriereParams(
            c=float(tt["biting_rate_a"]["c"]),
            T0=float(tt["biting_rate_a"]["T0"]),
            Tm=float(tt["biting_rate_a"]["Tm"]),
        ),
        b_params=BriereParams(
            c=float(tt["transmission_prob_b"]["c"]),
            T0=float(tt["transmission_prob_b"]["T0"]),
            Tm=float(tt["transmission_prob_b"]["Tm"]),
        ),
        c_params=BriereParams(
            c=float(tt["infection_prob_c"]["c"]),
            T0=float(tt["infection_prob_c"]["T0"]),
            Tm=float(tt["infection_prob_c"]["Tm"]),
        ),
        pdr_params=BriereParams(
            c=float(tt["pdr"]["c"]),
            T0=float(tt["pdr"]["T0"]),
            Tm=float(tt["pdr"]["Tm"]),
        ),
        lf_params=QuadraticParams(
            c=float(tt["lifespan_lf"]["c"]),
            T0=float(tt["lifespan_lf"]["T0"]),
            Tm=float(tt["lifespan_lf"]["Tm"]),
        ),
        kappa_r=float(raw["rainfall_forcing"]["kappa_r"]["value"]),
        r_half_mm_week=float(raw["rainfall_forcing"]["r_half_mm_week"]["value"]),
        lag_weeks=int(raw["rainfall_forcing"]["lag_weeks"]["value"]),
        beta0=float(raw["calibration"]["beta0"]["value"]),
    )


def briere_and_deriv(temp_c: float, p: BriereParams) -> tuple[float, float]:
    """Evaluate Briere function and its analytic d/dT, returning (0, 0) outside (T0, Tm)."""
    if temp_c <= p.T0 or temp_c >= p.Tm:
        return 0.0, 0.0
    rem = p.Tm - temp_c
    sq = float(np.sqrt(rem))
    diff = temp_c - p.T0
    val = p.c * temp_c * diff * sq
    # d/dT [c * T * (T - T0) * (Tm - T)^(1/2)]
    dval = p.c * (
        (2.0 * temp_c - p.T0) * sq - (temp_c * diff) / (2.0 * sq)
    )
    return float(val), float(dval)


def quadratic_and_deriv(temp_c: float, p: QuadraticParams) -> tuple[float, float]:
    """Evaluate quadratic thermal curve and its analytic d/dT, (0, 0) outside (T0, Tm)."""
    if temp_c <= p.T0 or temp_c >= p.Tm:
        return 0.0, 0.0
    val = p.c * (temp_c - p.T0) * (temp_c - p.Tm)
    dval = p.c * (2.0 * temp_c - p.T0 - p.Tm)
    return float(val), float(dval)


def biting_rate_a(temp_c: float, params: ModelParameters) -> tuple[float, float]:
    """Biting rate a(T) in 1/week and da/dT."""
    val_day, dval_day = briere_and_deriv(temp_c, params.a_params)
    return per_day_to_per_week(val_day), dval_day * 7.0


def transmission_prob_b(temp_c: float, params: ModelParameters) -> tuple[float, float]:
    """Mosquito-to-human transmission probability b(T) (clamped <= 1) and db/dT."""
    val, dval = briere_and_deriv(temp_c, params.b_params)
    if val >= 1.0:
        return 1.0, 0.0
    return val, dval


def infection_prob_c(temp_c: float, params: ModelParameters) -> tuple[float, float]:
    """Human-to-mosquito infection probability c(T) (clamped <= 1) and dc/dT."""
    val, dval = briere_and_deriv(temp_c, params.c_params)
    if val >= 1.0:
        return 1.0, 0.0
    return val, dval


def extrinsic_incubation_tau(temp_c: float, params: ModelParameters) -> tuple[float, float]:
    """Extrinsic incubation period tau(T) = 1 / PDR(T) in weeks, and dtau/dT.

    Returns (0.0, 0.0) outside the valid thermal range of PDR.
    """
    pdr_day, dpdr_day = briere_and_deriv(temp_c, params.pdr_params)
    if pdr_day <= 0.0:
        return 0.0, 0.0
    tau_days = 1.0 / pdr_day
    dtau_days = -dpdr_day / (pdr_day * pdr_day)
    return days_to_weeks(tau_days), dtau_days / 7.0


def mosquito_mortality_mu(temp_c: float, params: ModelParameters) -> tuple[float, float]:
    """Adult mosquito mortality mu(T) = 1 / lf(T) in 1/week, and dmu/dT.

    Returns (0.0, 0.0) outside the valid thermal range of lifespan lf.
    """
    lf_days, dlf_days = quadratic_and_deriv(temp_c, params.lf_params)
    if lf_days <= 0.0:
        return 0.0, 0.0
    mu_day = 1.0 / lf_days
    dmu_day = -dlf_days / (lf_days * lf_days)
    return per_day_to_per_week(mu_day), dmu_day * 7.0


def rainfall_multiplier(
    rain_mm_week: float,
    kappa_r: float,
    r_half_mm_week: float,
) -> float:
    """Saturating rainfall multiplier M(R) = 1 + kappa_r * R / (R + R_half) (D6)."""
    if rain_mm_week < 0.0:
        raise ValueError(f"Rainfall must be non-negative, got {rain_mm_week}")
    if r_half_mm_week <= 0.0:
        raise ValueError(f"r_half_mm_week must be positive, got {r_half_mm_week}")
    if kappa_r == 0.0 or rain_mm_week == 0.0:
        return 1.0
    return 1.0 + kappa_r * (rain_mm_week / (rain_mm_week + r_half_mm_week))


def humidity_multiplier(
    humidity_pct: float,
    humidity_kappa: float,
    humidity_half: float,
) -> float:
    """Saturating humidity multiplier 1 + kappa_h * H / (H + H_half), default OFF (D6)."""
    if humidity_pct < 0.0:
        raise ValueError(f"Humidity must be non-negative, got {humidity_pct}")
    if humidity_half <= 0.0:
        raise ValueError(f"humidity_half must be positive, got {humidity_half}")
    if humidity_kappa == 0.0 or humidity_pct == 0.0:
        return 1.0
    return 1.0 + humidity_kappa * (humidity_pct / (humidity_pct + humidity_half))


def r0_squared(
    temp_c: float,
    params: ModelParameters,
    *,
    rain_mm_week: float = 0.0,
) -> tuple[float, float]:
    """Compute R0^2(T) = beta_h(T) * beta_v(T) / (gamma * mu(T)) and d(R0^2)/dT.

    Uses the log-derivative product rule so the analytic derivative matches exact calculus.
    Returns (0.0, 0.0) outside the joint positive thermal domain.
    """
    a, da = biting_rate_a(temp_c, params)
    b, db = transmission_prob_b(temp_c, params)
    c, dc = infection_prob_c(temp_c, params)
    tau, dtau = extrinsic_incubation_tau(temp_c, params)
    mu, dmu = mosquito_mortality_mu(temp_c, params)

    if a <= 0.0 or b <= 0.0 or c <= 0.0 or tau <= 0.0 or mu <= 0.0:
        return 0.0, 0.0

    m_rain = rainfall_multiplier(rain_mm_week, params.kappa_r, params.r_half_mm_week)
    surv = float(np.exp(-mu * tau))
    # R0^2 = (beta0 * m_rain / gamma) * (a^2 * b * c * exp(-mu * tau) / mu)
    val = (params.beta0 * m_rain / params.gamma_per_week) * (a * a * b * c * surv / mu)
    # d/dT ln(R0^2) = 2*da/a + db/b + dc/c - (dmu*tau + mu*dtau) - dmu/mu
    dlog = (
        2.0 * (da / a)
        + (db / b)
        + (dc / c)
        - (dmu * tau + mu * dtau)
        - (dmu / mu)
    )
    return float(val), float(val * dlog)
