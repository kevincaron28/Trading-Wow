/**
 * Custom alerts (Dec 2026): an item alert set as a percent above or below its 7-day average, list watches for jumps
 * or moves either way, and the ready-made alerts. The background runner (public/runners/alerts.js) repeats the rules.
 */
import { readFileSync } from "node:fs";
import { runInNewContext } from "node:vm";
import { describe, expect, it } from "vitest";
import { alertMet, alertTarget, evaluateAlerts, pctTarget, runnerAlert, type PriceAlert } from "../src/lib/alerts";
import { QUICK_ALERTS, dirOf, evaluateDealWatch, moveOf, runnerWatch, type DealWatch, type MoveDir } from "../src/lib/dealAlerts";
import type { Quote } from "../src/lib/quotes";

const NOW = 1_800_000_000;
const HOUR = 3600;

const quote = (over: Partial<Quote> = {}): Quote =>
  ({ id: 7, min: 9_000, market: 10_000, listed: 30, auctions: 6, prev24h: null, avg7d: 10_000, soldPerDay: 3, prev1h: null, soldAvg7d: 4, ...over }) as Quote;
const alert = (o: Partial<PriceAlert> = {}): PriceAlert => ({ id: "a", itemId: 7, house: 1, field: "market", op: "above", price: 0, pct: 20, active: true, createdAt: 0, ...o });

describe("percent alerts", () => {
  it("fire at the percent above or below the 7-day average, inclusively", () => {
    expect(pctTarget("above", 20, 10_000, 10_000)).toBe(12_000);
    expect(pctTarget("below", 20, 10_000, 10_000)).toBe(8_000);
    expect(alertMet(alert(), quote({ market: 12_000 }))).toBe(true);
    expect(alertMet(alert(), quote({ market: 11_999 }))).toBe(false);
    expect(alertMet(alert({ op: "below" }), quote({ market: 8_000 }))).toBe(true);
    expect(alertMet(alert({ op: "below" }), quote({ market: 8_001 }))).toBe(false);
    // The lowest buyout when the alert watches it.
    expect(alertMet(alert({ op: "below", field: "min", pct: 10 }), quote())).toBe(true);
  });

  it("follow the average as it moves", () => {
    const a = alert({ pct: 50 });
    expect(alertTarget(a, quote({ avg7d: 20_000 }))).toBe(30_000);
    expect(alertMet(a, quote({ market: 16_000, avg7d: 10_000 }))).toBe(true);
    expect(alertMet(a, quote({ market: 16_000, avg7d: 12_000 }))).toBe(false);
  });

  it("never fire without an average, on sold-out items, or under an average inflated by a spike", () => {
    expect(alertMet(alert({ op: "below" }), quote({ market: 10, avg7d: 0 }))).toBe(false);
    expect(alertMet(alert(), quote({ market: 50_000, listed: 0, auctions: 0 }))).toBe(false);
    expect(alertMet(alert({ op: "below", field: "min" }), quote({ min: 0 }))).toBe(false);
    expect(alertMet(alert({ op: "below" }), quote({ market: 3_000, avg7d: 40_000 }))).toBe(false);
  });

  it("leave fixed-price alerts as they were", () => {
    const fixed = alert({ pct: undefined, price: 10_000 });
    expect(alertMet(fixed, quote())).toBe(true);
    expect(alertTarget(fixed, quote())).toBe(10_000);
    expect(runnerAlert(fixed)).toBe(fixed);
  });

  it("fire once through evaluateAlerts", () => {
    const r = evaluateAlerts([alert(), alert({ id: "b", pct: 80 })], () => new Map([[7, quote({ market: 13_000 })]]), NOW);
    expect(r.fired.map((a) => a.id)).toEqual(["a"]);
    expect(r.alerts[0]).toMatchObject({ active: false, triggeredAt: NOW });
  });

  it("reach an older background runner with a price it can never cross", () => {
    // The fixed-price rule of runners shipped before percent alerts.
    const oldRule = (a: PriceAlert, value: number) => (a.op === "above" ? value >= a.price : value <= a.price);
    for (const op of ["above", "below"] as const) {
      const sent = runnerAlert(alert({ op }));
      expect(sent.pct).toBe(20);
      for (const value of [1, 9_000, 10_000_000_000]) expect(oldRule(sent, value)).toBe(false);
    }
    expect(JSON.parse(JSON.stringify(runnerAlert(alert())))).toMatchObject({ price: Number.MAX_SAFE_INTEGER });
  });
});

describe("price move watches", () => {
  const watch = (dir: MoveDir | undefined, over: Partial<DealWatch> = {}): DealWatch => ({ id: "w", listId: "l", house: 1, ...(dir ? { dir } : {}), pct: 30, reported: {}, createdAt: 0, ...over });
  const q = (id: number, min: number) => quote({ id, min, market: 10_000 });

  it("report jumps over the average, deals under it, or both", () => {
    const quotes = new Map([q(1, 6_000), q(2, 14_000), q(3, 10_500)].map((x) => [x.id, x]));
    expect(evaluateDealWatch(watch("below"), [1, 2, 3], quotes, NOW).hits.map((h) => h.itemId)).toEqual([1]);
    const up = evaluateDealWatch(watch("above"), [1, 2, 3], quotes, NOW).hits;
    expect(up.map((h) => h.itemId)).toEqual([2]);
    expect(up[0]).toMatchObject({ up: true, price: 14_000 });
    expect(up[0]!.discount).toBeCloseTo(40);
    expect(evaluateDealWatch(watch("both"), [1, 2, 3], quotes, NOW).hits.map((h) => h.itemId)).toEqual([1, 2]);
  });

  it("treat watches made before jumps as deal watches", () => {
    expect(dirOf(watch(undefined))).toBe("below");
    expect(moveOf(q(1, 6_000), 30, "below")).not.toBeNull();
    expect(moveOf(q(2, 14_000), 30, "below")).toBeNull();
  });

  it("skip jumps on items that do not sell daily or move less than 10 silver", () => {
    expect(moveOf(quote({ min: 14_000, soldAvg7d: 0.3 }), 30, "above")).toBeNull();
    expect(moveOf(quote({ min: 1_400, market: 1_000, avg7d: 1_000 }), 30, "above")).toBeNull();
  });

  it("report a jump again only once it came back near the average", () => {
    const w = watch("above", { reported: { "2": NOW } });
    expect(evaluateDealWatch(w, [2], new Map([[2, q(2, 12_800)]]), NOW + 24 * HOUR).watch).toBe(w);
    expect(evaluateDealWatch(w, [2], new Map([[2, q(2, 12_000)]]), NOW + 24 * HOUR).watch.reported).toEqual({});
    const both = watch("both", { reported: { "1": NOW } });
    expect(evaluateDealWatch(both, [1], new Map([[1, q(1, 7_200)]]), NOW + 24 * HOUR).watch).toBe(both);
    expect(evaluateDealWatch(both, [1], new Map([[1, q(1, 8_000)]]), NOW + 24 * HOUR).watch.reported).toEqual({});
  });

  it("reach an older background runner with a percent no deal reaches", () => {
    expect(runnerWatch(watch("below"))).toEqual(watch("below"));
    expect(runnerWatch(watch("above"))).toMatchObject({ dir: "above", pct: 101, movePct: 30 });
    // Old runners report a deal when the discount (under 100%) reaches pct.
    expect(runnerWatch(watch("both")).pct).toBeGreaterThan(100);
  });

  it("offers three ready-made alerts", () => {
    expect(QUICK_ALERTS.map((x) => `${x.id}:${x.dir}:${x.pct}`)).toEqual(["drop:below:30", "jump:above:30", "move:both:20"]);
  });
});

/** The runner repeats the rules in plain JavaScript: hold both to the same answers. */
describe("runner custom rules", () => {
  const context: Record<string, unknown> = { addEventListener: () => {} };
  runInNewContext(readFileSync("public/runners/alerts.js", "utf8"), context);
  const checkDeals = context.checkDeals as (w: unknown, items: Record<string, number[]>, now: number) => { id: string; up?: boolean }[];
  const runnerPct = context.pctTarget as (op: string, pct: number, avg: number, market: number) => number | null;
  const row = (x: Quote) => [x.min, x.market, x.listed, x.auctions, -1, x.avg7d, x.soldPerDay ?? -1, -1, x.soldAvg7d ?? -1];

  it("agrees on percent alert prices", () => {
    for (const [op, pct, avg, market] of [["above", 20, 10_000, 10_000], ["below", 35, 12_345, 9_000], ["below", 20, 40_000, 3_000], ["above", 10, 0, 5]] as const) {
      expect(runnerPct(op, pct, avg, market)).toBe(pctTarget(op, pct, avg, market));
    }
  });

  it("agrees on jumps and moves either way", () => {
    const samples = [quote({ id: 1, min: 6_000 }), quote({ id: 2, min: 14_000 }), quote({ id: 3, min: 10_500 }), quote({ id: 4, min: 20_000, soldAvg7d: 0.2 }), quote({ id: 5, min: 1_500, market: 1_000, avg7d: 1_000 }), quote({ id: 6, min: 30_000, avg7d: 12_000, market: 3_000 })];
    const items = Object.fromEntries(samples.map((x) => [String(x.id), row(x)]));
    const ids = samples.map((x) => x.id);
    for (const dir of ["below", "above", "both"] as const) {
      for (const reported of [{}, { "1": NOW - 24 * HOUR, "2": NOW - 24 * HOUR }] as Record<string, number>[]) {
        const app = evaluateDealWatch({ id: "w", listId: "l", house: 1, dir, pct: 30, reported, createdAt: 0 }, ids, new Map(samples.map((x) => [x.id, x])), NOW);
        const sent = { ...runnerWatch({ id: "w", listId: "l", house: 1, dir, pct: 30, reported: { ...reported }, createdAt: 0 }), items: ids };
        const hits = checkDeals(sent, items, NOW);
        expect(hits.map((h) => Number(h.id)), dir).toEqual(app.hits.map((h) => h.itemId));
        expect(hits.map((h) => !!h.up)).toEqual(app.hits.map((h) => !!h.up));
        expect(sent.reported).toEqual(app.watch.reported);
      }
    }
  });
});
