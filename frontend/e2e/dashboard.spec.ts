import { expect, test } from "@playwright/test";
import path from "node:path";

const SCREENSHOT_DIR = path.resolve(process.cwd(), "..", "docs", "images");

test.describe("Dengue EWS real-stack dashboard", () => {
  test("all 8 pages render real data, match API values, handle errors, and save screenshots", async ({
    page,
    request,
  }) => {
    // 1. Overview
    await page.goto("/");
    await expect(page.getByRole("heading", { name: /Overview/i })).toBeVisible();
    await expect(page.getByText("Mathematical Simulation (ODE SIR/SI)")).toBeVisible();
    await expect(page.getByText(/Data Limitation \(D1\)/i)).toBeVisible();
    await page.waitForTimeout(800);
    await page.screenshot({ path: path.join(SCREENSHOT_DIR, "01_overview.png"), fullPage: true });

    // 2. Data
    const casesApi = await (await request.get("http://127.0.0.1:8000/api/v1/data/cases")).json();
    await page.getByRole("link", { name: "Data", exact: true }).click();
    await expect(page.getByRole("heading", { name: /Historical Surveillance/i })).toBeVisible();
    await expect(page.getByText(new RegExp(`${casesApi.length} calendar weeks`))).toBeVisible();
    await page.waitForTimeout(800);
    await page.screenshot({ path: path.join(SCREENSHOT_DIR, "02_data.png"), fullPage: true });

    // 3. Data Quality
    const qualApi = await (await request.get("http://127.0.0.1:8000/api/v1/data/quality")).json();
    await page.getByRole("link", { name: "Data Quality" }).click();
    await expect(page.getByRole("heading", { name: /Data Quality/i })).toBeVisible();
    const tableRows = page.locator("tbody tr");
    await expect(tableRows).toHaveCount(qualApi.by_year.length);
    await page.waitForTimeout(600);
    await page.screenshot({ path: path.join(SCREENSHOT_DIR, "03_quality.png"), fullPage: true });

    // 4. Forecast: change weather mode to observed (hindcast) and verify API parity
    await page.getByRole("link", { name: "Forecast", exact: true }).click();
    await expect(page.getByRole("heading", { name: /Interactive Forecast/i })).toBeVisible();
    await page.getByLabel("Forecast origin").selectOption("2014-09-22");
    await page.getByLabel("Weather mode").selectOption("observed");
    await expect(
      page.getByText(/Hindcast \(Uses Observed Future Weather\)/i)
    ).toBeVisible({ timeout: 30_000 });

    const fcApi = await (
      await request.post("http://127.0.0.1:8000/api/v1/forecast", {
        data: {
          origin: "2014-09-22",
          horizon_weeks: 12,
          weather_mode: "observed",
          capacity_per_week: 500,
        },
      })
    ).json();
    await expect(page.getByTestId("peak-week")).toHaveText(fcApi.primary_peak_week.toFixed(2));
    await expect(page.getByTestId("burden-simpson")).toHaveText(fcApi.burden_simpson.toFixed(1));
    await page.waitForTimeout(600);
    await page.screenshot({ path: path.join(SCREENSHOT_DIR, "04_forecast.png"), fullPage: true });

    // The API rejects an origin outside the data with a readable 422 problem response...
    const badOrigin = await request.post("http://127.0.0.1:8000/api/v1/forecast", {
      data: { origin: "1999-01-01", horizon_weeks: 12, weather_mode: "climatology" },
    });
    expect(badOrigin.status()).toBe(422);
    const badBody = await badOrigin.json();
    // ...and the page shows such a response as an alert instead of failing silently.
    await page.route("**/api/v1/forecast", (route) =>
      route.fulfill({
        status: 422,
        contentType: "application/problem+json",
        body: JSON.stringify(badBody),
      })
    );
    await page.getByLabel("Forecast origin").selectOption("2014-09-15");
    await expect(page.getByRole("alert")).toContainText(/1999-01-01|Invalid Input/i);
    await page.unroute("**/api/v1/forecast");

    // 5. Forecast vs Actual
    await page.getByRole("link", { name: "Forecast vs Actual" }).click();
    await expect(page.getByRole("heading", { name: /Forecast vs Actual/i })).toBeVisible();
    await page.waitForTimeout(800);
    await page.screenshot({ path: path.join(SCREENSHOT_DIR, "05_compare.png"), fullPage: true });

    // 6. Critical Temperature
    await page.getByRole("link", { name: "Critical Temp" }).click();
    await expect(page.getByRole("heading", { name: /Critical Temperature/i })).toBeVisible();
    await expect(page.getByText(/Scale Dependence Note/i)).toBeVisible();
    // The latest (late-season) fit has no roots; the 2013 build-up shows the full band.
    await page.getByRole("button", { name: "2013-08-26" }).click();
    await expect(page.getByText("Transmission possible")).toBeVisible({ timeout: 30_000 });
    await page.waitForTimeout(800);
    await page.screenshot({ path: path.join(SCREENSHOT_DIR, "06_thresholds.png"), fullPage: true });

    // 7. Scenario
    await page.getByRole("link", { name: "Scenario" }).click();
    await expect(page.getByRole("heading", { name: /Meteorological Sensitivity/i })).toBeVisible();
    await expect(page.getByTestId("scenario-peak-diff")).toBeVisible();
    await page.waitForTimeout(800);
    await page.screenshot({ path: path.join(SCREENSHOT_DIR, "07_scenario.png"), fullPage: true });

    // 8. Back-Test
    await page.getByRole("link", { name: "Back-Test" }).click();
    await expect(page.getByRole("heading", { name: /Chronological Back-Test/i })).toBeVisible();
    await expect(page.getByTestId("verdict-text")).toContainText(/beats both baselines|no demonstrated skill/i);
    await expect(page.getByTestId("warning-skill")).toBeVisible();
    await page.waitForTimeout(800);
    await page.screenshot({ path: path.join(SCREENSHOT_DIR, "08_backtest.png"), fullPage: true });
  });
});
