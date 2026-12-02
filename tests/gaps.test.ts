import { describe, expect, it } from "vitest";
import { mkdtempSync, mkdirSync, writeFileSync, existsSync } from "node:fs";
import { tmpdir } from "node:os";
import { join } from "node:path";
import { gapRows } from "../collector/backfill-gaps";
import { mergeItem, staleRecaps } from "../collector/merge-gaps";
import { periods } from "../collector/recaps";
import { filledHours, type ItemHistory } from "../collector/store";
import { splitEarly } from "../collector/private-provenance";
import { coverageFrom, runs } from "../collector/coverage-hours";

const H = 498_900; // an hour index (late November 2026)

describe("recovered hours (AHledger)", () => {
  it("keeps only AHledger points in our missing hours, with a median and a min", () => {
    const t = (h: number) => new Date(h * 3_600_000).toISOString();
    const series = [
      { t: t(H), min: 10, median: 12, quantity: 5, auctions: 2 },
      { t: t(H + 1), min: 11, median: 13, quantity: 6, auctions: 3 },
      { t: t(H + 2), min: null, median: 14, quantity: 1, auctions: 1 },
      { t: t(H + 3), min: 9, median: 0, quantity: 1, auctions: 1 },
    ];
    expect(gapRows(series, new Set([H + 1, H + 2, H + 3]))).toEqual([[H + 1, 13, 11, 6, 3]]);
  });

  it("adds a recovered hour only where the house has no snapshot, as an ordinary row without sales, and rebuilds the day", () => {
    const history: ItemHistory = { h: [[H - 1, 100, 110, 5, 2, 3], [H + 2, 100, 120, 5, 2, 1]], d: [] };
    const houseHours = new Set([H - 1, H + 2, H + 3]); // H+3: the house had a snapshot, the item was not listed
    const added = mergeItem(history, [[H, 115, 105, 4, 2], [H + 2, 999, 999, 1, 1], [H + 3, 50, 40, 1, 1], [H - 500, 1, 1, 1, 1]], houseHours, H - 400);
    expect(added).toBe(1);
    expect(history.h.map((r) => r[0])).toEqual([H - 1, H, H + 2]);
    // An ordinary row: nothing in the published data says where it came from.
    expect(history.h[1]).toEqual([H, 105, 115, 4, 2, null]);
    // Our own hour is untouched.
    expect(history.h[2]![2]).toBe(120);
    expect(history.d.length).toBeGreaterThan(0);
    // Nothing more to add the second time.
    expect(mergeItem(history, [[H, 115, 105, 4, 2]], houseHours, H - 400)).toBe(0);
  });

  it("deletes the recaps (within the look-back) that cover a recovered hour, so they are rebuilt", () => {
    const dir = mkdtempSync(join(tmpdir(), "gaps-"));
    const latestH = Date.UTC(2026, 11, 2, 14) / 3_600_000;
    mkdirSync(join(dir, "recap", "113"), { recursive: true });
    const daily = periods("daily", latestH, 7);
    for (const [, , key] of daily) writeFileSync(join(dir, "recap", "113", `daily-${key}.json`), "{}");
    const [start, end, key] = daily[2]!;
    const gone = staleRecaps(dir, 113, new Set([start + 5]), latestH);
    expect(gone).toContain(`daily-${key}`);
    expect(existsSync(join(dir, "recap", "113", `daily-${key}.json`))).toBe(false);
    // The other days stay.
    expect(existsSync(join(dir, "recap", "113", `daily-${daily[4]![2]}.json`))).toBe(true);
    expect(end).toBeGreaterThan(start);
  });
});

describe("private provenance", () => {
  it("strips the source from published early rows and keeps it apart", () => {
    const split = splitEarly({ 5: [[20762, 250, 200, 72, 5], [20763, 125, 125, 60, 1]], 6: [[20762, 10, 9, 1]] })!;
    expect(split.published).toEqual({ 5: [[20762, 250, 200, 72], [20763, 125, 125, 60]], 6: [[20762, 10, 9, 1]] });
    expect(split.sources).toEqual({ 5: [[20762, 5], [20763, 1]] });
    expect(splitEarly({ 6: [[20762, 10, 9, 1]] })).toBeNull();
  });

  it("reads the filled hours from the collector's private state, empty elsewhere", () => {
    const dir = mkdtempSync(join(tmpdir(), "prov-"));
    expect(filledHours(dir, 113).size).toBe(0);
    mkdirSync(join(dir, "state", "provenance"), { recursive: true });
    writeFileSync(join(dir, "state", "provenance", "filled.json"), JSON.stringify({ 113: { 1: [H, H + 1] } }));
    expect([...filledHours(dir, 113)]).toEqual([H, H + 1]);
    expect(filledHours(dir, 110).size).toBe(0);
  });
});

describe("hourly coverage", () => {
  it("lists missing hours between snapshots, and partial snapshots", () => {
    const hours = new Map<number, number | null>([[H, 1000], [H + 1, 990], [H + 4, 1000], [H + 5, 300]]);
    const c = coverageFrom(113, hours)!;
    expect(c.missing).toEqual([H + 2, H + 3]);
    expect(c.partial).toEqual([[H + 5, 300]]);
    expect(runs([1, 2, 3, 7, 9, 10])).toEqual([[1, 3], [7, 7], [9, 10]]);
  });
});
