import { existsSync, mkdirSync, mkdtempSync, readFileSync, renameSync, writeFileSync } from "node:fs";
import { tmpdir } from "node:os";
import { join } from "node:path";
import { describe, expect, it } from "vitest";
import { PARAMS, buildIndex, prepare, priceHour, repriceReviews, value, type DailySeries } from "../collector/index-v4";
import { INDEXES, type MapSeries as Series } from "../collector/indexes";
import { mergeItem } from "../collector/merge-gaps";
import { REBUILD_RECAPS_PATH, REPRICE_INDEXES_PATH, dequeue, queueHouses, queued } from "../collector/queue";
import { periods } from "../collector/recaps";
import { RESCALED_PATH, RESCALED_PENDING_PATH, filledFromShape, rescaleAll, rescaleItem } from "../collector/rescale-filled";
import {
  FILLED_MARKET_CAP,
  addPoint,
  auctionCountPlausible,
  bothListsOk,
  filledMarket,
  isFilledRow,
  nearOwnMarket,
  ownMarketRatio,
  ownRows,
  type HourRow,
  type ItemHistory,
} from "../collector/store";

const H = 498_960; // 1 Dec 2026 00:00 UTC, as an hour index

describe("filled hours' market value (audit W1)", () => {
  it("tells filled rows from ours by their shape", () => {
    expect(isFilledRow([H, 10, 12, 1, 1, null])).toBe(true);
    expect(isFilledRow([H, 10, 12, 1, 1])).toBe(false);
    expect(isFilledRow([H, 10, 12, 1, 1, 3])).toBe(false);
    expect(isFilledRow([H, 10, 12, 1, 1, null, 14])).toBe(false);
  });

  it("is the lowest buyout times the item's own ratio, never above the source's median nor 1.25 times the lowest buyout", () => {
    expect(filledMarket(10_000, 15_000, 1.1)).toBe(11_000);
    expect(filledMarket(10_000, 10_500, 1.2)).toBe(10_500);
    expect(filledMarket(10_000, 30_000, 3)).toBe(10_000 * FILLED_MARKET_CAP);
    // A median at or under the lowest buyout is kept as it is.
    expect(filledMarket(10_000, 9_000, 1.2)).toBe(9_000);
    // At most twice our own prices around that hour.
    expect(filledMarket(500_000, 700_000, 1.2, 9_000)).toBe(18_000);
  });

  it("takes the ratio from our own hours only, within 1 and the cap", () => {
    const history: ItemHistory = { h: [[H, 100, 110, 1, 1, 0, 120], [H + 1, 100, 130, 1, 1, 0, 140], [H + 2, 100, 500, 1, 1, null], [H + 3, 100, 120, 1, 1, 2, 130]], d: [] };
    expect(ownMarketRatio(history)).toBeCloseTo(1.2);
    expect(ownMarketRatio({ h: [[H, 100, 90, 1, 1]], d: [] })).toBe(1);
    expect(ownMarketRatio({ h: [[H, 100, 900, 1, 1]], d: [] })).toBe(FILLED_MARKET_CAP);
    expect(ownMarketRatio({ h: [[H, 100, 500, 1, 1, null]], d: [] })).toBe(1);
  });

  it("finds the median of our own prices within 24 hours, from at least 3 of them", () => {
    const own = ownRows({ h: [[H - 30, 1, 999, 1, 1], [H - 20, 1, 10, 1, 1], [H, 1, 70, 1, 1, null], [H + 5, 1, 30, 1, 1], [H + 24, 1, 20, 1, 1], [H + 25, 1, 999, 1, 1]], d: [] });
    expect(nearOwnMarket(own, H)).toBe(20);
    expect(nearOwnMarket(own, H + 200)).toBeNull();
  });

  it("rescales only the filled rows of the filled hours, and gives the days to rebuild", () => {
    const history: ItemHistory = {
      h: [[H - 2, 100, 110, 4, 2, 1, 130], [H - 1, 100, 110, 4, 2, 0, 130], [H, 100, 180, 4, 2, null], [H + 1, 100, 110, 4, 2, 2, 120], [H + 30, 100, 190, 4, 2, null]],
      d: [],
    };
    const r = rescaleItem(history, new Set([H]));
    expect(r.rows).toBe(1);
    expect([...r.days]).toEqual([Math.floor(H / 24)]);
    expect(history.h[2]).toEqual([H, 100, 110, 4, 2, null]);
    // A filled-looking row outside the record is left alone.
    expect(history.h[4]![2]).toBe(190);
    // Nothing more the second time.
    expect(rescaleItem(history, new Set([H])).rows).toBe(0);
  });

  it("is applied to future gap fills too", () => {
    const history: ItemHistory = { h: [[H - 2, 100, 100, 5, 2, 3, 110], [H - 1, 100, 100, 5, 2, 3, 110], [H + 1, 100, 100, 5, 2, 1, 110]], d: [] };
    mergeItem(history, [[H, 160, 100, 4, 2]], new Set([H - 2, H - 1, H + 1]), H - 400);
    expect(history.h[2]).toEqual([H, 100, 100, 4, 2, null]);
  });
});

describe("one-time rescale of the published data", () => {
  function house(): string {
    const dir = mkdtempSync(join(tmpdir(), "rescale-"));
    const snapshot = (H + 40) * 3_600;
    mkdirSync(join(dir, "h2", "113"), { recursive: true });
    const rows: HourRow[] = [];
    for (let h = H - 20; h <= H + 40; h++) rows.push(h >= H && h < H + 6 ? [h, 10_000, 15_000, 5, 2, null] : [h, 10_000, 11_000, 5, 2, 1, 12_000]);
    writeFileSync(join(dir, "h2", "113", "5.json"), JSON.stringify({ v: 1, items: { "5": { h: rows, d: [] } } }));
    writeFileSync(join(dir, "meta.json"), JSON.stringify({ houses: [{ id: 113, snapshot }] }));
    mkdirSync(join(dir, "state", "provenance"), { recursive: true });
    writeFileSync(join(dir, "state", "provenance", "filled.json"), JSON.stringify({ 113: { 1: [H, H + 1, H + 2, H + 3, H + 4, H + 5] } }));
    mkdirSync(join(dir, "recap", "113"), { recursive: true });
    for (const [, , key] of periods("daily", H + 40, 7)) writeFileSync(join(dir, "recap", "113", `daily-${key}.json`), "{}");
    return dir;
  }

  it("rescales the filled hours, rebuilds candles and latest prices, deletes the recaps and queues the rebuilds", () => {
    const dir = house();
    const now = (H + 41) * 3_600;
    const { changed, log } = rescaleAll(dir, now);
    expect(changed).toBe(true);
    expect(log.at(-1)).toBe("rescale: changed the filled hours");
    const item = JSON.parse(readFileSync(join(dir, "h2", "113", "5.json"), "utf8")).items["5"] as ItemHistory;
    expect(item.h.filter((r) => r[0] >= H && r[0] < H + 6).map((r) => r[2])).toEqual([11_000, 11_000, 11_000, 11_000, 11_000, 11_000]);
    // Our own hours are untouched; the day's candle comes from the corrected rows.
    expect(item.h.find((r) => r[0] === H - 1)).toEqual([H - 1, 10_000, 11_000, 5, 2, 1, 12_000]);
    const day = item.d.find((d) => d[0] === Math.floor(H / 24))!;
    expect(day[2]).toBeLessThan(15_000);
    // latest/: the 7-day average no longer carries the median.
    const latest = JSON.parse(readFileSync(join(dir, "latest", "113.json"), "utf8"));
    expect(latest.items["5"][5]).toBe(11_000);
    expect(queued(dir, REPRICE_INDEXES_PATH).get(113)?.has(H)).toBe(true);
    expect(queued(dir, REBUILD_RECAPS_PATH).has(113)).toBe(true);
    // The daily recaps covering the filled hours are gone (rebuilt by recaps.ts), the others stay.
    const daily = periods("daily", H + 40, 7);
    const covers = daily.filter(([s, e]) => [H, H + 5].some((h) => h > s && h <= e)).map(([, , k]) => k);
    expect(covers.length).toBeGreaterThan(0);
    for (const [, , key] of daily) expect(existsSync(join(dir, "recap", "113", `daily-${key}.json`))).toBe(!covers.includes(key));
    // Done only once its prices are published: the marker waits in state/pending/ until publish.sh moves it.
    expect(existsSync(join(dir, ...RESCALED_PENDING_PATH))).toBe(true);
    // Not promoted (the run died before publishing): it runs again; here the rows are already right.
    expect(rescaleAll(dir, now).log).toEqual(["rescale: nothing to change"]);
    renameSync(join(dir, ...RESCALED_PENDING_PATH), join(dir, ...RESCALED_PATH));
    expect(rescaleAll(dir, now)).toEqual({ changed: false, log: [] });
  });

  it("finds the filled hours of a published copy from the rows' shape", () => {
    expect(filledFromShape(house())).toEqual({ 113: { shape: [H, H + 1, H + 2, H + 3, H + 4, H + 5] } });
  });

  it("keeps a queued house until its rebuild succeeded", () => {
    const dir = mkdtempSync(join(tmpdir(), "queue-"));
    queueHouses(join(dir, ...REPRICE_INDEXES_PATH), { 113: [3, 1] });
    queueHouses(join(dir, ...REPRICE_INDEXES_PATH), { 113: [2], 110: [5] });
    expect([...queued(dir, REPRICE_INDEXES_PATH).get(113)!]).toEqual([1, 2, 3]);
    dequeue(dir, REPRICE_INDEXES_PATH, 113);
    expect([...queued(dir, REPRICE_INDEXES_PATH).keys()]).toEqual([110]);
  });
});

describe("index reviews priced again after a correction", () => {
  const herbs = INDEXES.find((x) => x.id === "herbs")!;
  const IDS = [1, 2, 3, 4, 5, 6, 7, 8];
  const catalog = new Map(IDS.map((id) => [id, { itemClass: 7, subclass: 9 }]));
  const first = Date.UTC(2026, 10, 18, 2) / 3_600_000;
  const last = Date.UTC(2026, 11, 1, 20) / 3_600_000;
  const review = Date.UTC(2026, 11, 1, 15) / 3_600_000;
  const priceOf = (id: number, h: number) => Math.round(1_000 * id * (1 + 0.2 * Math.sin(h / (13 + id))));
  const bad = new Set(Array.from({ length: 30 }, (_, i) => review - 30 + i));
  const build = (inflated: boolean) => {
    const hourly = new Map<number, Series>(IDS.map((id) => [id, { price: new Map(), sold: new Map() }]));
    for (const id of IDS) for (let h = first; h <= last; h++) {
      hourly.get(id)!.price.set(h, Math.round(priceOf(id, h) * (inflated && bad.has(h) ? 1.6 : 1)));
      hourly.get(id)!.sold.set(h, 2);
    }
    return prepare({ hourly, daily: new Map() as DailySeries });
  };
  const clean = build(false);
  const stored = buildIndex(herbs, null, build(true), catalog, last * 3_600 + 60)!;

  it("gives each corrected review its base prices and level as if the hours had been right", () => {
    const at = stored.periods.findIndex((p) => p.start === review * 3_600);
    expect(at).toBeGreaterThan(0);
    const { file, repriced } = repriceReviews(stored, clean, bad);
    expect(repriced).toBe(stored.periods.length - at);
    const p = file.periods[at]!;
    for (const [id, , p0] of p.basket) expect(p0).toBeCloseTo(priceHour(clean.hourly.get(id), review - 1, PARAMS)!, 3);
    // The level does not jump at the review on the corrected prices.
    const price = (id: number) => priceHour(clean.hourly.get(id), review - 1);
    expect(value(p, price)).toBeCloseTo(value(file.periods[at - 1]!, price)!, 3);
    // Items and weights stay; earlier reviews are untouched.
    expect(p.basket.map(([id, w]) => [id, w])).toEqual(stored.periods[at]!.basket.map(([id, w]) => [id, w]));
    expect(file.periods.slice(0, at)).toEqual(stored.periods.slice(0, at));
  });

  it("changes nothing when no corrected hour is in a review's window", () => {
    expect(repriceReviews(stored, clean, new Set([first + 2])).file.periods).toEqual(stored.periods);
  });
});

describe("sales kept on a retry and partial answers (audit W3, W4)", () => {
  const point = { time: H * 3_600, minBuyout: 100, market: 110, listed: 5, auctions: 2, high: 120 };

  it("keeps the counted sales when the same hour is stored again without them", () => {
    const first = addPoint({ h: [], d: [] }, point, point.time, 500);
    expect(first.h[0]![5]).toBe(500);
    // The retry: the auction state had moved on, so the sales could not be counted again.
    expect(addPoint(first, point, point.time, undefined).h[0]![5]).toBe(500);
    // A real count replaces it.
    expect(addPoint(first, point, point.time, 7).h[0]![5]).toBe(7);
  });

  it("needs both auction lists, and no estimate when the list halved", () => {
    expect(bothListsOk(200, 200)).toBe(true);
    expect(bothListsOk(200, 503)).toBe(false);
    expect(bothListsOk(404, 200)).toBe(false);
    const prev = Object.fromEntries(Array.from({ length: 100 }, (_, i) => [String(i), [1, 1, 3] as [number, number, number]]));
    expect(auctionCountPlausible(prev, 50)).toBe(true);
    expect(auctionCountPlausible(prev, 49)).toBe(false);
    expect(auctionCountPlausible(null, 0)).toBe(true);
  });
});
