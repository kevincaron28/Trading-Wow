import type { Quote } from "./quotes";

export interface PriceAlert {
  id: string;
  itemId: number;
  house: number;
  field: "market" | "min";
  op: "above" | "below";
  /** The price to cross, copper. Unused by a percent alert (see runnerAlert). */
  price: number;
  /**
   * Percent alert (Dec 2026): fire when the price is at least this many percent above or below the item's 7-day
   * average, instead of crossing a fixed price.
   */
  pct?: number;
  active: boolean;
  createdAt: number;
  triggeredAt?: number;
}

/** Percents offered for a percent alert (any whole number from 1 to MAX_ALERT_PCT can be typed). */
export const ALERT_PCT_STEPS: readonly number[] = [10, 20, 30, 50];
export const MAX_ALERT_PCT = 500;
/** An average more than this many times today's market price comes from a spike or a launch price (src/lib/dealAlerts.ts). */
const MAX_AVG_OVER_MARKET = 3;

export const isPctAlert = (alert: PriceAlert): boolean => alert.pct != null && alert.pct > 0;

/** The price a percent alert fires at for this quote, or null without a usable 7-day average. */
export function pctTarget(op: "above" | "below", pct: number, avg7d: number, market: number): number | null {
  if (!(avg7d > 0) || !(pct > 0)) return null;
  // Under an average inflated by a spike or a launch price, "falls 20% under it" is just the usual price.
  if (op === "below" && market > 0 && avg7d > MAX_AVG_OVER_MARKET * market) return null;
  return Math.round(op === "above" ? avg7d * (1 + pct / 100) : avg7d * (1 - pct / 100));
}

/** The price this alert fires at for this quote: its own price, or the percent from the 7-day average. */
export function alertTarget(alert: PriceAlert, quote: Quote): number | null {
  return isPctAlert(alert) ? pctTarget(alert.op, alert.pct!, quote.avg7d, quote.market) : alert.price;
}

export function alertMet(alert: PriceAlert, quote: Quote): boolean {
  // Sold out (nothing listed): the prices are the last ones seen, not an offer to alert on.
  if (quote.listed <= 0) return false;
  const value = alert.field === "market" ? quote.market : quote.min;
  if (!(value > 0) && isPctAlert(alert)) return false;
  const target = alertTarget(alert, quote);
  if (target == null) return false;
  return alert.op === "above" ? value >= target : value <= target;
}

export function evaluateAlerts(
  alerts: readonly PriceAlert[],
  quotes: (house: number) => ReadonlyMap<number, Quote> | undefined,
  now: number,
): { alerts: PriceAlert[]; fired: PriceAlert[] } {
  const fired: PriceAlert[] = [];
  const next = alerts.map((alert) => {
    if (!alert.active) return { ...alert };
    const quote = quotes(alert.house)?.get(alert.itemId);
    if (!quote || !alertMet(alert, quote)) return { ...alert };
    const copy: PriceAlert = { ...alert, active: false, triggeredAt: now };
    fired.push(copy);
    return copy;
  });
  return { alerts: next, fired };
}

/**
 * An alert as the background runner gets it. The runner ships inside the Android app, not in web updates, so a phone
 * may still run one that only knows fixed prices: a percent alert carries a price it can never cross (above the
 * largest price, below nothing), and only a runner that reads `pct` checks it.
 */
export function runnerAlert(alert: PriceAlert): PriceAlert {
  if (!isPctAlert(alert)) return alert;
  return { ...alert, price: alert.op === "above" ? Number.MAX_SAFE_INTEGER : -1 };
}

export function newAlertId(): string {
  return Math.random().toString(36).slice(2, 10).padEnd(8, "0");
}
