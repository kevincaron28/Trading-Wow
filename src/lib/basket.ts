/**
 * One change for a whole watchlist (2 Jan 2027), counted like GoldCandle's market indexes (docs/INDEXES.md, method 4):
 *
 * - each item counts by the gold it trades a day (sold a day x its 7-day average price), at most a quarter of the list,
 *   so neither one dear item nor one that barely sells can bend the number;
 * - the changes are averaged geometrically (a doubling and a halving cancel out), and one item counts as at most x3 or /3;
 * - the prices are the ones behind the rows' own changes, without the indexes' 7-hour smoothing, so the number always
 *   agrees with the changes listed under it.
 *
 * It is worked out from the list as it is now: an item just added counts as if it had always been there. Items without a
 * price for the chosen window are left out, and the number is unknown when under half of the list (or one item) is left.
 */
import { changeOver, salesPerDay, type ChangeWindow, type Quote } from "./quotes.ts";
import { capWeights } from "./weights.ts";

/** The most one item counts for, as in the category indexes. A list of four or fewer counts every item alike. */
export const BASKET_CAP = 0.25;
/** One item's price change counts as at most x3 or /3 (the indexes' outlier cap). */
export const BASKET_RATIO = 3;

export interface BasketPart {
  id: number;
  /** Share of the list, 0 to 1. */
  weight: number;
  /** The item's own change, percent. */
  pct: number;
}

export interface BasketChange {
  /** Change of the whole list, percent; null when too few items have a price to compare. */
  pct: number | null;
  /** Items counted, the heaviest first. */
  parts: BasketPart[];
  /** Items in the list. */
  total: number;
}

export function basketChange(items: readonly number[], quotes: ReadonlyMap<number, Quote>, window: ChangeWindow): BasketChange {
  const rows = [...new Set(items)].flatMap((id) => {
    const q = quotes.get(id);
    const pct = changeOver(q, window).pct;
    // An item with unknown or no sales counts as one sold a day: a little, never nothing.
    return q && pct != null && Number.isFinite(pct) && q.market > 0 ? [{ id, pct, gold: Math.max(1, salesPerDay(q) ?? 0) * (q.avg7d > 0 ? q.avg7d : q.market) }] : [];
  });
  const weights = capWeights(rows.map((r) => r.gold), BASKET_CAP);
  const parts = rows.map((r, i) => ({ id: r.id, weight: weights[i]!, pct: r.pct })).sort((a, b) => b.weight - a.weight);
  if (rows.length < 2 || rows.length * 2 < items.length) return { pct: null, parts, total: items.length };
  const limit = Math.log(BASKET_RATIO);
  const log = parts.reduce((s, p) => s + p.weight * Math.min(limit, Math.max(-limit, Math.log(1 + p.pct / 100))), 0);
  return { pct: (Math.exp(log) - 1) * 100, parts, total: items.length };
}
