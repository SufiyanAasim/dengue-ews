"""Tests for host-vector model specification, units, traits, forcing, and RHS."""

from __future__ import annotations

from dataclasses import replace

import numpy as np
import pytest

from dengue_ews.model.forcing import WeatherForcing
from dengue_ews.model.rhs import rhs, transmission_rates
from dengue_ews.model.traits import (
    biting_rate_a,
    extrinsic_incubation_tau,
    infection_prob_c,
    load_model_parameters,
    mosquito_mortality_mu,
    r0_squared,
    rainfall_multiplier,
    transmission_prob_b,
)
from dengue_ews.model.units import days_to_weeks, per_day_to_per_week


def _default_forcing() -> WeatherForcing:
    return WeatherForcing.from_arrays(
        t_knots=[0.0, 1.0, 2.0, 3.0],
        temp_knots=[22.0, 28.0, 32.0, 26.0],
        rain_knots=[0.0, 10.0, 40.0, 5.0],
        rain_lag_weeks=1,
    )


def test_unit_conversions() -> None:
    """Verify per-day to per-week conversions and negative guards (D13)."""
    assert per_day_to_per_week(0.2) == pytest.approx(1.4)
    assert days_to_weeks(7.0) == pytest.approx(1.0)
    with pytest.raises(ValueError):
        per_day_to_per_week(-0.1)
    with pytest.raises(ValueError):
        days_to_weeks(-1.0)


def test_trait_derivatives_match_central_differences() -> None:
    """Analytic derivatives of a, b, c, tau, mu, and r0_squared match central differences."""
    params = load_model_parameters()
    h = 1e-5
    temps = [19.0, 24.0, 28.5, 33.0]

    for fn in (
        biting_rate_a,
        transmission_prob_b,
        infection_prob_c,
        extrinsic_incubation_tau,
        mosquito_mortality_mu,
        r0_squared,
    ):
        for temp in temps:
            _, d_analytic = fn(temp, params)
            v_plus, _ = fn(temp + h, params)
            v_minus, _ = fn(temp - h, params)
            d_num = (v_plus - v_minus) / (2.0 * h)
            assert d_analytic == pytest.approx(d_num, rel=1e-5, abs=1e-7)

    # Zero outside valid thermal ranges
    assert biting_rate_a(10.0, params) == (0.0, 0.0)
    assert transmission_prob_b(16.0, params) == (0.0, 0.0)
    assert transmission_prob_b(37.0, params) == (0.0, 0.0)
    assert r0_squared(15.0, params) == (0.0, 0.0)
    assert r0_squared(37.0, params) == (0.0, 0.0)


def test_rainfall_multiplier_default_off_and_saturating() -> None:
    """M(R) = 1 when kappa_r=0 (D6) and saturates monotonically when kappa_r > 0."""
    assert rainfall_multiplier(50.0, kappa_r=0.0, r_half_mm_week=25.0) == 1.0
    m1 = rainfall_multiplier(25.0, kappa_r=0.5, r_half_mm_week=25.0)
    m2 = rainfall_multiplier(1000.0, kappa_r=0.5, r_half_mm_week=25.0)
    assert m1 == pytest.approx(1.25)
    assert 1.45 < m2 < 1.5
    with pytest.raises(ValueError):
        rainfall_multiplier(-1.0, kappa_r=0.5, r_half_mm_week=25.0)


def test_forcing_exact_at_knots_linear_between_and_out_of_range_raises() -> None:
    """WeatherForcing is exact at knots, linear between, supports overrides, and raises OOB."""
    f = _default_forcing()
    assert f.temperature(0.0) == pytest.approx(22.0)
    assert f.temperature(1.0) == pytest.approx(28.0)
    assert f.temperature(0.5) == pytest.approx(25.0)
    # At t=2.0 with rain_lag_weeks=1, lagged rainfall reads rain at t=1.0 -> 10.0
    assert f.lagged_rainfall(2.0) == pytest.approx(10.0)
    # At t=2.5 with rain_lag_weeks=1, lagged rainfall reads rain at t=1.5 -> 25.0
    assert f.lagged_rainfall(2.5) == pytest.approx(25.0)

    f_scen = WeatherForcing.from_arrays(
        [0.0, 1.0], [25.0, 27.0], [10.0, 20.0], temp_delta_c=2.0, rain_scale=1.5
    )
    assert f_scen.temperature(0.5) == pytest.approx(28.0)
    assert f_scen.lagged_rainfall(0.5) == pytest.approx(22.5)

    with pytest.raises(ValueError, match="outside interpolation domain"):
        f.temperature(-0.01)
    with pytest.raises(ValueError, match="outside interpolation domain"):
        f.temperature(3.01)
    with pytest.raises(ValueError, match="outside forcing domain"):
        f.lagged_rainfall(3.5)


def test_rhs_conservation_and_nonnegative_orthant() -> None:
    """d(s+i+r)/dt = 0 at random states and vector field points inward on boundaries."""
    params = load_model_parameters()
    forcing = _default_forcing()
    rng = np.random.default_rng(42)

    for _ in range(20):
        raw = rng.uniform(0.0, 1.0, size=3)
        s, i, r = raw / np.sum(raw)
        y = float(rng.uniform(0.0, 1.0))
        c_inc = float(rng.uniform(0.0, 1.0))
        t = float(rng.uniform(0.0, 3.0))
        deriv = rhs(t, [s, i, r, y, c_inc], params, forcing)
        assert deriv[0] + deriv[1] + deriv[2] == pytest.approx(0.0, abs=1e-12)
        assert deriv[4] == pytest.approx(-deriv[0], abs=1e-12)

    # Boundary invariance (non-negative orthant)
    d_zero = rhs(1.0, [0.0, 0.0, 1.0, 0.0, 0.0], params, forcing)
    assert np.all(d_zero == 0.0)

    d_s0 = rhs(1.0, [0.0, 0.2, 0.8, 0.5, 0.1], params, forcing)
    assert d_s0[0] >= 0.0

    d_y0 = rhs(1.0, [0.8, 0.2, 0.0, 0.0, 0.0], params, forcing)
    assert d_y0[3] >= 0.0

    d_y1 = rhs(1.0, [0.8, 0.2, 0.0, 1.0, 0.0], params, forcing)
    assert d_y1[3] <= 0.0


def test_dfe_jacobian_dominant_eigenvalue_matches_r0_squared() -> None:
    """Jacobian at DFE has positive dominant eigenvalue iff R0^2(T) > 1."""
    base_params = load_model_parameters()

    for beta0 in (0.05, 0.5, 2.0):
        params = replace(base_params, beta0=beta0)
        for temp in (20.0, 26.0, 29.0, 34.0):
            forcing = WeatherForcing.from_arrays([0.0, 1.0], [temp, temp], [0.0, 0.0])
            r0_sq, _ = r0_squared(temp, params, rain_mm_week=0.0)
            beta_h, beta_v, mu = transmission_rates(0.5, params, forcing)
            gamma = params.gamma_per_week

            # Infected subsystem Jacobian at DFE (s=1, i=0, y=0)
            jac = np.array([[-gamma, beta_h], [beta_v, -mu]], dtype=np.float64)
            max_eig = float(np.max(np.real(np.linalg.eigvals(jac))))

            if r0_sq > 1.0:
                assert max_eig > 0.0
            elif r0_sq < 1.0:
                assert max_eig < 0.0
