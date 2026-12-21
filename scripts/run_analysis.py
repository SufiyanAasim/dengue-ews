"""Threshold, peak and burden analysis for a showcase 2013 hindcast.

The model is calibrated at the origin (recent 8-week window) and integrated 12 weeks ahead
with the observed weather of those weeks (a hindcast). Critical temperatures use the fitted
beta0; the peak is found by Bisection on d(incidence)/dt = 0 and the burden by Trapezoid and
composite Simpson integration of the reported-case rate.
"""

from __future__ import annotations

import json
from dataclasses import asdict

import pandas as pd

from dengue_ews.data.manifest import REPO_ROOT
from dengue_ews.forecast.forecaster import forecast

SHOWCASE_ORIGIN = "2013-08-26"


def main() -> None:
    df = pd.read_csv(REPO_ROOT / "data" / "processed" / "weekly_pakistan_national.csv")
    history = pd.read_csv(REPO_ROOT / "data" / "processed" / "weekly_weather_karachi.csv")
    fc = forecast(
        df,
        origin=SHOWCASE_ORIGIN,
        horizon_weeks=12,
        weather_mode="observed",
        weather_history=history,
    )
    thresh, peak, burden = fc.thresholds, fc.peaks, fc.burden

    print(
        f"Origin {SHOWCASE_ORIGIN}: beta0={fc.calibration.beta0:.5f}, "
        f"kappa={fc.calibration.kappa_hat:.4e}"
    )
    print(
        f"Threshold: status={thresh.status}, T_opt={thresh.t_opt_c:.4f} C, "
        f"max_R0^2={thresh.max_r0_squared:.4f}, T_low={thresh.t_low_c}, T_high={thresh.t_high_c}"
    )
    if thresh.lower_comparison and thresh.upper_comparison:
        for name, cmp_ in (("Lower", thresh.lower_comparison), ("Upper", thresh.upper_comparison)):
            print(
                f"  {name} root: Newton={cmp_.newton_result.iterations} iters "
                f"({cmp_.newton_result.root:.6f}) vs Bisection="
                f"{cmp_.bisection_result.iterations} iters ({cmp_.bisection_result.root:.6f})"
            )
    print(
        f"Peak: status={peak.status}, week={peak.primary_peak_week:.4f}, "
        f"cases={peak.primary_peak_cases:.2f}, prevalence peak week={peak.prevalence_peak_week:.4f}"
    )
    print(
        f"Burden (cap=500): trapezoid={burden.total_cases_trapezoid:.2f}, "
        f"simpson={burden.total_cases_simpson:.2f}, ode={burden.total_cases_ode_cumulative:.2f}, "
        f"weeks above={burden.discrete_weeks_above_capacity} "
        f"(refined {burden.refined_weeks_above_capacity:.3f})"
    )

    i = int(df.index[df["week_start"] == SHOWCASE_ORIGIN][0])
    actual = df["cases"].iloc[i + 1 : i + 13]
    out = {
        "origin": SHOWCASE_ORIGIN,
        "weather_mode": "observed (hindcast)",
        "beta0": fc.calibration.beta0,
        "kappa_hat": fc.calibration.kappa_hat,
        "predicted_cases": [float(v) for v in fc.predicted_cases],
        "actual_cases": [None if pd.isna(v) else float(v) for v in actual],
        "threshold": asdict(thresh),
        "peak": asdict(peak),
        "burden": asdict(burden),
    }
    out_path = REPO_ROOT / "data" / "processed" / "analysis_traces.json"
    out_path.write_text(json.dumps(out, indent=2) + "\n", encoding="utf-8", newline="\n")
    print(f"Wrote {out_path}")


if __name__ == "__main__":
    main()
