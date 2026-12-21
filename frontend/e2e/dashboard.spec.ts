import { expect, test } from "@playwright/test";
import path from "node:path";

const SCREENSHOT_DIR = path.resolve(process.cwd(), "..", "docs", "images");
const API = "http://127.0.0.1:8000/api/v1";

test.describe("Dengue EWS real-stack dashboard", () => {
  test("operational pages show real data that matches the API", async ({ page, request }) => {
    const risk = await (await request.get(`${API}/risk/current`)).json();
    const cases = await (await request.get(`${API}/data/cases`)).json();
    const nav = page.getByRole("navigation", { name: "Primary Navigation" });

    // 1. Overview: generated summary, warning level, historical notice, no technical jargon.
    await page.goto("/");
    await expect(page.getByRole("heading", { level: 1, name: /Dengue situation/i })).toBeVisible();
    await expect(page.getByTestId("historical-notice")).toContainText("Historical demonstration mode");
    await expect(page.getByTestId("data-scope")).toContainText("historical");
    await expect(page.getByTestId("situation-summary")).toContainText(/reported \d/);
    await expect(page.getByTestId("stat-risk")).toContainText(risk.risk_level);
    await expect(page.getByTestId("observations").locator("li").first()).toBeVisible();
    await expect(page.getByTestId("preparedness")).toBeVisible();
    await expect(page.getByTestId("prediction-provenance")).toContainText("OpenDengue");
    await expect(page.locator("main")).not.toContainText(/\bMAE\b|β₀/);
    await page.waitForTimeout(800);
    await page.screenshot({ path: path.join(SCREENSHOT_DIR, "01_overview.png"), fullPage: true });

    // 2. Dengue Trends: one table row per year in the data.
    // One row per year with a report; a week belongs to the year of its Thursday.
    const years = new Set(
      cases
        .filter((r: { reported_cases: number | null }) => r.reported_cases !== null)
        .map((r: { week_start: string }) =>
          new Date(Date.parse(`${r.week_start}T00:00:00Z`) + 3 * 86_400_000).getUTCFullYear()
        )
    );
    await nav.getByRole("link", { name: "Dengue Trends" }).click();
    await expect(page.getByRole("heading", { level: 1, name: "Dengue Trends" })).toBeVisible();
    await expect(page.getByTestId("year-table").locator("tbody tr")).toHaveCount(years.size);
    await page.waitForTimeout(800);
    await page.screenshot({ path: path.join(SCREENSHOT_DIR, "17_trends.png"), fullPage: true });

    // 3. Predictions: a past start week with observed weather is a hindcast; numbers match the API.
    await nav.getByRole("link", { name: "Predictions", exact: true }).click();
    await expect(page.getByRole("heading", { level: 1, name: "Predictions" })).toBeVisible();
    await page.getByLabel("Forecast origin").selectOption("2014-09-22");
    await page.getByLabel("Weather mode").selectOption("observed");
    await expect(page.getByText("Hindcast (uses observed future weather)")).toBeVisible({ timeout: 30_000 });

    const fcApi = await (
      await request.post(`${API}/forecast`, {
        data: { origin: "2014-09-22", horizon_weeks: 12, weather_mode: "observed", capacity_per_week: 500 },
      })
    ).json();
    await page.getByTestId("technical-details").locator("summary").click();
    await expect(page.getByTestId("peak-week")).toHaveText(fcApi.primary_peak_week.toFixed(2));
    await expect(page.getByTestId("burden-simpson")).toHaveText(fcApi.burden_simpson.toFixed(1));
    await page.waitForTimeout(600);
    await page.screenshot({ path: path.join(SCREENSHOT_DIR, "04_forecast.png"), fullPage: true });

    // The API rejects an origin outside the data with a readable 422 problem response...
    const badOrigin = await request.post(`${API}/forecast`, {
      data: { origin: "1999-01-01", horizon_weeks: 12, weather_mode: "climatology" },
    });
    expect(badOrigin.status()).toBe(422);
    const badBody = await badOrigin.json();
    // ...and the page shows such a response as an alert instead of failing silently.
    await page.route("**/api/v1/forecast", (route) =>
      route.fulfill({ status: 422, contentType: "application/problem+json", body: JSON.stringify(badBody) })
    );
    await page.getByLabel("Forecast origin").selectOption("2014-09-15");
    await expect(page.getByRole("alert")).toContainText(/1999-01-01|Invalid Input/i);
    await page.unroute("**/api/v1/forecast");

    // 4. Weather scenarios
    await page.goto("/predictions/scenario");
    await expect(page.getByRole("heading", { name: /Meteorological Sensitivity/i })).toBeVisible();
    await expect(page.getByTestId("scenario-peak-diff")).toBeVisible();
    await page.waitForTimeout(800);
    await page.screenshot({ path: path.join(SCREENSHOT_DIR, "07_scenario.png"), fullPage: true });

    // 5. Risk Map: only the national series has a level; no invented sub-national risk.
    await nav.getByRole("link", { name: "Risk Map" }).click();
    await expect(page.getByTestId("coverage-notice")).toContainText("This system covers one area");
    const coverage = page.getByTestId("coverage-table");
    await expect(coverage.locator("tbody tr").first()).toContainText(risk.risk_level);
    await expect(coverage.getByText("Not available").first()).toBeVisible();
    await page.waitForTimeout(500);
    await page.screenshot({ path: path.join(SCREENSHOT_DIR, "19_risk_map.png"), fullPage: true });

    // 6. Early Warnings: current level and the back-tested track record.
    await nav.getByRole("link", { name: "Early Warnings" }).click();
    await expect(page.getByTestId("current-warning")).toContainText(risk.risk_level);
    await expect(page.getByTestId("warning-track-record").locator("tbody tr")).toHaveCount(3);
    await page.waitForTimeout(500);
    await page.screenshot({ path: path.join(SCREENSHOT_DIR, "18_warnings.png"), fullPage: true });
  });

  test("data and methodology pages render, and old addresses redirect", async ({ page, request }) => {
    const casesApi = await (await request.get(`${API}/data/cases`)).json();
    const qualApi = await (await request.get(`${API}/data/quality`)).json();

    // Old address from v2 lands on the new page.
    await page.goto("/data");
    await expect(page).toHaveURL(/\/methodology\/data-sources$/);
    await expect(page.getByRole("heading", { level: 1, name: "Data Sources" })).toBeVisible();
    await expect(page.getByText(new RegExp(`${casesApi.length} calendar weeks`))).toBeVisible();
    await page.waitForTimeout(800);
    await page.screenshot({ path: path.join(SCREENSHOT_DIR, "02_data.png"), fullPage: true });

    await page.goto("/methodology/data-quality");
    await expect(page.getByRole("heading", { name: /Data Quality/i })).toBeVisible();
    await expect(page.locator("tbody tr")).toHaveCount(qualApi.by_year.length);
    await page.waitForTimeout(600);
    await page.screenshot({ path: path.join(SCREENSHOT_DIR, "03_quality.png"), fullPage: true });

    await page.goto("/methodology/models");
    await expect(page.getByRole("heading", { level: 1, name: "Mathematical Models" })).toBeVisible();

    await page.goto("/compare");
    await expect(page).toHaveURL(/\/methodology\/model-comparison$/);
    await expect(page.getByRole("heading", { name: /Forecast vs Actual/i })).toBeVisible();
    await page.waitForTimeout(800);
    await page.screenshot({ path: path.join(SCREENSHOT_DIR, "05_compare.png"), fullPage: true });

    await page.goto("/methodology/critical-temperature");
    await expect(page.getByRole("heading", { name: /Critical Temperature/i })).toBeVisible();
    await expect(page.getByText(/Scale Dependence Note/i)).toBeVisible();
    // The latest (late-season) fit has no roots; the 2013 build-up shows the full band.
    await page.getByRole("button", { name: "2013-08-26" }).click();
    await expect(page.getByText("Transmission possible")).toBeVisible({ timeout: 30_000 });
    await page.waitForTimeout(800);
    await page.screenshot({ path: path.join(SCREENSHOT_DIR, "06_thresholds.png"), fullPage: true });

    await page.goto("/methodology/backtesting");
    await expect(page.getByRole("heading", { name: /Chronological Back-Test/i })).toBeVisible();
    await expect(page.getByTestId("verdict-text")).toContainText(/beats both baselines|no demonstrated skill/i);
    await expect(page.getByTestId("warning-skill")).toBeVisible();
    await page.waitForTimeout(800);
    await page.screenshot({ path: path.join(SCREENSHOT_DIR, "08_backtest.png"), fullPage: true });

    const health = await (await request.get(`${API}/health`)).json();
    await page.goto("/methodology/parameters");
    await expect(page.getByRole("heading", { level: 1, name: "Technical Parameters" })).toBeVisible();
    await expect(page.locator("main")).toContainText(`v${health.code_version}`);
  });
});
