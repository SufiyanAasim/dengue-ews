export type MethodKey =
  | "interpolation"
  | "ode"
  | "golden"
  | "newton"
  | "bisection"
  | "integration"
  | "errors";

interface MethodInfo {
  what: string;
  why: string;
  code: string;
  tests: string;
  limits: string;
  /** How the page below checks the result. */
  check: string;
}

const METHODS: Record<MethodKey, MethodInfo> = {
  interpolation: {
    what: "Estimates values between known points: a straight line between neighbours (linear), or one polynomial through several points (Newton divided differences).",
    why: "The case series has short reporting gaps and the model needs weather between weekly values. Gaps of up to two weeks are filled; longer gaps stay empty.",
    code: "src/dengue_ews/numerics/interpolation.py",
    tests: "tests/test_numerics_interpolation.py",
    limits: "High-degree polynomials swing wildly between points (Runge's phenomenon, shown below), so they are not used to fill data.",
    check: "cross-checked against SciPy below",
  },
  ode: {
    what: "Steps a system of differential equations forward in time. Euler uses one slope per step (error O(h)); classical RK4 combines four slopes (error O(h⁴)).",
    why: "Every forecast solves the host–vector equations with RK4 at h = 0.25 week. This page shows why RK4 and that step size are accurate enough.",
    code: "src/dengue_ews/numerics/ode.py",
    tests: "tests/test_numerics_ode.py",
    limits: "Accuracy is measured against a high-precision SciPy solution of the same equations, not against reported cases: it shows the maths is solved correctly, not that the model is right.",
    check: "cross-checked against SciPy below",
  },
  golden: {
    what: "Finds the minimum of a function with one valley by shrinking the search interval by the golden ratio (≈ 0.618) each step, without derivatives.",
    why: "It fits the transmission scale β₀ so the model matches the last 8 reported weeks (least squared error), and finds the temperature of highest transmission.",
    code: "src/dengue_ews/numerics/optimize.py",
    tests: "tests/test_numerics_roots_opt.py",
    limits: "Only correct when the function has a single valley in the interval; a coarse scan is run first to check.",
    check: "cross-checked against SciPy below",
  },
  newton: {
    what: "Solves f(x) = 0 using the slope: xₖ₊₁ = xₖ − f(xₖ) / f′(xₖ). It converges quadratically near the root; Bisection is shown alongside for comparison.",
    why: "It finds the critical temperatures where R₀²(T) = 1, the edges of the band where dengue transmission can grow.",
    code: "src/dengue_ews/numerics/roots.py",
    tests: "tests/test_numerics_roots_opt.py, tests/test_analysis.py",
    limits: "Needs a starting point near the root and a non-zero slope; when R₀ never reaches 1 there is no root to find.",
    check: "cross-checked against SciPy below",
  },
  bisection: {
    what: "Repeatedly halves an interval in which a function changes sign until the root is pinned down. Slow (one bit per step) but guaranteed.",
    why: "It finds the week where predicted incidence stops rising (d(incidence)/dt = 0), i.e. the peak, and the times when cases cross the planning capacity.",
    code: "src/dengue_ews/numerics/roots.py",
    tests: "tests/test_numerics_roots_opt.py, tests/test_analysis.py",
    limits: "Needs a sign change inside the forecast period; if there is none the peak is reported as beyond the horizon or already passed.",
    check: "cross-checked against SciPy below",
  },
  integration: {
    what: "Approximates the area under a curve from sampled values: Trapezoid (error O(h²)) and composite Simpson 1/3 with a 3/8 panel for odd intervals (error O(h⁴)).",
    why: "The area under predicted weekly cases is the total number of cases expected over the forecast; it is cross-checked against the model's own cumulative count.",
    code: "src/dengue_ews/numerics/integration.py",
    tests: "tests/test_numerics_integration.py",
    limits: "Uses weekly samples only, so it cannot see changes within a week.",
    check: "cross-checked against SciPy below",
  },
  errors: {
    what: "Measures how far predictions are from what happened: mean absolute error (MAE), root mean squared error (RMSE) and relative error; and fits the order of convergence of the solvers on a log–log scale.",
    why: "These numbers decide whether the forecast is judged useful, by comparing it with two simple baselines over past seasons.",
    code: "src/dengue_ews/numerics/errors.py",
    tests: "tests/test_numerics_errors.py",
    limits: "Relative error is meaningless for very small counts, so it is computed only where reported cases are at least 5.",
    check: "worked step by step below",
  },
};

/** What the method does, why the system needs it, where it lives and where it stops working. */
export function MethodIntro({ method }: { method: MethodKey }) {
  const m = METHODS[method];
  return (
    <section aria-label="About this method" className="grid gap-x-8 gap-y-3 border-y border-hair py-4 text-[13px] leading-relaxed md:grid-cols-2">
      <div>
        <div className="font-semibold text-ink">What it does</div>
        <p className="text-ink-soft">{m.what}</p>
      </div>
      <div>
        <div className="font-semibold text-ink">Why the system needs it</div>
        <p className="text-ink-soft">{m.why}</p>
      </div>
      <div>
        <div className="font-semibold text-ink">Implementation</div>
        <p className="text-ink-soft">
          From scratch in <span className="font-mono text-[12px] text-ink">{m.code}</span>, tested in{" "}
          <span className="font-mono text-[12px] text-ink">{m.tests}</span>, {m.check}.
        </p>
      </div>
      <div>
        <div className="font-semibold text-ink">Limitations</div>
        <p className="text-ink-soft">{m.limits}</p>
      </div>
    </section>
  );
}
