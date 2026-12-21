import { describe, expect, it } from "vitest";
import type { CaseRow, LatestForecastResponse, WeatherRow } from "../api/client";
import {
  buildObservations,
  buildPreparedness,
  dataFreshness,
  fourWeekChange,
  latestChange,
  readForecast,
  seasonalAverage,
  temperatureAnomaly,
} from "../lib/situation";

const row = (week: string, cases: number | null, interp = false): CaseRow => ({
  week_start: week,
  reported_cases: cases,
  is_interpolated: interp,
  case_definition: "confirmed",
  source_id: "t",
});

function weeks(start: string, n: number): string[] {
  const t0 = Date.parse(`${start}T00:00:00Z`);
  return Array.from({ length: n }, (_, i) => new Date(t0 + i * 7 * 86_400_000).toISOString().slice(0, 10));
}

function forecast(values: number[], start = "2017-11-27"): LatestForecastResponse {
  return {
    run_id: "r",
    forecast_origin: "2017-11-20",
    weather_mode: "climatology",
    beta0: 0.05,
    reporting_frac: null,
    code_version: "test",
    params: {},
    forecasts: weeks(start, values.length).map((w, i) => ({
      week_start: w,
      predicted_cases: values[i],
      lower: null,
      upper: null,
      risk_level: "High",
    })),
  };
}

describe("situation reading", () => {
  it("uses only reported weeks for the latest change and skips gap-filled ones", () => {
    const cases = [row("2017-11-06", 100), row("2017-11-13", 150, true), row("2017-11-20", 80)];
    const c = latestChange(cases);
    expect(c?.week).toBe("2017-11-20");
    expect(c?.prevWeek).toBe("2017-11-06");
    expect(c?.change).toBeCloseTo(-0.2);
  });

  it("needs eight reported weeks for the four-week comparison", () => {
    const ws = weeks("2017-09-04", 8);
    const full = ws.map((w, i) => row(w, i < 4 ? 10 : 20));
    expect(fourWeekChange(full)?.change).toBeCloseTo(1);
    const gap = full.map((r, i) => (i === 2 ? row(r.week_start, null) : r));
    expect(fourWeekChange(gap)).toBeNull();
  });

  it("averages the same week of earlier years only", () => {
    const cases = [
      row("2015-11-23", 100),
      row("2016-11-21", 300),
      row("2017-11-20", 50),
      row("2018-11-19", 999),
    ];
    const s = seasonalAverage(cases, "2017-11-20");
    expect(s?.years).toEqual([2015, 2016]);
    expect(s?.average).toBeCloseTo(200);
  });

  it("compares temperature with the same week in up to ten earlier years", () => {
    const weather: WeatherRow[] = ["2014-11-17", "2015-11-16", "2016-11-21", "2017-11-20"].map((w, i) => ({
      week_start: w,
      avg_temp: i === 3 ? 27 : 25,
      rainfall: 0,
      humidity: 50,
      is_interpolated: false,
      source_id: "t",
    }));
    const t = temperatureAnomaly(weather, "2017-11-20");
    expect(t?.normal).toBeCloseTo(25);
    expect(t?.diff).toBeCloseTo(2);
  });

  it("classifies the forecast trajectory", () => {
    expect(readForecast(forecast([190, 160, 90, 40]), 126)?.trajectory).toBe("rise-then-fall");
    expect(readForecast(forecast([130, 160, 200, 260]), 126)?.trajectory).toBe("rising");
    expect(readForecast(forecast([110, 90, 70, 50]), 126)?.trajectory).toBe("falling");
    expect(readForecast(forecast([125, 128, 124, 127]), 126)?.trajectory).toBe("stable");
    const r = readForecast(forecast([190, 160, 90, 40, 20]), 126);
    expect(r?.next4Total).toBe(480);
    expect(r?.peak.week).toBe("2017-11-27");
  });

  it("marks data older than 60 days as historical", () => {
    expect(dataFreshness("2017-11-20", new Date("2026-12-21T00:00:00Z")).historical).toBe(true);
    expect(dataFreshness("2026-12-14", new Date("2026-12-21T00:00:00Z")).historical).toBe(false);
  });

  it("builds observations and preparedness only from the inputs it is given", () => {
    const cases = [row("2017-11-13", 140), row("2017-11-20", 126)];
    const reading = readForecast(forecast([190, 160, 90, 40]), 126);
    const obs = buildObservations({ cases, weather: [], forecast: reading });
    expect(obs.map((o) => o.id)).toEqual(["week", "forecast"]);
    expect(obs[0].text).toContain("fell 10%");
    const prep = buildPreparedness({ level: "High", forecast: reading, capacity: 500 });
    expect(prep[0]).toContain("peaking at about 190");
    expect(prep.some((p) => p.includes("decline"))).toBe(true);
  });
});
