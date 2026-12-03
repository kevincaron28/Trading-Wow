import { describe, expect, it } from "vitest";
import { HourValues, houseArg } from "../collector/indexes";
import { PackedHistory, clearPackedCache, packRows, unpackRows } from "../collector/packed";
import { extrasProblem, nextStatus } from "../collector/extras-status";
import type { ItemHistory } from "../collector/store";

describe("HourValues", () => {
  it("reads like the Map it replaces", () => {
    const v = HourValues.from([[12, 5], [10, 3], [11, null], [14, 0]]);
    expect(v.get(10)).toBe(3);
    expect(v.get(11)).toBeUndefined();
    expect(v.get(12)).toBe(5);
    expect(v.get(13)).toBeUndefined();
    expect(v.get(14)).toBe(0);
    expect(v.get(9)).toBeUndefined();
    expect(v.get(99)).toBeUndefined();
    expect([...v.keys()]).toEqual([10, 12, 14]);
  });
  it("is empty without values", () => {
    const v = HourValues.from([[3, null]]);
    expect(v.get(3)).toBeUndefined();
    expect([...v.keys()]).toEqual([]);
  });
});

describe("houseArg", () => {
  it("reads --house", () => {
    expect(houseArg(["node", "x.ts", "dir", "--house", "113"])).toBe(113);
    expect(houseArg(["node", "x.ts", "dir"])).toBeNull();
  });
});

describe("packed histories", () => {
  it("give back exactly the rows of the file", () => {
    const h = [[100, 5, 7, 3, 1, null], [101, 5, 8, 3, 1, 2, 9], [102, 6, 8, 4, 2]];
    expect(unpackRows(packRows(h))).toEqual(h);
  });
  it("read like an ItemHistory, cached or not", () => {
    clearPackedCache();
    const src: ItemHistory = { h: [[100, 5, 7, 3, 1, null], [101, 5, 8, 3, 1, 2]], d: [[4, 7, 8, 7, 8, 3, 5]] };
    const p = new PackedHistory(src);
    expect(p.h).toEqual(src.h);
    expect(p.d).toEqual(src.d);
    expect(p.h).toBe(p.h);
    clearPackedCache();
    expect(p.h.at(-1)![0]).toBe(101);
  });
});

describe("extras status", () => {
  const H = 3600;
  it("counts failed runs in a row and keeps the last success", () => {
    let s = nextStatus(null, 10 * H, 10 * H + 600, true, true);
    expect(extrasProblem(s)).toBeNull();
    s = nextStatus(s, 11 * H, 11 * H + 600, false, true);
    expect(s.indexes).toEqual({ ok: 10 * H + 600, failedRuns: 1 });
    expect(extrasProblem(s)).toBeNull();
    s = nextStatus(s, 12 * H, 12 * H + 600, false, true);
    expect(extrasProblem(s)).toBe("indexes failed 2 runs in a row");
    s = nextStatus(s, 13 * H, 13 * H + 600, true, true);
    expect(extrasProblem(s)).toBeNull();
  });
  it("flags extras more than 2 hours behind the prices", () => {
    const s = { v: 1 as const, prices: 20 * H, indexes: { ok: 20 * H, failedRuns: 0 }, recaps: { ok: 17 * H, failedRuns: 1 } };
    expect(extrasProblem(s)).toBe("recaps are 3 hours behind the prices");
  });
});
