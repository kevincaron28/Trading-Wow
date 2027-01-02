/**
 * Pure helpers for the price history files the collector publishes (no network, no file system),
 * so they can be unit-tested. File formats are documented in docs/DATA.md.
 */
import { existsSync, readFileSync } from "node:fs";
import { join } from "node:path";
import { pointRange, summarizeSnapshot, type Listing, type PricePoint } from "../src/lib/candles.ts";

export const HOUR = 3_600;
export const DAY = 86_400;
/** Hourly points kept per item; older hours survive only as daily candles. */
export const HOURLY_KEEP_SECONDS = 14 * DAY;
/** Daily candles kept per item. */
export const DAILY_KEEP_SECONDS = 730 * DAY;
/** Version-1 layout (`history/`): itemId % 32. Still written so the 0.2 app keeps working. */
export const SHARDS = 32;
/** Version-2 layout (`h2/`): itemId % 256, so one chart downloads about 1/256 of a house. */
export const SHARDS_V2 = 256;

/**
 * Hourly row: [hour index, min buyout, market, listed qty, auctions, estimated sold qty | null, high?]. Hour index =
 * unix seconds / 3600. `high` (since 0.8) is the price at which 30% of the listed quantity is reached. Rows filled for
 * hours the collector missed (collector/merge-gaps.ts) are ordinary rows; which hours they are is kept privately.
 */
export type HourRow = [number, number, number, number, number, (number | null)?, number?];
/** Daily row: [day index, open, high, low, close, avg listed qty, lowest min buyout]. Day index = unix seconds / 86400. */
export type DayRow = [number, number, number, number, number, number, number];

export interface ItemHistory {
  h: HourRow[];
  d: DayRow[];
}

export interface Shard {
  v: 1;
  items: Record<string, ItemHistory>;
}

export function emptyShard(): Shard {
  return { v: 1, items: {} };
}

export function shardOf(itemId: number): number {
  return itemId % SHARDS;
}

export function shardOfV2(itemId: number): number {
  return itemId % SHARDS_V2;
}

/** Raw Blizzard auction row (item auctions and commodities share this shape loosely). */
export interface RawAuction {
  id?: number;
  time_left?: string;
  /** Gear with a random suffix ("of the Eagle") carries it here: `rand` (Classic-style API) or `bonus_lists` (retail-style). */
  item: { id: number; rand?: number; seed?: number; bonus_lists?: number[]; modifiers?: { type: number; value: number }[] };
  quantity?: number;
  unit_price?: number;
  buyout?: number;
}

/** Group a house snapshot by item and summarize each item. Bid-only auctions (no buyout) are ignored. */
export function summarizeHouse(time: number, auctions: readonly RawAuction[]): Map<number, PricePoint> {
  const byItem = new Map<number, Listing[]>();
  for (const a of auctions) {
    const quantity = a.quantity ?? 1;
    const unitPrice = a.unit_price ?? (a.buyout ? Math.floor(a.buyout / Math.max(1, quantity)) : 0);
    if (!a.item?.id || unitPrice <= 0 || quantity <= 0) continue;
    let list = byItem.get(a.item.id);
    if (!list) byItem.set(a.item.id, (list = []));
    list.push({ unitPrice, quantity });
  }
  const out = new Map<number, PricePoint>();
  for (const [id, listings] of byItem) {
    const point = summarizeSnapshot(time, listings);
    if (point) out.set(id, point);
  }
  return out;
}

/** Add one snapshot point to an item's history: replaces the same hour, prunes old hours, refreshes that day's candle. */
export function addPoint(history: ItemHistory, point: PricePoint, now: number = point.time, sold?: number): ItemHistory {
  const hourIndex = Math.floor(point.time / HOUR);
  const row: HourRow = point.high != null
    ? [hourIndex, point.minBuyout, point.market, point.listed, point.auctions, sold ?? null, point.high]
    : sold == null ? [hourIndex, point.minBuyout, point.market, point.listed, point.auctions] : [hourIndex, point.minBuyout, point.market, point.listed, point.auctions, sold];
  // The same hour again (a retry of a failed run on the same snapshot, collector/publish.sh): the first pass counted
  // its sales and moved the auction state on, so the retry cannot count them; keep the counted sales (audit W3).
  const same = sold == null ? history.h.find((r) => r[0] === hourIndex) : undefined;
  if (same && same[5] != null && same[5] >= 0) row[5] = same[5];
  const minHour = Math.floor((now - HOURLY_KEEP_SECONDS) / HOUR);
  const h = history.h.filter((r) => r[0] !== hourIndex && r[0] > minHour);
  h.push(row);
  h.sort((a, b) => a[0] - b[0]);

  const dayIndex = Math.floor(point.time / DAY);
  // Hourly rows are kept for 14 days, so the whole day is always present: rebuild its candle from them.
  const candle = dayCandle(h, dayIndex)!;
  const minDay = Math.floor((now - DAILY_KEEP_SECONDS) / DAY);
  const d = history.d.filter((r) => r[0] !== dayIndex && r[0] > minDay);
  d.push(candle);
  d.sort((a, b) => a[0] - b[0]);
  return { h, d };
}

/**
 * Sold out (audit 3 Dec 2026, W9/M4): an item listed at the previous snapshot and gone from this one gets one row with
 * nothing listed, so the sales counted for it are kept (they used to be dropped) and its latest row says 0 listed
 * instead of repeating the old listing for up to 3 days. The prices are the item's last ones, carried over, so charts,
 * candles and apps that read only the prices see the same value as before. Null when the item has no history, or its
 * last row is already this hour or later.
 */
export function soldOutPoint(history: ItemHistory, time: number): PricePoint | null {
  const last = history.h.at(-1);
  if (!last || last[0] >= Math.floor(time / HOUR)) return null;
  return { time, minBuyout: last[1], market: last[2], listed: 0, auctions: 0 };
}

/** Items in the previous auction state with no auction at all (buyout or bid only) in this snapshot (`listedNow`). */
export function goneItems(previous: AuctionState | null, listedNow: { has(item: number): boolean }): number[] {
  if (!previous) return [];
  const gone = new Set<number>();
  for (const [item] of Object.values(previous)) if (!listedNow.has(item)) gone.add(item);
  return [...gone];
}

/**
 * Whether a house snapshot can be stored with sales (audit W4): both Blizzard requests (item auctions and commodities)
 * must have succeeded. A failed one used to count as an empty list, so every one of its auctions looked sold.
 */
export function bothListsOk(itemsStatus: number, commoditiesStatus: number): boolean {
  return itemsStatus === 200 && commoditiesStatus === 200;
}

/**
 * Sales are not estimated when the house's auction count fell below this share of the previous snapshot's: a list that
 * halves in an hour is a partial answer from Blizzard, not a buying spree, and would turn into false sales.
 */
export const MIN_AUCTION_SHARE = 0.5;

export function auctionCountPlausible(previous: AuctionState | null, nowCount: number): boolean {
  if (!previous) return true;
  const before = Object.keys(previous).length;
  return before === 0 || nowCount >= before * MIN_AUCTION_SHARE;
}

/** Private record of filled hours (collector/merge-gaps.ts; under state/, never published): house -> source code -> hours. */
export type Filled = Record<string, Record<string, number[]>>;
export const FILLED_PATH = ["state", "provenance", "filled.json"] as const;

/** The hours of a house filled from another source (empty when there is none, or off the collector). */
export function filledHours(dataDir: string, house: number): Set<number> {
  const path = join(dataDir, ...FILLED_PATH);
  if (!existsSync(path)) return new Set();
  const all = (JSON.parse(readFileSync(path, "utf8")) as Filled)[house] ?? {};
  return new Set(Object.values(all).flat());
}

/**
 * Filled hours' market value (audit W1, 3 Dec 2026). A filled row's market is the other source's median price, which runs
 * well above ours (the average of the cheapest 15% listed): on the PvP and Normal houses 28 to 30% of filled rows were
 * more than 25% above our nearest hour, while their lowest buyouts matched ours. The market of a filled hour is
 * therefore its lowest buyout times the item's own usual ratio of market to lowest buyout (the median over our own
 * hours), never above the source's median and never more than FILLED_MARKET_CAP times the lowest buyout (the cap the
 * older merged history uses, AHL_MARKET_CAP in merge-history.ts).
 */
export const FILLED_MARKET_CAP = 1.25;

/** A filled row: [hour, min, market, quantity, auctions, null]. Our own rows never take this shape (5 or 7 values, or 6 with a sales count). */
export function isFilledRow(r: HourRow): boolean {
  return r.length === 6 && r[5] === null;
}

/** The item's usual market / lowest buyout over its own rows (not filled), within 1 and FILLED_MARKET_CAP; 1 without any. */
export function ownMarketRatio(history: ItemHistory, filled: ReadonlySet<number> = new Set()): number {
  const ratios = history.h.filter((r) => !filled.has(r[0]) && !isFilledRow(r) && r[1] > 0 && r[2] > 0).map((r) => r[2] / r[1]);
  if (!ratios.length) return 1;
  ratios.sort((a, b) => a - b);
  const m = ratios.length >> 1;
  const median = ratios.length % 2 ? ratios[m]! : (ratios[m - 1]! + ratios[m]!) / 2;
  return Math.min(FILLED_MARKET_CAP, Math.max(1, median));
}

/** Hours around a filled hour whose own market values bound it, and the most it may be above their median. */
export const FILLED_NEAR_HOURS = 24;
export const FILLED_NEAR_MAX = 2;

/** The item's own rows (not filled), in hour order: what nearOwnMarket reads. */
export function ownRows(history: ItemHistory, filled: ReadonlySet<number> = new Set()): HourRow[] {
  return history.h.filter((r) => !filled.has(r[0]) && !isFilledRow(r) && r[2] > 0).sort((a, b) => a[0] - b[0]);
}

/** Median of the own market values within FILLED_NEAR_HOURS of `hour` (null with fewer than 3). `own`: ownRows. */
export function nearOwnMarket(own: readonly HourRow[], hour: number): number | null {
  let lo = 0;
  let hi = own.length;
  while (lo < hi) {
    const mid = (lo + hi) >> 1;
    if (own[mid]![0] < hour - FILLED_NEAR_HOURS) lo = mid + 1;
    else hi = mid;
  }
  const v: number[] = [];
  for (let i = lo; i < own.length && own[i]![0] <= hour + FILLED_NEAR_HOURS; i++) v.push(own[i]![2]);
  if (v.length < 3) return null;
  v.sort((a, b) => a - b);
  const m = v.length >> 1;
  return v.length % 2 ? v[m]! : (v[m - 1]! + v[m]!) / 2;
}

/**
 * A filled hour's market value from its lowest buyout and source median (see FILLED_MARKET_CAP). `near` (nearOwnMarket)
 * also holds it at most FILLED_NEAR_MAX times our own prices around that hour: for a few items the source's lowest
 * buyout itself was far above ours, which drew false spikes and 7-day averages several times too high.
 */
export function filledMarket(min: number, sourceMedian: number, ratio: number, near: number | null = null): number {
  let market = !(min > 0) || sourceMedian <= min ? sourceMedian : Math.min(sourceMedian, Math.max(min, Math.round(min * Math.min(ratio, FILLED_MARKET_CAP))));
  if (near != null && near > 0) market = Math.min(market, Math.round(near * FILLED_NEAR_MAX));
  return market;
}

/** A day's candle from its hourly rows (null without one). */
export function dayCandle(h: readonly HourRow[], dayIndex: number): DayRow | null {
  const dayRows = h.filter((r) => Math.floor((r[0] * HOUR) / DAY) === dayIndex);
  if (!dayRows.length) return null;
  const markets = dayRows.map((r) => r[2]);
  const ranges = dayRows.map((r) => pointRange({ market: r[2], minBuyout: r[1], high: r[6] ?? undefined }));
  return [
    dayIndex,
    dayRows[0]![2],
    Math.max(...markets, ...ranges.map((x) => x.high)),
    Math.min(...markets, ...ranges.map((x) => x.low)),
    dayRows.at(-1)![2],
    Math.round(dayRows.reduce((s, r) => s + r[3], 0) / dayRows.length),
    Math.min(...dayRows.map((r) => r[1])),
  ];
}

/**
 * Latest row per item: [min, market, listed, auctions, market 24h ago | 0, 7-day avg market, estimated sold in the
 * last 24h | -1 unknown, market at the previous snapshot (at most 3 hours earlier) | 0, average estimated sold per day
 * over the last 7 days | -1 unknown, market 7 days ago | 0]. The app reads the 8th and 9th from 0.12 (hourly change,
 * sales trend) and the 10th from the version after 1.9.0 (weekly change); older apps never look at it.
 */
export type LatestRow = [number, number, number, number, number, number, number, number, number, number];

/** The weekly change compares with the newest price at least this old, in hours (7 days)... */
export const WEEK_HOURS = 24 * 7;
/** ...and at most this much older than that. Without one the change is unknown (0): never a guess from a younger price. */
export const WEEK_SLACK_HOURS = 24;

/** The item's row in latest/{house}.json at snapshot `time`, or null when it was last seen more than 3 days earlier. */
export function latestFor(history: ItemHistory, time: number): LatestRow | null {
  const row = latestRow(history);
  return row && history.h.at(-1)![0] * HOUR > time - 3 * DAY ? row : null;
}

/** How long an item counts as new on a house (media/ROADMAP.md F5): first seen in the last 7 days. */
export const NEW_DAYS = 7;

/**
 * The first time the item was seen on this house: [hour index, market price then]. The day candles keep the whole
 * history (their first open, at that day's midnight hour) and the hourly rows the exact hour once it is within reach.
 */
export function firstSeen(history: ItemHistory): [number, number] | null {
  const h = history.h[0];
  const d = history.d[0];
  if (d && (!h || d[0] * 24 < h[0])) return d[1] > 0 ? [d[0] * 24, d[1]] : null;
  return h && h[2] > 0 ? [h[0], h[2]] : null;
}

/** new/{house}.json's row for an item first seen within NEW_DAYS of `time` and listed in the last day, or null. */
export function newRow(history: ItemHistory, time: number): [number, number] | null {
  const first = firstSeen(history);
  const last = history.h.at(-1);
  if (!first || !last) return null;
  return first[0] * HOUR > time - NEW_DAYS * DAY && last[0] * HOUR > time - DAY ? first : null;
}

export function latestRow(history: ItemHistory): LatestRow | null {
  const last = history.h.at(-1);
  if (!last) return null;
  // 24 hours earlier; while less than a day has been collected, the oldest point if it is at least 12 hours old.
  const dayAgo = [...history.h].reverse().find((r) => r[0] <= last[0] - 24) ?? (history.h[0] && history.h[0][0] <= last[0] - 12 ? history.h[0] : undefined);
  // 7 days earlier, by the same rule (the newest point at least that old), but never an item's first days standing in.
  const weekRow = [...history.h].reverse().find((r) => r[0] <= last[0] - WEEK_HOURS);
  const weekAgo = weekRow && weekRow[0] >= last[0] - WEEK_HOURS - WEEK_SLACK_HOURS ? weekRow[2] : 0;
  const week = history.h.filter((r) => r[0] > last[0] - 24 * 7);
  const avg = Math.round(week.reduce((s, r) => s + r[2], 0) / week.length);
  const prev = history.h.at(-2);
  const hourAgo = prev && prev[0] >= last[0] - 3 ? prev[2] : 0;
  // Sales: each counted row covers the hours since the item's previous row (Blizzard refreshed hourly until late
  // November 2026, then every few hours). Sold in the last 24 hours and per day over the week are the counted sales
  // scaled to 24 hours of coverage: at least 3 counted hours for the day, 6 for the week.
  const counted = (fromH: number) => {
    let sold = 0;
    let hours = 0;
    history.h.forEach((r, i) => {
      if (r[0] <= fromH || r[5] == null || r[5] < 0) return;
      sold += r[5];
      hours += i > 0 ? Math.min(r[0] - history.h[i - 1]![0], SOLD_GAP_HOURS) : 1;
    });
    return { sold, hours };
  };
  const day = counted(last[0] - 24);
  const sold = day.hours < 3 ? -1 : Math.round((day.sold / day.hours) * 24);
  const wk = counted(last[0] - 24 * 7);
  const soldWeek = wk.hours < 6 ? -1 : Math.round((wk.sold / wk.hours) * 24);
  return [last[1], last[2], last[3], last[4], dayAgo ? dayAgo[2] : 0, avg, sold, hourAgo, soldWeek, weekAgo];
}

/** Mark items that vanished from the house this hour: they keep their history but get no new point. */
export function snapshotHour(lastModified: string | null, fallback: number): number {
  const parsed = lastModified ? Date.parse(lastModified) / 1000 : NaN;
  const t = Number.isFinite(parsed) ? parsed : fallback;
  return Math.floor(t / HOUR) * HOUR;
}

/** Longest gap between two snapshots that sales are estimated across, in hours (VERY_LONG auctions have 12h+ left). */
export const SOLD_GAP_HOURS = 12;

/** Previous snapshot of a house: auction id -> [item id, quantity, time-left code]. */
export type AuctionState = Record<string, [number, number, number]>;
const TIME_LEFT: Record<string, number> = { SHORT: 0, MEDIUM: 1, LONG: 2, VERY_LONG: 3 };
/** Shortest remaining time per time-left code: SHORT < 30 min, MEDIUM 30 min-2 h, LONG 2-12 h, VERY_LONG 12-48 h. */
const MIN_LEFT_SECONDS = [0, 30 * 60, 2 * HOUR, 12 * HOUR];

export function auctionState(auctions: readonly RawAuction[]): AuctionState {
  const out: AuctionState = {};
  for (const a of auctions) if (a.id != null && a.item?.id) out[a.id] = [a.item.id, a.quantity ?? 1, TIME_LEFT[a.time_left ?? ""] ?? 0];
  return out;
}

/**
 * Estimated quantity sold per item between two snapshots: auctions that disappeared although they had at least
 * 2 hours left (LONG or VERY_LONG) were bought or cancelled, not expired. Partly bought commodity stacks count the
 * missing quantity. Returns null when the snapshots are more than SOLD_GAP_HOURS apart. Since late November 2026
 * Blizzard refreshes WoW Forever's auction houses every few hours (and not at all some nights): across a gap of 2 to
 * 12 hours only VERY_LONG auctions (12 hours or more left) count, so sales are undercounted rather than invented.
 *
 * Repost filter (1.6, 11 Dec 2026): a whole auction that vanished while a NEW auction of the same item and the same
 * quantity appeared is taken as cancelled and posted again (a seller undercutting or refreshing), not sold. Each new
 * auction cancels out at most one vanished one. A partly bought stack always counts (a cancel removes the whole
 * auction). Before the filter, items people repost all day (cloth, ammo) showed several times their listed quantity
 * as "sold" every day. A real sale followed by someone else posting the same stack size is filtered too: sales still
 * err low rather than high. `reposts` (optional) receives the quantity filtered per item.
 */
export function estimateSold(
  previous: AuctionState | null,
  previousTime: number,
  auctions: readonly RawAuction[],
  time: number,
  reposts?: Map<number, number>,
): Map<number, number> | null {
  if (!previous || time - previousTime <= 0 || time - previousTime > SOLD_GAP_HOURS * HOUR) return null;
  const now = new Map<number, number>();
  // New auctions (ids not in the previous snapshot), counted per item and quantity: "item:quantity" -> count.
  const fresh = new Map<string, number>();
  for (const a of auctions) {
    if (a.id == null) continue;
    now.set(a.id, a.quantity ?? 1);
    if (a.item?.id && !(a.id in previous)) {
      const key = `${a.item.id}:${a.quantity ?? 1}`;
      fresh.set(key, (fresh.get(key) ?? 0) + 1);
    }
  }
  const sold = new Map<number, number>();
  for (const [id, [item, qty, left]] of Object.entries(previous)) {
    const current = now.get(Number(id));
    let gone = 0;
    if (current == null) {
      // Gone before it could have expired: its shortest possible remaining time was longer than the gap.
      if (MIN_LEFT_SECONDS[left]! > time - previousTime) {
        const key = `${item}:${qty}`;
        const match = fresh.get(key) ?? 0;
        if (match > 0) {
          fresh.set(key, match - 1);
          reposts?.set(item, (reposts.get(item) ?? 0) + qty);
        } else gone = qty;
      }
    } else if (current < qty) gone = qty - current;
    if (gone > 0) sold.set(item, (sold.get(item) ?? 0) + gone);
  }
  return sold;
}

/** Listings per item from raw auctions (bid-only auctions ignored); shared by the collector and the formula backtest. */
export function summarizeHouseListings(auctions: readonly RawAuction[]): Map<number, Listing[]> {
  const byItem = new Map<number, Listing[]>();
  for (const a of auctions) {
    const quantity = a.quantity ?? 1;
    const unitPrice = a.unit_price ?? (a.buyout ? Math.floor(a.buyout / Math.max(1, quantity)) : 0);
    if (!a.item?.id || unitPrice <= 0 || quantity <= 0) continue;
    let list = byItem.get(a.item.id);
    if (!list) byItem.set(a.item.id, (list = []));
    list.push({ unitPrice, quantity });
  }
  return byItem;
}

// Gear variants (7 Dec 2026, owner: "do all those"). Random-suffix gear ("of the Eagle") shares one item ID, so its
// price mixes variants. The auction row names the variant: `rand` on Classic-style houses, `bonus_lists` on retail-style
// ones (`modifiers` holds things like the player's level, so it is not part of the key). Which one WoW Forever sends is
// logged per house (variantFields) until the first real run confirms it.

/** "r-40" for rand -40, "b6654.1704" for bonus lists [1704, 6654], or null when the row names no variant. */
export function variantKey(item: RawAuction["item"] | undefined): string | null {
  if (!item) return null;
  if (typeof item.rand === "number" && item.rand !== 0) return `r${item.rand}`;
  if (Array.isArray(item.bonus_lists) && item.bonus_lists.length) return `b${[...item.bonus_lists].sort((a, b) => a - b).join(".")}`;
  return null;
}

/** How many rows carry each field that can name a variant (logged, so the format WoW Forever uses is known). */
export function variantFields(auctions: readonly RawAuction[]): { rand: number; bonus: number; modifiers: number; seed: number } {
  const out = { rand: 0, bonus: 0, modifiers: 0, seed: 0 };
  for (const a of auctions) {
    if (typeof a.item?.rand === "number" && a.item.rand !== 0) out.rand++;
    if (a.item?.bonus_lists?.length) out.bonus++;
    if (a.item?.modifiers?.length) out.modifiers++;
    if (a.item?.seed != null) out.seed++;
  }
  return out;
}

/** One variant of an item: [key, lowest buyout of one, quantity listed, auctions]. */
export type VariantRow = [string, number, number, number];
export const MAX_VARIANTS = 16;

/**
 * Per item with at least two variants listed: each variant's lowest buyout, quantity and auctions, cheapest first (at
 * most 16). Items listed as a single variant, or with no variant at all, are left out (their price is already right).
 */
export function summarizeVariants(auctions: readonly RawAuction[]): Record<string, VariantRow[]> {
  const byItem = new Map<number, Map<string, VariantRow>>();
  for (const a of auctions) {
    const key = variantKey(a.item);
    if (!key || !a.item?.id) continue;
    const quantity = a.quantity ?? 1;
    const unitPrice = a.unit_price ?? (a.buyout ? Math.floor(a.buyout / Math.max(1, quantity)) : 0);
    if (unitPrice <= 0 || quantity <= 0) continue;
    let variants = byItem.get(a.item.id);
    if (!variants) byItem.set(a.item.id, (variants = new Map()));
    const row = variants.get(key);
    if (!row) variants.set(key, [key, unitPrice, quantity, 1]);
    else { row[1] = Math.min(row[1], unitPrice); row[2] += quantity; row[3]++; }
  }
  const out: Record<string, VariantRow[]> = {};
  for (const [id, variants] of byItem) {
    if (variants.size < 2) continue;
    out[String(id)] = [...variants.values()].sort((a, b) => a[1] - b[1] || a[0].localeCompare(b[0])).slice(0, MAX_VARIANTS);
  }
  return out;
}
