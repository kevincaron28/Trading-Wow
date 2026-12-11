import { describe, expect, it } from "vitest";
import { marketStats, volatilityLevel } from "../src/lib/marketStats";
import type { PricePoint } from "../src/lib/candles";
import type { Quote } from "../src/lib/quotes";

const H = 3_600;
const rows = (n: number, f: (i: number) => Partial<PricePoint>): PricePoint[] =>
  Array.from({ length: n }, (_, i) => ({ time: 1_000_000 * H + i * H, minBuyout: 90, market: 100, listed: 200, auctions: 10, ...f(i) }));
const quote = (over: Partial<Quote> = {}): Quote => ({ id: 1, min: 90, market: 100, listed: 200, auctions: 10, prev24h: 100, avg7d: 100, soldPerDay: 48, prev1h: 100, soldAvg7d: null, ...over });

describe("market stats", () => {
  it("turnover, gold a day and the hours sales rest on", () => {
    const s = marketStats(rows(48, () => ({ sold: 2 })), quote());
    // 2 sold an hour = 48 a day over an average of 200 listed.
    expect(s.turnover).toBeCloseTo(0.24);
    expect(s.goldPerDay).toBe(4800);
    expect(s.salesHours).toBe(48);
    expect(s.avgListed7d).toBe(200);
  });

  it("prefers the collector's 7-day sales figure", () => {
    const s = marketStats(rows(48, () => ({ sold: 2 })), quote({ soldAvg7d: 100 }));
    expect(s.turnover).toBeCloseTo(0.5);
  });

  it("only the last 7 days count, and gaps over 12 hours are capped", () => {
    const old = rows(10, () => ({ listed: 10_000, sold: 500 }));
    const recent = [{ time: old.at(-1)!.time + 8 * 24 * H, minBuyout: 1, market: 100, listed: 100, auctions: 1, sold: 0 }];
    const s = marketStats([...old, ...recent], undefined);
    expect(s.avgListed7d).toBe(100);
    expect(s.salesHours).toBe(12);
  });

  it("volatility and range, unknown with too little data", () => {
    const steady = marketStats(rows(24, () => ({})), quote());
    expect(steady.volatility).toBe(0);
    expect(volatilityLevel(steady.volatility)).toBe("low");
    const jumpy = marketStats(rows(24, (i) => ({ market: i % 2 ? 80 : 120 })), quote());
    expect(jumpy.volatility).toBeCloseTo(20);
    expect(volatilityLevel(jumpy.volatility)).toBe("high");
    expect([jumpy.low7d, jumpy.high7d]).toEqual([80, 120]);
    expect(marketStats(rows(5, () => ({})), quote()).volatility).toBeNull();
    expect(marketStats([], undefined).turnover).toBeNull();
  });

  it("market against vendor price only when the item sells to a vendor", () => {
    expect(marketStats(rows(2, () => ({})), quote(), 25).vendorRatio).toBe(4);
    expect(marketStats(rows(2, () => ({})), quote(), 0).vendorRatio).toBeNull();
  });
});
