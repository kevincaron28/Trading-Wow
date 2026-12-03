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
  const DONE = { progress: true, pending: 0, oldestDue: null };
  it("counts failed runs in a row and keeps the last success", () => {
    let s = nextStatus(null, 10 * H, 10 * H + 600, true, DONE);
    expect(extrasProblem(s)).toBeNull();
    s = nextStatus(s, 11 * H, 11 * H + 600, false, DONE);
    expect(s.indexes).toEqual({ ok: 10 * H + 600, failedRuns: 1 });
    expect(extrasProblem(s)).toBeNull();
    s = nextStatus(s, 12 * H, 12 * H + 600, false, DONE);
    expect(extrasProblem(s)).toBe("indexes failed 2 runs in a row");
    s = nextStatus(s, 13 * H, 13 * H + 600, true, DONE);
    expect(extrasProblem(s)).toBeNull();
  });
  it("counts a recaps run that works through its backlog as behind, not failed", () => {
    let s = nextStatus(null, 10 * H, 10 * H + 600, true, DONE);
    // Houses take turns on the VM: each run builds some, the rest stays pending.
    for (let k = 11; k <= 20; k++) {
      s = nextStatus(s, k * H, k * H + 600, true, { progress: true, pending: 8, oldestDue: 9 * H });
      expect(extrasProblem(s)).toBeNull();
    }
    expect(s.recaps).toMatchObject({ ok: 10 * H + 600, failedRuns: 0, pending: 8 });
    // No progress for 2 runs in a row: alert.
    s = nextStatus(s, 21 * H, 21 * H + 600, true, { progress: false, pending: 8, oldestDue: 9 * H });
    expect(extrasProblem(s)).toBeNull();
    s = nextStatus(s, 22 * H, 22 * H + 600, true, { progress: false, pending: 8, oldestDue: 9 * H });
    expect(extrasProblem(s)).toBe("recaps made no progress 2 runs in a row (8 houses pending)");
    // Progress again, but the oldest recap has been due more than 48 hours: alert.
    s = nextStatus(s, 58 * H, 58 * H + 600, true, { progress: true, pending: 3, oldestDue: 9 * H });
    expect(extrasProblem(s)).toBe("recaps backlog: 3 houses pending, the oldest due 49 hours ago");
    // Backlog cleared.
    s = nextStatus(s, 59 * H, 59 * H + 600, true, DONE);
    expect(extrasProblem(s)).toBeNull();
    expect(s.recaps).toMatchObject({ ok: 59 * H + 600, failedRuns: 0, pending: 0, oldestDue: null });
  });
  it("flags recaps that have not run for 2 hours (runs dying before the extras)", () => {
    const s = nextStatus(null, 10 * H, 10 * H + 600, true, { progress: true, pending: 2, oldestDue: 9 * H });
    expect(extrasProblem({ ...s, prices: 13 * H, indexes: { ok: 13 * H, failedRuns: 0 } })).toBe("recaps have not run for 3 hours");
  });
  it("flags extras more than 2 hours behind the prices", () => {
    const s = { v: 1 as const, prices: 20 * H, indexes: { ok: 20 * H, failedRuns: 0 }, recaps: { ok: 17 * H, failedRuns: 1 } };
    expect(extrasProblem(s)).toBe("recaps are 3 hours behind the prices");
  });
});
