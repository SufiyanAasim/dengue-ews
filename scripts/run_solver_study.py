"""Run the ODE solver accuracy study; write solver_study.json and figures in docs/images."""

from __future__ import annotations

import json

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from dengue_ews.data.manifest import REPO_ROOT
from dengue_ews.forecast.convergence import run_dengue_solver_study
from dengue_ews.model.forcing import WeatherForcing
from dengue_ews.model.traits import load_model_parameters


def main() -> None:
    df = pd.read_csv(REPO_ROOT / "data" / "processed" / "weekly_pakistan_national.csv")
    df_2013 = df[df["week_start"].str.startswith("2013-")].reset_index(drop=True)
    n_weeks = len(df_2013)
    t_knots = np.arange(n_weeks, dtype=np.float64)
    forcing = WeatherForcing.from_arrays(
        t_knots=t_knots,
        temp_knots=df_2013["avg_temp"].to_numpy(dtype=np.float64),
        rain_knots=df_2013["rainfall"].to_numpy(dtype=np.float64),
        rain_lag_weeks=0,
    )
    params = load_model_parameters()
    study = run_dengue_solver_study(params, forcing, t_end=float(n_weeks - 1))

    out_json = REPO_ROOT / "data" / "processed" / "solver_study.json"
    out_json.write_text(json.dumps(study, indent=2) + "\n", encoding="utf-8", newline="\n")
    print(f"Wrote {out_json}")

    # Generate convergence & error-vs-cost plots in docs/images/
    fig_dir = REPO_ROOT / "docs" / "images"
    fig_dir.mkdir(parents=True, exist_ok=True)
    fig, axes = plt.subplots(1, 2, figsize=(11, 4.5))
    for reg in study["regimes"]:
        lbl = "R0^2 < 1" if "sub" in reg["regime_name"] else "R0^2 > 1"
        h_e = [r["h"] for r in reg["euler_records"]]
        e_e = [r["max_abs_error"] for r in reg["euler_records"]]
        c_e = [r["n_evals"] for r in reg["euler_records"]]
        h_r = [r["h"] for r in reg["rk4_records"]]
        e_r = [r["max_abs_error"] for r in reg["rk4_records"]]
        c_r = [r["n_evals"] for r in reg["rk4_records"]]

        axes[0].loglog(h_e, e_e, "o--", label=f"Euler {lbl} (p={reg['euler_order_slope']:.2f})")
        axes[0].loglog(h_r, e_r, "s-", label=f"RK4 {lbl} (p={reg['rk4_order_slope']:.2f})")
        axes[1].loglog(c_e, e_e, "o--", label=f"Euler {lbl}")
        axes[1].loglog(c_r, e_r, "s-", label=f"RK4 {lbl}")

    axes[0].set_xlabel("Step size h (weeks)")
    axes[0].set_ylabel("Max |y_h - y_ref|")
    axes[0].set_title("Error vs. Step Size (2013 Karachi Forcing)")
    axes[0].grid(True, which="both", alpha=0.3)
    axes[0].legend(fontsize=8)

    axes[1].set_xlabel("RHS Function Evaluations")
    axes[1].set_ylabel("Max |y_h - y_ref|")
    axes[1].set_title("Error vs. Computational Cost")
    axes[1].grid(True, which="both", alpha=0.3)
    axes[1].legend(fontsize=8)

    fig_path = fig_dir / "solver_convergence.png"
    fig.savefig(fig_path, bbox_inches="tight", dpi=130)
    plt.close(fig)
    print(f"Wrote {fig_path}")

    for reg in study["regimes"]:
        print(
            f"\nRegime: {reg['regime_name']} (beta0={reg['beta0']}, "
            f"R0^2=[{reg['r0_sq_range'][0]:.3f}, {reg['r0_sq_range'][1]:.3f}])"
        )
        print(
            f"  Euler slope={reg['euler_order_slope']:.3f} (R2={reg['euler_order_r2']:.4f}), "
            f"RK4 slope={reg['rk4_order_slope']:.3f} (R2={reg['rk4_order_r2']:.4f}), "
            f"max|h*J|={reg['max_euler_step_product']:.3f}"
        )
        for r in reg["euler_records"]:
            print(
                f"    Euler h={r['h']:<7} evals={r['n_evals']:<4} "
                f"max_err={r['max_abs_error']:.3e} min_state={r['min_state_value']:.3e}"
            )
        for r in reg["rk4_records"]:
            print(
                f"    RK4   h={r['h']:<7} evals={r['n_evals']:<4} "
                f"max_err={r['max_abs_error']:.3e} min_state={r['min_state_value']:.3e}"
            )


if __name__ == "__main__":
    main()
