import { describe, expect, it } from "vitest";
import { dataFreshness, isoWeek, observedRows } from "../lib/situation";

const row = (week: string, cases: number | null, interp = false) => ({
  week_start: week,
  reported_cases: cases,
  is_interpolated: interp,
  case_definition: "confirmed",
  source_id: "t",
});

describe("situation reading", () => {
  it("keeps only reported weeks, oldest first", () => {
    const rows = [row("2017-11-20", 80), row("2017-11-13", 150, true), row("2017-11-06", 100), row("2017-10-30", null)];
    expect(observedRows(rows)).toEqual([
      { week: "2017-11-06", cases: 100 },
      { week: "2017-11-20", cases: 80 },
    ]);
  });

  it("marks data older than 60 days as historical", () => {
    expect(dataFreshness("2017-11-20", new Date("2026-12-21T00:00:00Z")).historical).toBe(true);
    expect(dataFreshness("2026-12-14", new Date("2026-12-21T00:00:00Z")).historical).toBe(false);
  });

  it("numbers weeks by the ISO rule", () => {
    expect(isoWeek("2024-12-30")).toBe(1);
    expect(isoWeek("2026-11-16")).toBe(47);
  });
});
