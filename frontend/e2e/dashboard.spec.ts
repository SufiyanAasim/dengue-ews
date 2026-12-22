import { expect, test } from "@playwright/test";
import path from "node:path";

const SCREENSHOT_DIR = path.resolve(process.cwd(), "..", "docs", "images");
const API = "http://127.0.0.1:8000/api/v1";

test.describe("Dengue EWS real-stack dashboard", () => {
  test("operational pages show the provincial data and forecasts from the API", async ({ page, request }) => {
    const outlook = await (await request.get(`${API}/regional/outlook`)).json();
    const kp = outlook.regions.find((r: { region: string }) => r.region === "kp");
    const n = (v: number) => Math.round(v).toLocaleString("en-US");
    const nav = page.getByRole("navigation", { name: "Primary Navigation" });

    // 1. Overview: every forecast province with its latest count, and the ones without a forecast named.
    await page.goto("/");
    await expect(page.getByRole("heading", { level: 1, name: /Dengue situation/i })).toBeVisible();
    await expect(page.getByTestId("bulletin-notice")).toContainText("suspected cases");
    const provinces = page.getByTestId("province-table").locator("tbody tr");
    await expect(provinces).toHaveCount(outlook.regions.length + outlook.reference.length);
    for (const r of outlook.regions)
      await expect(provinces.filter({ hasText: r.name })).toContainText(n(r.current_cases));
    await provinces.filter({ hasText: "Punjab" }).getByRole("button").click();
    await expect(page.getByTestId("reference-table").locator("tbody tr")).toHaveCount(12);
    await page.getByTestId("province-table").getByRole("button", { name: "Islamabad" }).click();
    await expect(page.getByTestId("trial-note")).toBeVisible();
    await page.getByTestId("province-table").getByRole("button", { name: kp.name }).click();
    await expect(page.getByTestId("stat-last-week")).toContainText(n(kp.current_cases));
    await expect(page.getByTestId("situation-summary")).toContainText(`${kp.name} reported`);
    await expect(page.getByTestId("preparedness").locator("li").first()).toBeVisible();
    await page.waitForTimeout(800);
    await page.screenshot({ path: path.join(SCREENSHOT_DIR, "01_overview.png"), fullPage: true });

    // 2. Dengue Trends: Punjab's unreported weeks are counted as missing, not as zero.
    const quality = await (await request.get(`${API}/regional/quality`)).json();
    await nav.getByRole("link", { name: "Dengue Trends" }).click();
    await expect(page.getByRole("heading", { level: 1, name: "Dengue Trends" })).toBeVisible();
    await expect(page.getByTestId("year-table").locator("tbody tr").first()).toBeVisible();
    await page.waitForTimeout(800);
    await page.screenshot({ path: path.join(SCREENSHOT_DIR, "17_trends.png"), fullPage: true });
    await page.getByRole("radio", { name: "Punjab" }).click();
    const punjab = quality.regions.punjab;
    await expect(page.getByTestId("weeks-reported")).toContainText(`${punjab.weeks_reported} of ${punjab.weeks_in_run}`);

    // 3. Predictions: "Run forecast" fits the model on the server for the chosen week.
    const past = { region: "kp", origin: "2025-09-01", horizon_weeks: 8 };
    const fc = await (await request.post(`${API}/regional/forecast`, { data: past })).json();
    await nav.getByRole("link", { name: "Predictions", exact: true }).click();
    await expect(page.getByRole("heading", { level: 1, name: "Predictions" })).toBeVisible();
    await page.getByRole("radio", { name: kp.name }).click();
    await page.getByLabel("Start week (data up to)").selectOption(past.origin);
    await page.getByLabel("Weeks ahead").selectOption("8");
    await expect(page.getByTestId("forecast-table")).toHaveCount(0);
    await page.getByRole("button", { name: "Run forecast" }).click();
    await expect(page.getByTestId("run-status")).toContainText(`${fc.training_weeks} weeks`, { timeout: 30_000 });
    const rows = page.getByTestId("forecast-table").locator("tbody tr");
    await expect(rows).toHaveCount(8);
    for (const [i, p] of fc.forecast.entries()) {
      await expect(rows.nth(i).locator("td").nth(2)).toHaveText(n(p.cases));
      await expect(rows.nth(i).locator("td").nth(4)).toHaveText(n(p.reported));
    }
    await expect(page.getByTestId("what-happened")).toContainText("of 8 reported weeks");
    await page.waitForTimeout(600);
    await page.screenshot({ path: path.join(SCREENSHOT_DIR, "04_forecast.png"), fullPage: true });

    // Islamabad runs as a trial; Punjab shows its last reported season instead of a forecast.
    await page.getByRole("radio", { name: "Islamabad" }).click();
    await expect(page.getByTestId("trial-note")).toBeVisible();
    await expect(page.getByTestId("forecast-table").locator("tbody tr").first()).toBeVisible();
    await page.getByRole("radio", { name: "Punjab" }).click();
    const season = outlook.reference[0].last_season.weeks;
    await expect(page.getByTestId("reference-table").locator("tbody tr").first()).toContainText(n(season[0].cases));
    await expect(page.getByRole("button", { name: "Run forecast" })).toHaveCount(0);
    await page.waitForTimeout(400);
    await page.screenshot({ path: path.join(SCREENSHOT_DIR, "23_punjab.png"), fullPage: true });
    await page.getByRole("radio", { name: kp.name }).click();
    await page.getByLabel("Start week (data up to)").selectOption(past.origin);

    // A rejected request is shown as an alert instead of failing silently.
    const bad = await request.post(`${API}/regional/forecast`, { data: { ...past, origin: "1999-01-04" } });
    expect(bad.status()).toBe(422);
    const badBody = await bad.text();
    await page.route("**/api/v1/regional/forecast", (route) =>
      route.fulfill({ status: 422, contentType: "application/problem+json", body: badBody })
    );
    await page.getByRole("button", { name: "Run forecast" }).click();
    await expect(page.getByRole("alert")).toBeVisible();
    await page.unroute("**/api/v1/regional/forecast");

    // 4. Risk Map: levels only where there is a forecast; districts are the reported counts.
    const districts = await (await request.get(`${API}/regional/districts?region=kp`)).json();
    await nav.getByRole("link", { name: "Risk Map" }).click();
    await expect(page.getByTestId("province-map").getByRole("button", { name: new RegExp(kp.name) })).toHaveAttribute(
      "aria-label",
      new RegExp(kp.current_level)
    );
    await expect(page.getByTestId("district-table").locator("tbody tr")).toHaveCount(districts.districts.length);
    await page.waitForTimeout(500);
    await page.screenshot({ path: path.join(SCREENSHOT_DIR, "19_risk_map.png"), fullPage: true });
    await page.getByTestId("province-map").getByRole("button", { name: /Punjab/ }).press("Enter");
    await expect(page.getByTestId("map-detail")).toContainText("no level, warning or forecast is given");
    await page.getByRole("radio", { name: "Sindh" }).click();
    await expect(page.getByTestId("karachi-note")).toContainText("far too few");

    // 5. Early Warnings: one card per province and three rows each in the track record.
    await nav.getByRole("link", { name: "Early Warnings" }).click();
    for (const r of outlook.regions) {
      const label = { none: "No warning", watch: "Watch", alert: "Alert", warning: "Warning" }[r.warning as "none"];
      await expect(page.getByTestId(`warning-${r.region}`)).toContainText(label);
    }
    await expect(page.getByTestId("warning-track-record").locator("tbody tr")).toHaveCount(outlook.regions.length * 3);
    await page.waitForTimeout(500);
    await page.screenshot({ path: path.join(SCREENSHOT_DIR, "18_warnings.png"), fullPage: true });

    // 6. Weather: observed weather is shown even when the live forecast cannot be reached.
    await nav.getByRole("link", { name: "Weather", exact: true }).click();
    await expect(page.getByRole("heading", { level: 1, name: /Weather/ })).toBeVisible();
    await expect(page.getByTestId("weather-summary")).toContainText("averaged");
    await expect(page.getByTestId("weather-test").locator("tbody tr")).toHaveCount(3);
    await page.waitForTimeout(800);
    await page.screenshot({ path: path.join(SCREENSHOT_DIR, "20_environment.png"), fullPage: true });
  });

  test("the provincial forecast validation shows the stored back-test", async ({ page, request }) => {
    const e = await (await request.get(`${API}/regional/evaluation?region=sindh`)).json();
    await page.goto("/methodology/validation");
    await expect(page.getByRole("heading", { level: 1, name: "Forecast Validation" })).toBeVisible();
    await expect(page.getByTestId("model-choice").locator("tbody tr")).toHaveCount(Object.keys(e.models).length);
    await expect(page.getByTestId("test-scores")).toContainText(e.test["1-4"].seasonal_growth.mae.toFixed(1));
    await expect(page.getByTestId("warning-history").locator("tbody tr")).toHaveCount(e.warning_history.length);
    await page.waitForTimeout(500);
    await page.screenshot({ path: path.join(SCREENSHOT_DIR, "21_validation.png"), fullPage: true });
  });

  test("the national study still runs the host-vector model", async ({ page, request }) => {
    await page.goto("/methodology/national/forecast");
    await page.getByLabel("Start week (data up to)").selectOption("2014-09-22");
    await page.getByLabel("Weather mode").selectOption("observed");
    await expect(page.getByText("Hindcast (uses observed future weather)")).toBeVisible({ timeout: 30_000 });
    const fc = await (
      await request.post(`${API}/forecast`, {
        data: { origin: "2014-09-22", horizon_weeks: 12, weather_mode: "observed", capacity_per_week: 500 },
      })
    ).json();
    await page.getByTestId("technical-details").locator("summary").click();
    await expect(page.getByTestId("peak-week")).toHaveText(fc.primary_peak_week.toFixed(2));
    await expect(page.getByTestId("burden-simpson")).toHaveText(fc.burden_simpson.toFixed(1));
    await page.waitForTimeout(600);
    await page.screenshot({ path: path.join(SCREENSHOT_DIR, "22_host_vector_forecast.png"), fullPage: true });

    await page.goto("/methodology/national/trends");
    await expect(page.getByTestId("year-table")).toBeVisible();

    // The address used in v3.0.0 lands on the moved page.
    await page.goto("/predictions/scenario");
    await expect(page).toHaveURL(/\/methodology\/national\/scenarios$/);
    await expect(page.getByRole("heading", { name: /Meteorological Sensitivity/i })).toBeVisible();
    await expect(page.getByTestId("scenario-peak-diff")).toBeVisible();
    await page.waitForTimeout(800);
    await page.screenshot({ path: path.join(SCREENSHOT_DIR, "07_scenario.png"), fullPage: true });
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
    await expect(page.getByRole("heading", { level: 1, name: "Data Quality" })).toBeVisible();
    await expect(page.getByTestId("regional-quality").locator("tbody tr")).toHaveCount(5);
    await expect(page.getByTestId("national-quality").locator("tbody tr")).toHaveCount(qualApi.by_year.length);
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
