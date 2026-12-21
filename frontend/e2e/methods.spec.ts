import { expect, test } from "@playwright/test";
import path from "node:path";

// Method pages open at the build-up of the 2013 outbreak: three weeks before the 2013 peak.
const DEFAULT_START = "2013-08-26";
const SCREENSHOT_DIR = path.resolve(process.cwd(), "..", "docs", "images");

test.describe("Dengue EWS interactive numerical methods pages", () => {
  test("all 8 method pages explain the method, match API traces, SciPy diffs < tol, respond to inputs, and save screenshots", async ({
    page,
    request,
  }) => {
    // 1. Interpolation
    const interpApi = await (
      await request.post("http://127.0.0.1:8000/api/v1/methods/interpolation/dengue", {
        data: { runge_degree: 10 },
      })
    ).json();
    await page.goto("/methodology/methods/interpolation");
    const nav = page.getByRole("navigation", { name: "Primary Navigation" });
    await expect(page.getByRole("heading", { name: /Method 1: Interpolation/i })).toBeVisible();
    const intro = page.getByRole("region", { name: "About this method" });
    await expect(intro).toContainText("Why the system needs it");
    await expect(intro).toContainText("src/dengue_ews/numerics/interpolation.py");
    await expect(page.locator("[data-testid='trace-row']")).toHaveCount(
      interpApi.window_weeks.length
    );
    const interpDiff = Number(await page.getByTestId("scipy-diff").textContent());
    expect(interpDiff).toBeLessThan(1e-8);
    await page.waitForTimeout(500);
    await page.screenshot({
      path: path.join(SCREENSHOT_DIR, "09_method_interpolation.png"),
      fullPage: true,
    });

    // 2. Euler vs RK4
    const odeApi = await (
      await request.post("http://127.0.0.1:8000/api/v1/methods/ode-compare", {
        data: { origin: DEFAULT_START, horizon_weeks: 12 },
      })
    ).json();
    await nav.getByRole("link", { name: "Euler vs RK4" }).click();
    await expect(page.getByRole("heading", { name: /Method 2: Euler vs Classical RK4/i })).toBeVisible();
    await expect(page.locator("[data-testid='trace-row']")).toHaveCount(odeApi.rk4.length);
    const odeDiff = Number(await page.getByTestId("scipy-diff").textContent());
    expect(odeDiff).toBeLessThan(1e-5);
    await page.waitForTimeout(500);
    await page.screenshot({ path: path.join(SCREENSHOT_DIR, "10_method_ode.png"), fullPage: true });

    // 3. Golden Section Search (plus changing tolerance changes trace length)
    const gsApi = await (
      await request.post("http://127.0.0.1:8000/api/v1/methods/golden-section/dengue", {
        data: { train_end: DEFAULT_START, tol: 1e-4 },
      })
    ).json();
    await nav.getByRole("link", { name: "Golden Section" }).click();
    await expect(page.getByRole("heading", { name: /Method 3: Golden Section/i })).toBeVisible({
      timeout: 30_000,
    });
    await expect(page.locator("[data-testid='trace-row']")).toHaveCount(gsApi.trace.length, {
      timeout: 30_000,
    });
    await page.screenshot({
      path: path.join(SCREENSHOT_DIR, "11_method_golden.png"),
      fullPage: true,
    });
    await page.getByLabel("Golden Section tolerance").selectOption("0.01");
    await expect(page.locator("[data-testid='trace-row']")).not.toHaveCount(gsApi.trace.length, {
      timeout: 30_000,
    });

    // 4. Newton-Raphson
    const fitApi = await (
      await request.post("http://127.0.0.1:8000/api/v1/forecast", {
        data: {
          origin: DEFAULT_START,
          horizon_weeks: 4,
          weather_mode: "climatology",
          capacity_per_week: 500,
        },
      })
    ).json();
    const nwApi = await (
      await request.post("http://127.0.0.1:8000/api/v1/methods/thresholds-demo", {
        data: { beta0: fitApi.beta0, tol: 1e-6 },
      })
    ).json();
    await nav.getByRole("link", { name: "Newton-Raphson" }).click();
    await expect(page.getByRole("heading", { name: /Method 4: Newton-Raphson/i })).toBeVisible();
    await expect(page.locator("[data-testid='trace-row']")).toHaveCount(
      nwApi.lower.newton_trace.length
    );
    const nwDiff = Number(await page.getByTestId("scipy-diff").textContent());
    expect(nwDiff).toBeLessThan(1e-5);
    await page.waitForTimeout(500);
    await page.screenshot({
      path: path.join(SCREENSHOT_DIR, "12_method_newton.png"),
      fullPage: true,
    });

    // 5. Bisection Peak
    const pkApi = await (
      await request.post("http://127.0.0.1:8000/api/v1/methods/peak-bisection", {
        data: { origin: DEFAULT_START, horizon_weeks: 20, tol: 1e-5 },
      })
    ).json();
    await nav.getByRole("link", { name: "Bisection Peak" }).click();
    await expect(page.getByRole("heading", { name: /Method 5: Bisection/i })).toBeVisible();
    await expect(page.locator("[data-testid='trace-row']")).toHaveCount(
      pkApi.trace.length > 0 ? pkApi.trace.length : pkApi.prevalence.trace.length
    );
    const pkDiff = Number(await page.getByTestId("scipy-diff").textContent());
    expect(pkDiff).toBeLessThan(1e-4);
    await page.waitForTimeout(500);
    await page.screenshot({
      path: path.join(SCREENSHOT_DIR, "13_method_peak.png"),
      fullPage: true,
    });

    // 6. Integration
    const igApi = await (
      await request.post("http://127.0.0.1:8000/api/v1/methods/integration/dengue", {
        data: { origin: DEFAULT_START, horizon_weeks: 12, capacity_per_week: 500 },
      })
    ).json();
    await nav.getByRole("link", { name: "Integration" }).click();
    await expect(page.getByRole("heading", { name: /Method 6: Numerical Integration/i })).toBeVisible();
    await expect(page.locator("[data-testid='trace-row']")).toHaveCount(igApi.convergence.length);
    const igDiff = Number(await page.getByTestId("scipy-diff").textContent());
    expect(igDiff).toBeLessThan(1e-6);
    await page.waitForTimeout(500);
    await page.screenshot({
      path: path.join(SCREENSHOT_DIR, "14_method_integration.png"),
      fullPage: true,
    });

    // 7. Error Analysis
    await nav.getByRole("link", { name: "Error Analysis" }).click();
    await expect(page.getByRole("heading", { name: /Method 7: Error Analysis/i })).toBeVisible();
    await expect(page.locator("[data-testid='trace-row']")).toHaveCount(12, { timeout: 20_000 });
    await page.waitForTimeout(500);
    await page.screenshot({
      path: path.join(SCREENSHOT_DIR, "15_method_errors.png"),
      fullPage: true,
    });

    // 8. Method Map
    const mapApi = await (await request.get("http://127.0.0.1:8000/api/v1/methods/map")).json();
    await page.goto("/methodology/methods/map");
    await expect(page.getByRole("heading", { name: /Method 8: Numerical Methods/i })).toBeVisible();
    await expect(page.locator("[data-testid='trace-row']")).toHaveCount(mapApi.length);
    await page.screenshot({ path: path.join(SCREENSHOT_DIR, "16_method_map.png"), fullPage: true });
  });
});
