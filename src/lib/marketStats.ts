import type { PricePoint } from "./candles";
import type { Quote } from "./quotes";

/**
 * Market activity for one item in one house (1.6), from its hourly history (the last 14 days) and its latest quote.
 * Every value is null when its inputs are unknown, never guessed.
 *
 * Sales are an estimate: Blizzard's API gives a snapshot of what is listed, never what sold. An auction that disappears
 * while it still had time left was bought or cancelled (the API cannot tell which); one that ran out of time expired
 * and is not counted. See collector/store.ts estimateSold and the "How sales are counted" sheet in the app.
 *
 * - avgListed7d: average quantity listed over the last 7 days.
 * - turnover: units sold per day / average units listed. 0.5 means half the usual stock changes hands each day; it is
 *   the inverse of days of supply measured over the week instead of now.
 * - goldPerDay: units sold per day x the 7-day average market price (copper): the gold that trades in the item.
 * - volatility: standard deviation of the hourly market price over 7 days, as a percent of its average.
 * - low7d / high7d: lowest and highest hourly market price over 7 days.
 * - salesHours: hours of the last 7 days whose sales were counted (each snapshot covers the hours since the one
 *   before, at most 12): how much the sales numbers rest on.
 * - vendorRatio: market price / vendor sell price, when the item sells to a vendor.
 */
export interface MarketStats {
  avgListed7d: number | null;
  turnover: number | null;
  goldPerDay: number | null;
  volatility: number | null;
  low7d: number | null;
  high7d: number | null;
  salesHours: number;
  vendorRatio: number | null;
}

const HOUR = 3_600;
const WEEK = 7 * 24 * HOUR;
/** Same cap as the collector (store.ts SOLD_GAP_HOURS): a gap longer than this has no counted sales. */
const SOLD_GAP_HOURS = 12;

export type VolatilityLevel = "low" | "medium" | "high";
/** Plain words for the volatility percent: under 5% steady, under 15% normal swings, above that jumpy. */
export function volatilityLevel(pct: number | null): VolatilityLevel | null {
  if (pct == null) return null;
  return pct < 5 ? "low" : pct < 15 ? "medium" : "high";
}

export function marketStats(hourly: readonly PricePoint[] | undefined, q: Quote | undefined, vendorSell = 0, now: number = Date.now() / 1000): MarketStats {
  const rows = hourly ?? [];
  const lastTime = rows.at(-1)?.time ?? now;
  const since = lastTime - WEEK;
  const week = rows.filter((r) => r.time > since);
  const priced = week.filter((r) => r.market > 0);

  const avgListed7d = week.length ? week.reduce((a, r) => a + r.listed, 0) / week.length : null;

  let salesHours = 0;
  let soldInWeek = 0;
  rows.forEach((r, i) => {
    if (r.time <= since || r.sold == null) return;
    const gap = i > 0 ? Math.min((r.time - rows[i - 1]!.time) / HOUR, SOLD_GAP_HOURS) : 1;
    salesHours += gap;
    soldInWeek += r.sold;
  });
  // Sold per day: the collector's 7-day figure when there is one (same method), else what the rows say.
  const perDay = q?.soldAvg7d ?? (salesHours >= 6 ? (soldInWeek / salesHours) * 24 : (q?.soldPerDay ?? null));

  const avgPrice = priced.length ? priced.reduce((a, r) => a + r.market, 0) / priced.length : null;
  const price = q?.avg7d && q.avg7d > 0 ? q.avg7d : avgPrice;
  let volatility: number | null = null;
  if (priced.length >= 12 && avgPrice) {
    const variance = priced.reduce((a, r) => a + (r.market - avgPrice) ** 2, 0) / priced.length;
    volatility = (Math.sqrt(variance) / avgPrice) * 100;
  }

  return {
    avgListed7d,
    turnover: perDay != null && avgListed7d != null && avgListed7d > 0 ? perDay / avgListed7d : null,
    goldPerDay: perDay != null && price ? Math.round(perDay * price) : null,
    volatility,
    low7d: priced.length ? Math.min(...priced.map((r) => r.market)) : null,
    high7d: priced.length ? Math.max(...priced.map((r) => r.market)) : null,
    salesHours: Math.round(salesHours),
    vendorRatio: vendorSell > 0 && q && q.market > 0 ? q.market / vendorSell : null,
  };
}
