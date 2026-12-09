import { mkdtempSync, writeFileSync } from "node:fs";
import { tmpdir } from "node:os";
import { join } from "node:path";
import { describe, expect, it } from "vitest";
import { ROLLING_EVERY_HOURS, periods, recapCovered, regionSince, rollingEveryHours } from "../collector/recaps.ts";
import { REGION_SINCE } from "../collector/regions.ts";

const H = 3600;
const dirWith = (meta: object) => {
  const dir = mkdtempSync(join(tmpdir(), "region-recaps-"));
  writeFileSync(join(dir, "meta.json"), JSON.stringify(meta));
  return dir;
};

describe("recaps outside the US", () => {
  it("reads the region start from meta.json (US and old meta.json: 0)", () => {
    expect(regionSince(dirWith({ region: "eu", houses: [] }))).toBe(REGION_SINCE.eu);
    expect(regionSince(dirWith({ region: "us", houses: [] }))).toBe(0);
    expect(regionSince(dirWith({ houses: [] }))).toBe(0);
  });

  it("skips periods that start before the region collected anything", () => {
    const untilH = Date.UTC(2026, 11, 9, 14) / 1000 / H;
    const since = REGION_SINCE.eu;
    const covered = (kind: "daily" | "weekly" | "monthly") => periods(kind, untilH, 3).filter(([s, e]) => recapCovered(s, e, since)).map(([, , key]) => key);
    expect(covered("daily")).toEqual(["2026-12-09", "2026-12-08"]);
    expect(covered("weekly")).toEqual([]);
    expect(covered("monthly")).toEqual([]);
    // The US keeps every period after launch.
    expect(periods("monthly", untilH, 1).every(([s, e]) => recapCovered(s, e, 0))).toBe(true);
  });

  it("rebuilds the rolling weekly at the hours asked for", () => {
    expect(rollingEveryHours({})).toBe(ROLLING_EVERY_HOURS);
    expect(rollingEveryHours({ RECAPS_ROLLING_EVERY_H: "12" })).toBe(12);
    expect(rollingEveryHours({ RECAPS_ROLLING_EVERY_H: "x" })).toBe(ROLLING_EVERY_HOURS);
  });
});
