import { Link } from "react-router-dom";
import { KatexBlock } from "../../components/KatexBlock";
import { Section } from "../../components/Provenance";

const ODE_TEX = String.raw`\begin{aligned}
\tfrac{ds}{dt} &= -\beta_h(T)\,s\,y \\
\tfrac{di}{dt} &= \beta_h(T)\,s\,y-\gamma\,i \\
\tfrac{dr}{dt} &= \gamma\,i \\
\tfrac{dy}{dt} &= \beta_v(T)\,(1-y)\,i-\mu(T)\,y
\end{aligned}`;

const RATES_TEX = String.raw`\beta_h(T) = \beta_0\,a(T)\,b(T), \qquad \beta_v(T) = a(T)\,c(T)\,e^{-\mu(T)\,\tau(T)}`;

const R0_TEX = String.raw`R_0^2(T) = \frac{\beta_h(T)\,\beta_v(T)}{\gamma\,\mu(T)} = \frac{\beta_0}{\gamma}\cdot\frac{a(T)^2\,b(T)\,c(T)\,e^{-\mu(T)\tau(T)}}{\mu(T)}`;

const CASES_TEX = String.raw`\text{cases}_w = \hat\kappa \int_{w-1}^{w} \beta_h(T)\,s\,y\;dt`;

export function ModelsPage() {
  return (
    <div className="space-y-8">
      <header>
        <h1 className="text-[1.5rem] font-semibold tracking-tight text-ink">Mathematical Models</h1>
        <p className="mt-1 max-w-3xl text-[13px] leading-relaxed text-ink-soft">
          A temperature-driven host–vector model: humans move between susceptible, infectious and recovered
          (SIR); mosquitoes are susceptible or infectious (SI). Time is in weeks.
        </p>
      </header>

      <Section
        id="equations"
        title="Equations"
        description="s, i, r: fractions of people susceptible, infectious and recovered. y: fraction of mosquitoes infectious. γ: human recovery rate (1/5 per day). The rates follow Karachi temperature T through the mosquito biting rate a, transmission probabilities b and c, mortality μ and incubation period τ (Mordecai et al., 2017). β₀ is the one transmission scale fitted to data."
      >
        <KatexBlock tex={ODE_TEX} />
        <KatexBlock tex={RATES_TEX} />
      </Section>

      <Section
        id="r0"
        title="Temperature and R₀"
        description="Transmission can only grow where R₀ > 1. Because the mosquito traits rise and fall with temperature, R₀ is above 1 only inside a temperature band. Newton–Raphson finds the band's edges and Golden Section finds the temperature of highest transmission."
      >
        <KatexBlock tex={R0_TEX} />
        <Link to="/methodology/critical-temperature" className="text-[13px] text-telemetry hover:underline">
          Critical temperature band
        </Link>
      </Section>

      <Section
        id="cases"
        title="From the model to reported cases"
        description="The model tracks infections as fractions. Weekly reported cases are the new infections in each week, scaled by a reporting factor κ̂ fitted to the data."
      >
        <KatexBlock tex={CASES_TEX} />
      </Section>

      <Section id="pipeline" title="How a forecast is made">
        <ol className="list-decimal space-y-1.5 pl-5 text-[13.5px] leading-relaxed text-ink">
          <li>Take the 8 reported weeks before the start week (gaps of up to 2 weeks are interpolated, never longer).</li>
          <li>
            Fit the transmission scale β₀ and reporting factor κ̂ to those weeks: Golden Section Search on log β₀.
          </li>
          <li>Solve the equations forward 4–12 weeks with classical RK4 (step h = 0.25 week).</li>
          <li>
            Future weather: by default the 10-year average for each week; alternatives repeat the start week or use the
            weather that actually happened (hindcast).
          </li>
          <li>Find the peak week by Bisection on d(incidence)/dt = 0 and total cases by Simpson's rule.</li>
          <li>Attach an error range from past forecasts at the same distance ahead, and apply the warning rules.</li>
        </ol>
      </Section>

      <Section id="kinds" title="Simulation, forecast and warning are different things">
        <div className="overflow-x-auto rounded-lg border border-hair">
          <table className="data-table">
            <thead>
              <tr>
                <th>Output</th>
                <th>What it is</th>
                <th>Where it appears</th>
                <th>How it is checked</th>
              </tr>
            </thead>
            <tbody>
              <tr>
                <td className="font-medium text-ink">Mathematical simulation</td>
                <td>The equations solved for given parameters</td>
                <td>Euler vs RK4, Critical Temperature</td>
                <td>Against SciPy solvers and known convergence orders</td>
              </tr>
              <tr>
                <td className="font-medium text-ink">Forecast of reported cases</td>
                <td>The calibrated model run forward from real data</td>
                <td>Overview, Predictions, Weather scenarios</td>
                <td>Back-test against what was reported, with two baselines</td>
              </tr>
              <tr>
                <td className="font-medium text-ink">Heuristic warning</td>
                <td>Fixed rules applied to a forecast</td>
                <td>Overview, Early Warnings</td>
                <td>Hits, misses and false alarms over past seasons</td>
              </tr>
            </tbody>
          </table>
        </div>
      </Section>

      <Section id="limits" title="Limitations">
        <ul className="list-disc space-y-1.5 pl-5 text-[13.5px] leading-relaxed text-ink">
          <li>One national series (2013–2017) with three outbreak seasons; Karachi weather stands in for the whole country.</li>
          <li>
            The model has rainfall and humidity terms, but their weights are 0 by default, so in the forecasts only
            temperature drives transmission.
          </li>
          <li>
            Each forecast starts from a small seed with almost everyone susceptible, so immunity from earlier
            seasons is not carried over; dengue serotypes are not modelled.
          </li>
          <li>On seasons it was not fitted to, the forecast does not beat the simple rule “next week = this week”.</li>
        </ul>
      </Section>
    </div>
  );
}
