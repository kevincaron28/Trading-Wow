/**
 * Raid-night shopping by raid (23 Dec 2026, ROADMAP F3): one basket per WoW Forever raid, its price at the house now, and
 * the hour of the raid week when the basket has been cheapest.
 *
 * The raids, their sizes and Onyxia's fire resistance advice are Blizzard's (docs/WOW_FOREVER_CONTEXT.md: Barrow Deeps 10,
 * Hyjal Summit 20, Onyxia's Lair 40, Drakefire Amulet, "Blizzard advises fire resistance"). Blizzard gives no raid-specific
 * shopping advice for Barrow Deeps or Hyjal Summit, so their baskets are the Raid consumables list itself; Onyxia's adds
 * the fire protection consumables and lists fire resistance gear, both found in the game's own item texts
 * (collector/build-raids.ts). Every basket needs an in-game check before anyone calls it a raid's shopping list.
 *
 * Basket price: one of each listed item at the house's price (market or lowest buyout, as picked). Items not listed now are
 * counted, not priced. Gear is listed beside the basket, never added to its price (one piece per slot, not a shopping run).
 *
 * Cheapest hour before reset: over each full raid week in the hourly history (reset to reset, collector/regions.ts), every
 * hour's basket level is the average of each item's price over its own median that week (so a 30 g flask and a 1 g potion
 * count alike); the levels are averaged by hour of the week across the weeks, and the lowest is the answer. It needs at
 * least one full week with at least MIN_PRICED items priced in most hours; it says what was, never what will be.
 */
import { lastWeeklyReset, type Region } from "../../collector/regions.ts";
import { RAID_TABLES } from "../data/raids.ts";
import type { Quote } from "./quotes.ts";

export interface Raid {
  id: "barrow-deeps" | "hyjal-summit" | "onyxias-lair";
  /** Blizzard's English name (raid names stay English, Kevin's rule for the Guilded bot too). */
  name: string;
  players: number;
  /** Fire resistance items added to the Raid consumables list. */
  fire: boolean;
}

export const RAIDS: readonly Raid[] = [
  { id: "barrow-deeps", name: "Barrow Deeps", players: 10, fire: false },
  { id: "hyjal-summit", name: "Hyjal Summit", players: 20, fire: false },
  { id: "onyxias-lair", name: "Onyxia's Lair", players: 40, fire: true },
];

/** Every basket's item list still needs an in-game check (which consumables each raid's players really use). */
export const NEEDS_IN_GAME_CHECK = true;

/** A basket's items: the Raid consumables list, plus fire protection for a fire raid (no repeats, list order). */
export function basketItems(raid: Raid, raidList: readonly number[]): number[] {
  const out = [...raidList];
  if (raid.fire) for (const id of RAID_TABLES.fireProtection) if (!out.includes(id)) out.push(id);
  return out;
}

/** Fire resistance gear for a fire raid (most resistance first), else none. */
export function basketGear(raid: Raid): readonly [number, number][] {
  return raid.fire ? RAID_TABLES.fireGear : [];
}

export interface BasketPrice {
  /** One of each listed item, copper. */
  total: number;
  priced: number;
  missing: number;
}

export function basketPrice(items: readonly number[], quotes: ReadonlyMap<number, Quote>, field: "market" | "min"): BasketPrice {
  let total = 0;
  let priced = 0;
  for (const id of items) {
    const q = quotes.get(id);
    if (q && q.auctions > 0 && q[field] > 0) {
      total += q[field];
      priced++;
    }
  }
  return { total, priced, missing: items.length - priced };
}

/** Hourly prices of one item: unix seconds (hour start) and price. */
export type HourPrice = { time: number; price: number };

export interface CheapestHour {
  /** Hours after the weekly reset (0 to 167) of the cheapest hour. */
  offset: number;
  /** The next time that hour comes, unix seconds (it may be after the next reset when that hour has passed). */
  next: number;
  /** How far the basket sat below its weekly median at that hour, percent (negative = cheaper). */
  pct: number;
  /** Full weeks measured. */
  weeks: number;
}

export const MIN_PRICED = 5;
const HOUR = 3_600;
const WEEK = 7 * 86_400;

const median = (v: number[]): number => {
  const s = [...v].sort((a, b) => a - b);
  const m = s.length >> 1;
  return s.length % 2 ? s[m]! : (s[m - 1]! + s[m]!) / 2;
};

/**
 * The hour of the raid week when the basket has been cheapest, from the items' hourly prices (any order), or null when
 * there isn't one full week with enough items priced. `now` (unix seconds) ends the history and dates the answer.
 */
export function cheapestHour(series: ReadonlyMap<number, readonly HourPrice[]>, now: number, region: Region = "us"): CheapestHour | null {
  const lastReset = lastWeeklyReset(now, region);
  let first = Infinity;
  for (const pts of series.values()) for (const p of pts) if (p.time < first) first = p.time;
  if (!Number.isFinite(first)) return null;
  // Full weeks only: from the first reset at or after the history starts to the last reset.
  let start = lastWeeklyReset(first, region);
  if (start < first) start += WEEK;
  const sums = new Array<number>(168).fill(0);
  const counts = new Array<number>(168).fill(0);
  let weeks = 0;
  for (let w = start; w + WEEK <= lastReset; w += WEEK) {
    // Each item's prices this week, by hour offset, and over its own weekly median.
    const rel: Map<number, number>[] = [];
    for (const pts of series.values()) {
      const week = pts.filter((p) => p.time >= w && p.time < w + WEEK && p.price > 0);
      if (week.length < 84) continue; // priced in at least half the week's hours
      const m = median(week.map((p) => p.price));
      rel.push(new Map(week.map((p) => [Math.floor((p.time - w) / HOUR), p.price / m])));
    }
    if (rel.length < MIN_PRICED) continue;
    let used = false;
    for (let h = 0; h < 168; h++) {
      const at = rel.map((r) => r.get(h)).filter((v): v is number => v != null);
      if (at.length < MIN_PRICED) continue;
      sums[h]! += at.reduce((a, b) => a + b, 0) / at.length;
      counts[h]!++;
      used = true;
    }
    if (used) weeks++;
  }
  if (!weeks) return null;
  let best = -1;
  let bestLevel = Infinity;
  for (let h = 0; h < 168; h++) {
    if (counts[h]! < weeks) continue; // an hour every measured week had
    const level = sums[h]! / counts[h]!;
    if (level < bestLevel) { bestLevel = level; best = h; }
  }
  if (best < 0) return null;
  let next = lastReset + best * HOUR;
  if (next <= now) next += WEEK;
  return { offset: best, next, pct: (bestLevel - 1) * 100, weeks };
}
