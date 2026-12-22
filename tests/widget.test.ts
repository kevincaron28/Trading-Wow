import { readFileSync } from "node:fs";
import { runInNewContext } from "node:vm";
import { describe, expect, it } from "vitest";
import { toQuote } from "../src/lib/quotes";
import { formatChange, moverCandidates, widgetMovers, widgetRows } from "../src/lib/widget";

const row = (market: number, prev: number) => [market - 100, market, 10, 4, prev, market, 3];

describe("home-screen widget rows", () => {
  it("shows the first four items with price, 24h change and direction", () => {
    const quotes = new Map([
      [1, toQuote(1, row(123_456, 100_000) as never)],
      [2, toQuote(2, row(5_000, 5_500) as never)],
      [3, toQuote(3, row(800, 0) as never)],
    ]);
    const rows = widgetRows([1, 2, 3, 4, 5], quotes, (id) => `Item ${id}`, "en");
    expect(rows).toEqual([
      { name: "Item 1", price: "12g 34s 56c", change: "+23.5%", dir: 1 },
      { name: "Item 2", price: "50s", change: "-9.1%", dir: -1 },
      { name: "Item 3", price: "8s", change: "–", dir: 0 },
      { name: "Item 4", price: "–", change: "–", dir: 0 },
    ]);
    expect(formatChange(2.25, "fr")).toBe("+2,3\u00a0%");
  });

  it("the background runner builds the same rows from the latest prices", async () => {
    const kv = new Map<string, string>();
    const handlers = new Map<string, (res: (v?: unknown) => void, rej: (e: unknown) => void, args?: unknown) => unknown>();
    runInNewContext(readFileSync("public/runners/alerts.js", "utf8"), {
      addEventListener: (n: string, fn: never) => handlers.set(n, fn),
      CapacitorKV: { get: (k: string) => (kv.has(k) ? { value: kv.get(k)! } : undefined), set: (k: string, v: string) => kv.set(k, v) },
      CapacitorNotifications: { schedule: () => {} },
      fetch: async () => ({ ok: true, json: async () => ({ t: Math.floor(Date.now() / 1000), items: { "1": row(123_456, 100_000), "2": row(5_000, 5_500) } }) }),
      Date, Math, JSON, isFinite,
    });
    const fire = (n: string, args?: unknown) => new Promise((res, rej) => handlers.get(n)!(res, rej, args));
    await fire("syncWidget", { title: "Flipping", houseLabel: "PvP · Horde", house: 113, items: [1, 2], names: { 1: "Item 1", 2: "Item 2" }, lang: "en" });
    await fire("checkAlerts");
    const data = JSON.parse(kv.get("widgetRows")!);
    expect(data.title).toBe("Flipping");
    expect(data.house).toBe("PvP · Horde");
    expect(data.rows).toEqual([
      { name: "Item 1", price: "12g 34s 56c", change: "+23.5%", dir: 1 },
      { name: "Item 2", price: "50s", change: "-9.1%", dir: -1 },
    ]);
  });
});

describe("market movers widget", () => {
  // [min, market, listed, auctions, market 24h ago, 7-day average, sold last 24h]
  const busy = (market: number, prev: number, sold = 50) => [market - 100, market, 40, 8, prev, market, sold];
  const latest: Record<string, number[]> = {
    "1": busy(130_000, 100_000), // +30%
    "2": busy(110_000, 100_000), // +10%
    "3": busy(150_000, 100_000), // +50%
    "4": busy(120_000, 100_000), // +20%
    "5": busy(80_000, 100_000), // -20%
    "6": busy(95_000, 100_000), // -5%
    "7": busy(500_000, 100_000), // +400%: a relisted stack, left out
    "8": busy(140_000, 100_000, 1), // sells too little
    "9": busy(60_000, 100_000), // -40%, but gear (class 2)
  };
  const quotes = new Map(Object.entries(latest).map(([id, r]) => [Number(id), toQuote(Number(id), r as never)]));
  const classOf = (id: number) => (id === 9 ? 2 : 7);
  const name = (id: number) => `Item ${id}`;

  it("ranks the three biggest 24h risers and fallers by the Market tab's rule", () => {
    expect(widgetMovers(quotes.values(), classOf, name, "en")).toEqual({
      up: [
        { name: "Item 3", change: "+50.0%", dir: 1 },
        { name: "Item 1", change: "+30.0%", dir: 1 },
        { name: "Item 4", change: "+20.0%", dir: 1 },
      ],
      down: [
        { name: "Item 5", change: "-20.0%", dir: -1 },
        { name: "Item 6", change: "-5.0%", dir: -1 },
      ],
    });
  });

  it("hands the runner only items whose class qualifies, the busiest first", () => {
    const ids = moverCandidates(quotes.values(), classOf);
    expect(ids).not.toContain(9);
    expect(ids).not.toContain(8);
    expect(ids[0]).toBe(7);
  });

  it("the background runner builds the same columns from the latest prices", async () => {
    const kv = new Map<string, string>();
    const handlers = new Map<string, (res: (v?: unknown) => void, rej: (e: unknown) => void, args?: unknown) => unknown>();
    let fetches = 0;
    runInNewContext(readFileSync("public/runners/alerts.js", "utf8"), {
      addEventListener: (n: string, fn: never) => handlers.set(n, fn),
      CapacitorKV: { get: (k: string) => (kv.has(k) ? { value: kv.get(k)! } : undefined), set: (k: string, v: string) => kv.set(k, v) },
      CapacitorNotifications: { schedule: () => {} },
      fetch: async () => (fetches++, { ok: true, json: async () => ({ t: Math.floor(Date.now() / 1000), items: latest }) }),
      Date, Math, JSON, isFinite,
    });
    const fire = (n: string, args?: unknown) => new Promise((res, rej) => handlers.get(n)!(res, rej, args));
    const names = Object.fromEntries(moverCandidates(quotes.values(), classOf).map((id) => [id, name(id)]));
    await fire("syncWidget", { title: "Flipping", houseLabel: "PvP · Horde", house: 113, items: [1], names: { 1: "Item 1" }, lang: "en" });
    await fire("syncMovers", { title: "Biggest movers", houseLabel: "PvP · Horde", house: 113, names, lang: "en" });
    await fire("checkAlerts");
    const data = JSON.parse(kv.get("widgetMovers")!);
    expect(data.title).toBe("Biggest movers");
    expect(data.house).toBe("PvP · Horde");
    expect({ up: data.up, down: data.down }).toEqual(widgetMovers(quotes.values(), classOf, name, "en"));
    // Both widgets show the same house: one download per check.
    expect(fetches).toBe(1);
  });
});
