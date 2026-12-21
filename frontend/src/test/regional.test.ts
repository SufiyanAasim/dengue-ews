import { describe, expect, it } from "vitest";
import type { OutlookResponse, RegionOutlook } from "../api/client";
import {
  byUrgency,
  changeText,
  forecastSentence,
  headline,
  nowSentence,
  preparedness,
  seasonSentence,
  timingSentence,
  weekEnd,
} from "../lib/regional";

const point = (i: number, cases: number) => ({
  week_start: new Date(Date.parse("2026-11-16T00:00:00Z") + i * 7 * 86_400_000).toISOString().slice(0, 10),
  weeks_ahead: i,
  cases,
  lower: cases / 2,
  upper: cases * 2,
  reported: null,
});

function region(over: Partial<RegionOutlook> = {}): RegionOutlook {
  return {
    region: "sindh",
    name: "Sindh",
    population: 1,
    origin: "2026-11-16",
    current_cases: 238,
    previous_cases: 300,
    four_week_mean: 280,
    previous_four_week_mean: 320,
    cases_per_100k: 0.43,
    same_season: { years: 3, mean: 400, last_year: 500 },
    highest_on_record: 900,
    highest_week: "2025-10-27",
    limits: { Elevated: 200, High: 400, Critical: 700 },
    current_level: "Elevated",
    expected_level: "Elevated",
    possible_level: "High",
    trend: "decreasing",
    warning: "watch",
    first_week_high: null,
    peak_week: null,
    forecast: [230, 220, 210, 200].map((c, i) => point(i + 1, c)),
    ...over,
  };
}

const outlook = (regions: RegionOutlook[]): OutlookResponse => ({
  latest_week: "2026-11-16",
  days_since_week_end: 30,
  interval: 0.8,
  warning_window_weeks: 4,
  level_percentiles: { Elevated: 75, High: 90, Critical: 97.5 },
  model: "m",
  regions,
  not_forecast: [],
});

describe("regional sentences", () => {
  it("ends a week on Sunday", () => {
    expect(weekEnd("2026-11-16")).toBe("2026-11-22");
  });

  it("describes the change from the week before", () => {
    expect(changeText(238, 300)).toBe("21% fewer than the week before (300)");
    expect(changeText(150, 100)).toBe("50% more than the week before (100)");
    expect(changeText(102, 100)).toContain("about the same");
    expect(changeText(40, 0)).toBe("up from none the week before");
    expect(changeText(4, 2)).toBe("compared with 2 the week before");
    expect(changeText(0, 0)).toBe("as in the week before");
    expect(changeText(4, null)).toBe("");
  });

  it("does not leave a dangling comma when the week before was not reported", () => {
    expect(nowSentence(region({ previous_cases: null }))).toBe(
      "Sindh reported 238 suspected dengue cases in the week of 16 Nov 2026.",
    );
  });

  it("compares with the season only when at least two years are available", () => {
    expect(seasonSentence(region())).toContain("below the average of 400");
    expect(seasonSentence(region({ same_season: { years: 1, mean: 400, last_year: 400 } }))).toBeNull();
  });

  it("states the four-week forecast with its range", () => {
    expect(forecastSentence(region())).toBe(
      "Cases are expected to fall: about 200 in the week of 14 Dec 2026 (likely range 100 to 400).",
    );
  });

  it("names the week the High level is reached", () => {
    const r = region({ warning: "warning", first_week_high: "2026-11-30", peak_week: "2026-12-07" });
    expect(timingSentence(r)).toContain("expected to be reached in the week of 30 Nov 2026");
    expect(timingSentence(r)).toContain("peak expected around the week of 7 Dec 2026");
    expect(timingSentence(region())).toContain("upper end of the range reaches it");
    expect(timingSentence(region({ warning: "none" }))).toContain("not expected within the next 4 weeks");
  });

  it("puts warned provinces first and names them in the headline", () => {
    const o = outlook([
      region({ region: "balochistan", name: "Balochistan", warning: "none", current_level: "Normal" }),
      region(),
      region({ region: "kp", name: "Khyber Pakhtunkhwa", warning: "warning", current_level: "High" }),
    ]);
    expect(byUrgency(o).map((r) => r.region)).toEqual(["kp", "sindh", "balochistan"]);
    expect(headline(o)).toBe("Outbreak warning for Khyber Pakhtunkhwa. Watch for Sindh.");
    expect(headline(outlook([region({ current_level: "High" })]))).toBe(
      "Cases are still high in Sindh. Watch for Sindh.",
    );
    expect(headline(outlook([region({ warning: "none" })]))).toContain("No outbreak warning");
  });

  it("suggests extra preparation only when there is a signal", () => {
    expect(preparedness(region({ warning: "none" }))).toHaveLength(1);
    expect(preparedness(region({ warning: "warning" }))[0]).toContain("Sindh");
    expect(preparedness(region({ current_level: "High" }))[0]).toContain("still high");
  });
});
