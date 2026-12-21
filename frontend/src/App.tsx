import { useEffect, useState } from "react";
import { BrowserRouter, Route, Routes } from "react-router-dom";
import { Layout } from "./components/Layout";
import { NotFoundPage } from "./pages/NotFoundPage";
import { BacktestPage } from "./pages/BacktestPage";
import { ComparePage } from "./pages/ComparePage";
import { DataPage } from "./pages/DataPage";
import { ForecastPage } from "./pages/ForecastPage";
import { OverviewPage } from "./pages/OverviewPage";
import { QualityPage } from "./pages/QualityPage";
import { ScenarioPage } from "./pages/ScenarioPage";
import { ThresholdsPage } from "./pages/ThresholdsPage";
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
          <Route path="/" element={<OverviewPage dark={dark} />} />
          <Route path="/data" element={<DataPage dark={dark} />} />
          <Route path="/quality" element={<QualityPage dark={dark} />} />
          <Route path="/forecast" element={<ForecastPage dark={dark} />} />
          <Route path="/compare" element={<ComparePage dark={dark} />} />
          <Route path="/thresholds" element={<ThresholdsPage dark={dark} />} />
          <Route path="/scenario" element={<ScenarioPage dark={dark} />} />
          <Route path="/backtest" element={<BacktestPage dark={dark} />} />
          <Route path="/methods/interpolation" element={<MethodInterpolationPage dark={dark} />} />
          <Route path="/methods/ode" element={<MethodOdePage dark={dark} />} />
          <Route path="/methods/golden-section" element={<MethodGoldenPage dark={dark} />} />
          <Route path="/methods/newton" element={<MethodNewtonPage dark={dark} />} />
          <Route path="/methods/bisection-peak" element={<MethodPeakPage dark={dark} />} />
          <Route path="/methods/integration" element={<MethodIntegrationPage dark={dark} />} />
          <Route path="/methods/errors" element={<MethodErrorsPage dark={dark} />} />
          <Route path="/methods/map" element={<MethodMapPage />} />
          <Route path="*" element={<NotFoundPage />} />
        </Route>
      </Routes>
    </BrowserRouter>
  );
}

export default App;
