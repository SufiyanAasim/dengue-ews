"""Pure right-hand side for the host-vector (SIR human / SI mosquito) dengue ODE."""

from __future__ import annotations

import numpy as np
from numpy.typing import ArrayLike, NDArray

from dengue_ews.model.forcing import WeatherForcing
from dengue_ews.model.traits import (
    ModelParameters,
    biting_rate_a,
    extrinsic_incubation_tau,
    humidity_multiplier,
    infection_prob_c,
    mosquito_mortality_mu,
    rainfall_multiplier,
    transmission_prob_b,
)


def transmission_rates(
    t: float,
    params: ModelParameters,
    forcing: WeatherForcing,
) -> tuple[float, float, float]:
    """Compute (beta_h, beta_v, mu) in 1/week at time t (weeks)."""
    temp_c = forcing.temperature(t)
    rain_lag = forcing.lagged_rainfall(t)

    a, _ = biting_rate_a(temp_c, params)
    b, _ = transmission_prob_b(temp_c, params)
    c, _ = infection_prob_c(temp_c, params)
    tau, _ = extrinsic_incubation_tau(temp_c, params)
    mu, _ = mosquito_mortality_mu(temp_c, params)

    m_rain = rainfall_multiplier(rain_lag, params.kappa_r, params.r_half_mm_week)
    m_hum = (
        humidity_multiplier(forcing.humidity(t), params.humidity_kappa, params.humidity_half)
        if params.humidity_kappa != 0.0
        else 1.0
    )
    beta_h = params.beta0 * a * b * m_rain * m_hum

    if mu <= 0.0 or tau <= 0.0:
        beta_v = 0.0
    else:
        beta_v = a * c * float(np.exp(-mu * tau))

    return float(beta_h), float(beta_v), float(mu)


def rhs(
    t: float,
    state: ArrayLike,
    params: ModelParameters,
    forcing: WeatherForcing,
) -> NDArray[np.float64]:
    """Pure ODE right-hand side f(t, state, params, forcing) for state = [s, i, r, y, C]."""
    st = np.asarray(state, dtype=np.float64)
    if st.shape != (5,):
        raise ValueError(f"Expected 5D state [s, i, r, y, C], got shape {st.shape}")

    s = float(st[0])
    i = float(st[1])
    # r = float(st[2])  # tracked via dr/dt = gamma * i
    y = float(st[3])

    beta_h, beta_v, mu = transmission_rates(t, params, forcing)
    gamma = params.gamma_per_week

    incidence = beta_h * s * y
    ds_dt = -incidence
    di_dt = incidence - gamma * i
    dr_dt = gamma * i
    dy_dt = beta_v * (1.0 - y) * i - mu * y
    dc_dt = incidence

    return np.array([ds_dt, di_dt, dr_dt, dy_dt, dc_dt], dtype=np.float64)
