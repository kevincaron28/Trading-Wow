import { mkdirSync, mkdtempSync, writeFileSync } from "node:fs";
import { tmpdir } from "node:os";
import { join } from "node:path";
import { describe, expect, it } from "vitest";
import { LOOKBACK, legacyWeeklyEnd, periods, recapCovered, recapsDueSince, regionOf, sinceFor, type RecapList } from "../collector/recaps.ts";
import { WEEKLY_RESET, isWeeklyReset, lastWeeklyReset } from "../collector/regions.ts";
import { staleRecaps } from "../collector/merge-gaps.ts";
import { endsAt } from "../collector/recap-ai.ts";
import { bucketStart } from "../src/lib/candles.ts";

const H = 3_600;
const at = (y: number, m: number, d: number, h: number) => Date.UTC(y, m - 1, d, h) / 1000;
const iso = (hour: number) => new Date(hour * H * 1000).toISOString();
const week = (untilH: number, region: "us" | "eu" | "kr" | "tw" = "us") => {
  const [w] = periods("weekly", untilH, 1, region);
  return [iso(w![0]), iso(w![1]), w![2]];
};

describe("weekly resets (Blizzard, 3 Dec 2026)", () => {
  it("US Tuesday 15:00, Europe Wednesday 04:00, Korea and Taiwan Wednesday 23:00 UTC", () => {
    expect(WEEKLY_RESET).toEqual({ us: { day: 2, hour: 15 }, eu: { day: 3, hour: 4 }, kr: { day: 3, hour: 23 }, tw: { day: 3, hour: 23 } });
    expect(lastWeeklyReset(at(2026, 12, 18, 12))).toBe(at(2026, 12, 15, 15));
    expect(lastWeeklyReset(at(2026, 12, 18, 12), "eu")).toBe(at(2026, 12, 16, 4));
    expect(lastWeeklyReset(at(2026, 12, 18, 12), "kr")).toBe(at(2026, 12, 16, 23));
    expect(lastWeeklyReset(at(2026, 12, 22, 15))).toBe(at(2026, 12, 22, 15)); // the reset itself
    expect(lastWeeklyReset(at(2026, 12, 22, 15) - 1)).toBe(at(2026, 12, 15, 15));
    expect(isWeeklyReset(at(2026, 12, 22, 15))).toBe(true);
    expect(isWeeklyReset(at(2026, 12, 21, 13))).toBe(false); // an old Monday week's end
  });

  it("starts the weekly candles at the same US reset", () => {
    expect(bucketStart(at(2026, 12, 22, 15), "1w")).toBe(lastWeeklyReset(at(2026, 12, 22, 15)));
    expect(bucketStart(at(2026, 12, 25, 9), "1w")).toBe(lastWeeklyReset(at(2026, 12, 25, 9)));
  });

  it("stays at 15:00 UTC across the daylight saving changes (fixed in UTC)", () => {
    expect(lastWeeklyReset(at(2027, 3, 18, 0))).toBe(at(2027, 3, 16, 15)); // after the US change (14 Mar 2027)
    expect(lastWeeklyReset(at(2027, 4, 1, 0), "eu")).toBe(at(2027, 3, 31, 4)); // after the EU change (28 Mar 2027)
    expect(lastWeeklyReset(at(2027, 11, 10, 0))).toBe(at(2027, 11, 9, 15)); // after the clocks go back (7 Nov 2027)
  });
});

describe("weekly recap periods: reset to reset", () => {
  it("runs from one US reset to the next, keyed by the reset day", () => {
    expect(week(at(2026, 12, 25, 9) / H)).toEqual(["2026-12-15T15:00:00.000Z", "2026-12-22T15:00:00.000Z", "2026-12-22"]);
  });

  it("waits for the first snapshot after the reset (hour 15, about 15:25 UTC)", () => {
    // The 14:xx snapshot is the last of the old week; until the 15:xx one is in, the newest week is the one before.
    expect(week(at(2026, 12, 22, 14) / H)[2]).toBe("2026-12-15");
    expect(week(at(2026, 12, 22, 15) / H)[2]).toBe("2026-12-22");
    // The daily of the reset day (13:00 UTC) is unchanged and comes first.
    expect(periods("daily", at(2026, 12, 22, 13) / H, 1)[0]![2]).toBe("2026-12-22");
  });

  it("uses each region's own reset", () => {
    const until = at(2026, 12, 25, 9) / H;
    expect(week(until, "eu")).toEqual(["2026-12-16T04:00:00.000Z", "2026-12-23T04:00:00.000Z", "2026-12-23"]);
    expect(week(until, "kr")).toEqual(["2026-12-16T23:00:00.000Z", "2026-12-23T23:00:00.000Z", "2026-12-23"]);
    expect(week(until, "tw")).toEqual(week(until, "kr"));
  });

  it("gives back-to-back weeks of exactly 168 hours", () => {
    const ws = periods("weekly", at(2027, 4, 1, 0) / H, 8);
    for (const [s, e] of ws) expect(e - s).toBe(168);
    for (let i = 1; i < ws.length; i++) expect(ws[i]![1]).toBe(ws[i - 1]![0]);
  });
});

describe("from the Monday weeks to reset-to-reset weeks", () => {
  const legacy: RecapList = {
    v: 1,
    daily: [],
    weekly: [["2026-12-14", at(2026, 12, 7, 13), at(2026, 12, 14, 13)], ["2026-12-07", at(2026, 11, 30, 13), at(2026, 12, 7, 13)]],
    monthly: [],
  };

  it("finds the last Monday week, and ignores reset weeks", () => {
    expect(legacyWeeklyEnd(legacy)).toBe(at(2026, 12, 14, 13));
    expect(legacyWeeklyEnd({ weekly: [["2026-12-22", at(2026, 12, 15, 15), at(2026, 12, 22, 15)], ...legacy.weekly] })).toBe(at(2026, 12, 14, 13));
    expect(legacyWeeklyEnd({ weekly: [] })).toBe(0);
    expect(legacyWeeklyEnd(null)).toBe(0);
  });

  it("builds no reset week overlapping a Monday week: the first one is 15 to 22 Dec", () => {
    const from = sinceFor("weekly", 0, legacyWeeklyEnd(legacy));
    const covered = (untilH: number) => periods("weekly", untilH, LOOKBACK.weekly).filter(([s, e]) => recapCovered(s, e, from)).map(([, , k]) => k);
    expect(covered(at(2026, 12, 18, 12) / H)).toEqual([]); // 8–15 Dec would overlap the week to 14 Dec
    expect(covered(at(2026, 12, 22, 15) / H)).toEqual(["2026-12-22"]);
    expect(covered(at(2026, 12, 29, 16) / H)).toEqual(["2026-12-29", "2026-12-22"]);
    // A Monday week to 21 Dec (made if this ships after 21 Dec 13:30 UTC) moves the first reset week to 22–29 Dec.
    const later = sinceFor("weekly", 0, at(2026, 12, 21, 13));
    expect(periods("weekly", at(2026, 12, 29, 16) / H, 2).filter(([s, e]) => recapCovered(s, e, later)).map(([, , k]) => k)).toEqual(["2026-12-29"]);
    // The daily and the monthly are not held back.
    expect(sinceFor("daily", 5, 99)).toBe(5);
    expect(sinceFor("monthly", 5, 99)).toBe(5);
  });

  it("is due only once the reset week can be built (collector VM --if-due)", () => {
    const dir = mkdtempSync(join(tmpdir(), "weekly-reset-"));
    const rd = join(dir, "recap", "113");
    mkdirSync(rd, { recursive: true });
    mkdirSync(join(dir, "weekly"));
    writeFileSync(join(rd, "list.json"), JSON.stringify(legacy));
    const fill = (untilH: number) => {
      writeFileSync(join(dir, "weekly", "113.json"), JSON.stringify({ end: untilH * H }));
      for (const kind of ["daily", "monthly"] as const) for (const [, , key] of periods(kind, untilH, 7)) writeFileSync(join(rd, `${kind}-${key}.json`), "{}");
    };
    const fri = at(2026, 12, 18, 12) / H;
    fill(fri);
    expect(recapsDueSince(dir, 113, fri)).toBeNull(); // the 8–15 Dec week is skipped, nothing else missing
    const tue = at(2026, 12, 22, 15) / H;
    fill(tue);
    expect(recapsDueSince(dir, 113, tue)).toBe(at(2026, 12, 22, 15)); // the 15–22 Dec week, due since the reset
    writeFileSync(join(rd, "weekly-2026-12-22.json"), "{}");
    expect(recapsDueSince(dir, 113, tue)).toBeNull();
    expect(recapsDueSince(dir, 113, tue - 1)).toBeNull(); // 14:xx: not yet a new week
  });

  it("reads the region from meta.json (none: the US) and uses its reset", () => {
    const dir = mkdtempSync(join(tmpdir(), "weekly-reset-eu-"));
    expect(regionOf(dir)).toBe("us");
    writeFileSync(join(dir, "meta.json"), JSON.stringify({ region: "eu", houses: [] }));
    expect(regionOf(dir)).toBe("eu");
    const rd = join(dir, "recap", "113");
    mkdirSync(rd, { recursive: true });
    writeFileSync(join(rd, "weekly-2026-12-23.json"), "{}");
    writeFileSync(join(rd, "weekly-2026-12-22.json"), "{}");
    // A filled hour in the EU week 16–23 Dec deletes that week only (the US-shaped key is not the EU's).
    const gone = staleRecaps(dir, 113, new Set([at(2026, 12, 20, 0) / H]), at(2026, 12, 25, 0) / H);
    expect(gone).toEqual(["weekly-2026-12-23"]);
  });
});

describe("the AI summary's period", () => {
  it("ends at the weekly reset for a reset week, at 13:00 UTC otherwise", () => {
    expect(endsAt({ kind: "weekly", end: at(2026, 12, 22, 15) })).toBe("15:00 UTC (weekly reset)");
    expect(endsAt({ kind: "weekly", end: at(2026, 12, 23, 4) })).toBe("04:00 UTC (weekly reset)");
    expect(endsAt({ kind: "weekly", end: at(2026, 12, 14, 13) })).toBe("13:00 UTC"); // an old Monday week
    expect(endsAt({ kind: "daily", end: at(2026, 12, 22, 13) })).toBe("13:00 UTC");
    expect(endsAt({ kind: "monthly", end: at(2027, 1, 1, 13) })).toBe("13:00 UTC");
  });
});
