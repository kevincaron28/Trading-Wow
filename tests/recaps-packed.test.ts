import { describe, expect, it } from "vitest";
import { PackedHistory, clearPackedCache, latestRowPacked } from "../collector/packed";
import { hourSpan, quoteAt, salesHours, smoothAt, sumIn } from "../collector/weekly";
import { withPrices, extrasProblem } from "../collector/extras-status";
import { latestRow, type HourRow, type ItemHistory } from "../collector/store";

/** A deterministic random history: gaps of 1–15 hours, sold counts missing, zero, -1 or positive, rows of 5–7 values. */
function randomHistory(seed: number, rows: number): ItemHistory {
  let s = seed;
  const rnd = () => ((s = (s * 1_103_515_245 + 12_345) % 2_147_483_648) / 2_147_483_648);
  const h: HourRow[] = [];
  let hour = 500_000;
  for (let i = 0; i < rows; i++) {
    hour += rnd() < 0.8 ? 1 : 1 + Math.floor(rnd() * 15);
    const price = 100 + Math.floor(rnd() * 10_000);
    const row: HourRow = [hour, price, price + 5, Math.floor(rnd() * 50), Math.floor(rnd() * 900)];
    const r = rnd();
    if (r < 0.2) row.push(null);
    else if (r < 0.3) row.push(-1);
    else if (r < 0.8) row.push(Math.floor(rnd() * 40));
    if (row.length === 6 && rnd() < 0.3) row.push(Math.floor(rnd() * 7));
    h.push(row);
  }
  return { h, d: [] };
}

describe("packed fast paths (recaps on the collector VM)", () => {
  const plain = Array.from({ length: 40 }, (_, i) => randomHistory(i + 1, 5 + i * 9));
  const packed = plain.map((p) => new PackedHistory(p));

  it("latestRowPacked gives latestRow over every prefix", () => {
    plain.forEach((p, k) => {
      for (let n = 0; n <= p.h.length; n++) expect(latestRowPacked(packed[k]!, n)).toEqual(latestRow({ h: p.h.slice(0, n), d: [] }));
    });
  });

  it("quoteAt, smoothAt and salesHours read packed histories as they read rows", () => {
    clearPackedCache();
    plain.forEach((p, k) => {
      const first = p.h[0]![0];
      const last = p.h[p.h.length - 1]![0];
      const filled = new Set(p.h.filter((_, i) => i % 7 === 3).map((r) => r[0]));
      for (let h = first - 2; h <= last + 5; h += 3) {
        expect(quoteAt(1, packed[k]!, h)).toEqual(quoteAt(1, p, h));
        expect(quoteAt(1, packed[k]!, h, 3, filled)).toEqual(quoteAt(1, p, h, 3, filled));
        expect(smoothAt(packed[k]!, h)).toEqual(smoothAt(p, h));
      }
      expect(salesHours([packed[k]!], first, last)).toBe(salesHours([p], first, last));
      expect(salesHours([packed[k]!], first + 10, last - 10)).toBe(salesHours([p], first + 10, last - 10));
    });
  });
});

describe("sums and spans without rebuilding rows", () => {
  it("sumIn and hourSpan read packed histories as they read rows", () => {
    for (let k = 0; k < 30; k++) {
      const p = randomHistory(100 + k, 3 + k * 11);
      const q = new PackedHistory(p);
      expect(hourSpan(q)).toEqual(hourSpan(p));
      const first = p.h[0]![0];
      const last = p.h[p.h.length - 1]![0];
      for (const [from, to] of [[first - 1, last], [first + 5, last - 5], [last, last + 3], [first - 10, first - 1]] as const) {
        expect(sumIn(q, from, to, (_, sold) => sold)).toBe(sumIn(p, from, to, (_, sold) => sold));
        expect(sumIn(q, from, to, (price, sold) => sold * price)).toBe(sumIn(p, from, to, (price, sold) => sold * price));
      }
    }
    expect(hourSpan(new PackedHistory({ h: [], d: [] }))).toBeNull();
  });
});

describe("status.json with the prices", () => {
  it("keeps the extras' last success, so a run that dies before them shows them falling behind", () => {
    const before = { v: 1 as const, prices: 1_000, indexes: { ok: 1_000, failedRuns: 0 }, recaps: { ok: 1_000, failedRuns: 1 } };
    const next = withPrices(before, 1_000 + 3 * 3600);
    expect(next.indexes).toEqual(before.indexes);
    expect(next.recaps).toEqual(before.recaps);
    expect(extrasProblem(next)).toMatch(/indexes are 3 hours behind/);
  });
});
