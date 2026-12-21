"""Calibrate beta0 at the latest data week (as the dashboard does) and plot diagnostics.

Two calibrations are reported:
  * the forecasting calibration (recent 8-week window, see DECISIONS D16), and
  * the original whole-history fit from a small seed, kept to document why it was replaced:
    from a 1e-6 seed it depletes the susceptibles (s_end ~ 0.06 after 2013), which makes
    later seasons impossible and forces a reporting fraction rho > 1 when 2017 is included.
"""

from __future__ import annotations

import json
from dataclasses import asdict

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pandas as pd

from dengue_ews.data.manifest import REPO_ROOT
from dengue_ews.forecast.forecaster import window_calibration_kwargs
from dengue_ews.model.calibration import calibrate_beta0, compute_identifiability_profile
from dengue_ews.model.traits import load_model_parameters


def _window_sensitivity(
    hist: pd.DataFrame, train_end: str, kwargs: dict[str, object]
) -> list[dict[str, object]]:
    """Re-fit beta0 under perturbed window settings and RK4 step sizes."""
    params = load_model_parameters()
    variants: list[tuple[str, dict[str, object], float]] = [
        ("baseline", {}, 0.25),
        ("window_6w", {"window_weeks": 6}, 0.25),
        ("window_10w", {"window_weeks": 10}, 0.25),
        ("decay_0.6", {"decay": 0.6}, 0.25),
        ("decay_1.0", {"decay": 1.0}, 0.25),
        ("prior_weight_0.01", {"prior_weight": 0.01}, 0.25),
        ("prior_weight_0.1", {"prior_weight": 0.1}, 0.25),
        ("step_h_0.5", {}, 0.5),
        ("step_h_0.125", {}, 0.125),
    ]
    rows: list[dict[str, object]] = []
    for label, change, h in variants:
        cal = calibrate_beta0(
            hist, base_params=params, train_end=train_end, step_h=h, **{**kwargs, **change}
        )
        rows.append(
            {
                "scenario": label,
                "beta0": cal.beta0,
                "kappa_hat": cal.kappa_hat,
                "rmse_train": cal.rmse_train,
            }
        )
    return rows


def main() -> None:
    df = pd.read_csv(REPO_ROOT / "data" / "processed" / "weekly_pakistan_national.csv")
    params = load_model_parameters()
    valid = df["cases"].notna() & ~df["cases_is_interpolated"].astype(bool)
    train_end = str(df.loc[valid, "week_start"].iloc[-1])
    hist = df.loc[pd.to_datetime(df["week_start"]) <= pd.to_datetime(train_end)]

    kwargs = window_calibration_kwargs(params)
    cal = calibrate_beta0(hist, base_params=params, train_end=train_end, **kwargs)
    prof = compute_identifiability_profile(
        hist, base_params=params, train_end=train_end, n_points=61, **kwargs
    )
    sens = _window_sensitivity(hist, train_end, kwargs)

    # Original whole-history fit (documented for comparison only)
    legacy: dict[str, dict[str, float | bool | None]] = {}
    for end in ("2013-12-30", train_end):
        old = calibrate_beta0(df, base_params=params, train_end=end, beta0_bounds=(0.05, 3.0))
        legacy[end] = {
            "beta0": old.beta0,
            "kappa_hat": old.kappa_hat,
            "rho": old.rho,
            "physically_inconsistent": old.physically_inconsistent,
            "susceptible_fraction_end": float(old.final_state[0]),
            "rmse_train": old.rmse_train,
        }

    print(
        f"Window calibration at {train_end}: beta0={cal.beta0:.5f}, kappa={cal.kappa_hat:.4e}, "
        f"RMSE_train={cal.rmse_train:.2f}, iters={cal.iterations}, evals={cal.n_evals}"
    )
    for end, row in legacy.items():
        print(f"Whole-history fit to {end}: {row}")

    summary = {
        "calibration_mode": cal.mode,
        "train_end": train_end,
        "window_settings": {k: v for k, v in kwargs.items() if k != "beta0_bounds"},
        "beta0_bounds": list(kwargs["beta0_bounds"]),  # type: ignore[call-overload]
        "beta0": cal.beta0,
        "log_beta0": cal.log_beta0,
        "kappa_hat": cal.kappa_hat,
        "rho": cal.rho,
        "physically_inconsistent": cal.physically_inconsistent,
        "sse": cal.sse,
        "rmse_train": cal.rmse_train,
        "n_train_obs": cal.n_train_obs,
        "iterations": cal.iterations,
        "n_evals": cal.n_evals,
        "bracket_reason": cal.bracket_reason,
        "identifiability_5pct_bounds": list(prof.within_5pct_bounds),
        "identifiability_5pct_width": prof.within_5pct_width,
        "identifiability_5pct_log_ratio": prof.within_5pct_log_ratio,
        "whole_history_fit": legacy,
        "sensitivity": sens,
        "trace": [asdict(r) for r in cal.trace],
    }
    out_json = REPO_ROOT / "data" / "processed" / "calibration_summary.json"
    out_json.write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8", newline="\n")

    fig, axes = plt.subplots(1, 3, figsize=(14.5, 4.2))
    axes[0].semilogx(prof.beta0_grid, prof.sse_values, "b-", lw=1.8)
    axes[0].axvline(cal.beta0, color="r", ls="--", label=f"optimum beta0={cal.beta0:.3f}")
    axes[0].axvspan(
        prof.within_5pct_bounds[0],
        prof.within_5pct_bounds[1],
        color="orange",
        alpha=0.25,
        label="within 5% of minimum",
    )
    axes[0].set_xlabel("beta0")
    axes[0].set_ylabel("Objective E(beta0)")
    axes[0].set_title("Objective profile")
    axes[0].grid(True, alpha=0.3)
    axes[0].legend(fontsize=8)

    weeks = pd.to_datetime(hist["week_start"]).iloc[-len(cal.observed_cases) :]
    axes[1].plot(
        weeks[cal.valid_mask], cal.observed_cases[cal.valid_mask], "ko", ms=4, label="Observed"
    )
    axes[1].plot(weeks, cal.simulated_cases, "r-", lw=1.6, label="Fitted model")
    axes[1].set_xlabel("Week")
    axes[1].set_ylabel("Reported cases / week")
    axes[1].set_title(f"Last {len(weeks)} weeks to {train_end}")
    axes[1].tick_params(axis="x", rotation=30)
    axes[1].grid(True, alpha=0.3)
    axes[1].legend(fontsize=8)

    it_nums = [r.iteration for r in cal.trace]
    widths = [r.b - r.a for r in cal.trace]
    axes[2].semilogy(it_nums, widths, "g^-", ms=4)
    axes[2].set_xlabel("Golden Section iteration")
    axes[2].set_ylabel("log(beta0) bracket width")
    axes[2].set_title(f"Golden Section trace ({cal.iterations} iterations)")
    axes[2].grid(True, alpha=0.3)

    fig.tight_layout()
    fig_path = REPO_ROOT / "docs" / "images" / "calibration_diagnostics.png"
    fig.savefig(fig_path, bbox_inches="tight", dpi=130)
    plt.close(fig)
    print(f"Wrote {out_json} and {fig_path}")


if __name__ == "__main__":
    main()
