import { readFileSync } from "node:fs";
import { describe, expect, it } from "vitest";
import { basketChange } from "../src/lib/basket";
import { toQuote, type LatestRow, type Quote } from "../src/lib/quotes";

const map = (rows: Record<number, LatestRow>) => new Map<number, Quote>(Object.entries(rows).map(([id, r]) => [Number(id), toQuote(Number(id), r)]));
/** now, 24h ago, sold a day; the 7-day average price is 100 so the weight is the sales alone. */
const row = (now: number, before: number, sold: number): LatestRow => [now, now, 10, 5, before, 100, sold, 0, sold, 0];

describe("a watchlist's change as one number", () => {
  it("gives the change every item shares", () => {
    const q = map({ 1: row(110, 100, 500), 2: row(220, 200, 3), 3: row(33, 30, 40) });
    expect(basketChange([1, 2, 3], q, "1d").pct).toBeCloseTo(10);
  });

  it("cancels a doubling with a halving of the same weight", () => {
    expect(basketChange([1, 2], map({ 1: row(200, 100, 10), 2: row(50, 100, 10) }), "1d").pct).toBeCloseTo(0);
  });

  it("weighs by gold traded, at most a quarter each, and alike in a list of four or fewer", () => {
    const five = basketChange([1, 2, 3, 4, 5], map({ 1: row(100, 100, 9_000), 2: row(100, 100, 300), 3: row(100, 100, 300), 4: row(100, 100, 300), 5: row(100, 100, 100) }), "1d");
    expect(five.parts[0]).toMatchObject({ id: 1, weight: 0.25 });
    expect(Math.max(...five.parts.map((p) => p.weight))).toBeLessThanOrEqual(0.2501);
    expect(five.parts.reduce((a, p) => a + p.weight, 0)).toBeCloseTo(1);
    expect(five.parts.at(-1)!.id).toBe(5);
    for (const p of basketChange([1, 2, 3, 4], map({ 1: row(100, 100, 9_000), 2: row(100, 100, 3), 3: row(100, 100, 3), 4: row(100, 100, 3) }), "1d").parts) expect(p.weight).toBeCloseTo(0.25, 3);
  });

  it("one item that hardly sells barely moves it, however far it jumps", () => {
    const steady = Object.fromEntries([1, 2, 3, 4, 5].map((id) => [id, row(100, 100, 1_000)]));
    const pct = basketChange([1, 2, 3, 4, 5, 6], map({ ...steady, 6: row(5_000, 100, 1) }), "1d").pct!;
    expect(pct).toBeGreaterThan(0);
    expect(pct).toBeLessThan(0.1);
  });

  it("leaves out items without a price for the window, and says nothing when too few are left", () => {
    const q = map({ 1: row(110, 100, 10), 2: row(110, 100, 10), 3: row(110, 0, 10) });
    const r = basketChange([1, 2, 3, 99], q, "1d");
    expect(r).toMatchObject({ total: 4 });
    expect(r.parts.map((p) => p.id).sort()).toEqual([1, 2]);
    expect(r.pct).toBeCloseTo(10);
    expect(basketChange([1, 2, 3, 97, 98, 99], q, "1d").pct).toBeNull();
    expect(basketChange([1], q, "1d").pct).toBeNull();
    expect(basketChange([], q, "1d")).toEqual({ pct: null, parts: [], total: 0 });
    // A price file from before the weekly value: no weekly number at all.
    expect(basketChange([1, 2], q, "7d").pct).toBeNull();
  });

  it("follows an edited list at once", () => {
    const q = map({ 1: row(110, 100, 10), 2: row(110, 100, 10), 3: row(90, 100, 10) });
    expect(basketChange([1, 2], q, "1d").pct).toBeCloseTo(10);
    expect(basketChange([1, 2, 3], q, "1d").pct).toBeLessThan(5);
  });

  it("reads Kevin's Holy Pally Raid list of 2 Jan 2027 the same in every window, with or without its two odd items", () => {
    const { items } = JSON.parse(readFileSync(new URL("../scripts/fixtures/holy-pally-raid-2027-01-02.json", import.meta.url), "utf8")) as { items: Record<number, LatestRow> };
    const q = map(items);
    const ids = Object.keys(items).map(Number);
    const at = (w: "1h" | "1d" | "7d", without = 0) => basketChange(ids.filter((id) => id !== without), q, w).pct!;
    expect(at("1d")).toBeCloseTo(8.55, 1);
    expect(at("7d")).toBeCloseTo(26.14, 1);
    expect(at("1h")).toBeCloseTo(-0.43, 1);
    // Lesser Mana Oil (+105%) and Unsanctified Grenade (-34%): about a point each, not ten.
    for (const odd of [20747, 284869]) expect(Math.abs(at("1d", odd) - at("1d"))).toBeLessThan(2);
  });
});
