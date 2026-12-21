import { useEffect, useState } from "react";
import { BrowserRouter, Navigate, Route, Routes } from "react-router-dom";
import { Layout } from "./components/Layout";
import { LEGACY_REDIRECTS } from "./components/nav";
import { NotFoundPage } from "./pages/NotFoundPage";
import { BacktestPage } from "./pages/BacktestPage";
import { ComparePage } from "./pages/ComparePage";
import { DataPage } from "./pages/DataPage";
import { OverviewPage } from "./pages/OverviewPage";
import { PredictionsPage } from "./pages/PredictionsPage";
import { QualityPage } from "./pages/QualityPage";
import { RiskMapPage } from "./pages/RiskMapPage";
import { EnvironmentPage } from "./pages/EnvironmentPage";
import { NationalForecastPage } from "./pages/national/NationalForecastPage";
import { NationalTrendsPage } from "./pages/national/NationalTrendsPage";
import { ScenarioPage } from "./pages/national/ScenarioPage";
import { ValidationPage } from "./pages/methodology/ValidationPage";
import { ThresholdsPage } from "./pages/ThresholdsPage";
import { TrendsPage } from "./pages/TrendsPage";
import { WarningsPage } from "./pages/WarningsPage";
import { MethodologyPage } from "./pages/methodology/MethodologyPage";
import { ModelsPage } from "./pages/methodology/ModelsPage";
import { ParametersPage } from "./pages/methodology/ParametersPage";
import { MethodErrorsPage } from "./pages/methods/MethodErrorsPage";
import { MethodGoldenPage } from "./pages/methods/MethodGoldenPage";
import { MethodIntegrationPage } from "./pages/methods/MethodIntegrationPage";
import { MethodInterpolationPage } from "./pages/methods/MethodInterpolationPage";
import { MethodMapPage } from "./pages/methods/MethodMapPage";
import { MethodNewtonPage } from "./pages/methods/MethodNewtonPage";
import { MethodOdePage } from "./pages/methods/MethodOdePage";
import { MethodPeakPage } from "./pages/methods/MethodPeakPage";

const THEME_KEY = "dengue-ews-theme";

function initialDark(): boolean {
  try {
    const saved = window.localStorage.getItem(THEME_KEY);
    if (saved === "dark" || saved === "light") return saved === "dark";
  } catch {
    // Storage can be unavailable (private mode); fall back to the system setting.
  }
  return window.matchMedia?.("(prefers-color-scheme: dark)").matches ?? false;
}

export function App() {
  const [dark, setDark] = useState<boolean>(initialDark);

  useEffect(() => {
    document.documentElement.classList.toggle("dark", dark);
    document.documentElement.dataset.theme = dark ? "dark" : "light";
    document.documentElement.style.colorScheme = dark ? "dark" : "light";
    try {
      window.localStorage.setItem(THEME_KEY, dark ? "dark" : "light");
    } catch {
      // Ignore storage errors.
    }
  }, [dark]);

  return (
    <BrowserRouter>
      <Routes>
        <Route element={<Layout dark={dark} onToggleDark={() => setDark((d) => !d)} />}>
          {/* Operational pages */}
          <Route path="/" element={<OverviewPage dark={dark} />} />
          <Route path="/trends" element={<TrendsPage dark={dark} />} />
          <Route path="/predictions" element={<PredictionsPage dark={dark} />} />
          <Route path="/risk-map" element={<RiskMapPage />} />
          <Route path="/warnings" element={<WarningsPage />} />
          <Route path="/environment" element={<EnvironmentPage dark={dark} />} />

          {/* Technical workspace */}
          <Route path="/methodology" element={<MethodologyPage />} />
          <Route path="/methodology/data-sources" element={<DataPage />} />
          <Route path="/methodology/data-quality" element={<QualityPage dark={dark} />} />
          <Route path="/methodology/validation" element={<ValidationPage />} />
          <Route path="/methodology/national/trends" element={<NationalTrendsPage dark={dark} />} />
          <Route path="/methodology/national/forecast" element={<NationalForecastPage dark={dark} />} />
          <Route path="/methodology/national/scenarios" element={<ScenarioPage dark={dark} />} />
          <Route path="/methodology/models" element={<ModelsPage />} />
          <Route path="/methodology/critical-temperature" element={<ThresholdsPage dark={dark} />} />
          <Route path="/methodology/model-comparison" element={<ComparePage dark={dark} />} />
          <Route path="/methodology/backtesting" element={<BacktestPage dark={dark} />} />
          <Route path="/methodology/error-analysis" element={<MethodErrorsPage dark={dark} />} />
          <Route path="/methodology/parameters" element={<ParametersPage />} />
          <Route path="/methodology/methods/interpolation" element={<MethodInterpolationPage dark={dark} />} />
          <Route path="/methodology/methods/ode" element={<MethodOdePage dark={dark} />} />
          <Route path="/methodology/methods/golden-section" element={<MethodGoldenPage dark={dark} />} />
          <Route path="/methodology/methods/newton" element={<MethodNewtonPage dark={dark} />} />
          <Route path="/methodology/methods/bisection-peak" element={<MethodPeakPage dark={dark} />} />
          <Route path="/methodology/methods/integration" element={<MethodIntegrationPage dark={dark} />} />
          <Route path="/methodology/methods/map" element={<MethodMapPage />} />

          {/* Addresses from before the restructure */}
          {Object.entries(LEGACY_REDIRECTS).map(([from, to]) => (
            <Route key={from} path={from} element={<Navigate to={to} replace />} />
          ))}
          <Route path="*" element={<NotFoundPage />} />
        </Route>
      </Routes>
    </BrowserRouter>
  );
}

export default App;
