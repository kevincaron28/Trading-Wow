import { readFileSync } from "node:fs";
import { runInNewContext } from "node:vm";
import { describe, expect, it } from "vitest";
import { toQuote } from "../src/lib/quotes";
import { formatChange, widgetRows } from "../src/lib/widget";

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
    expect(formatChange(2.25, "fr")).toBe("+2,3 %");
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
