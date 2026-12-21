/**
 * Deal alerts: watch a whole watchlist in one auction house and report items whose lowest buyout falls well under their
 * 7-day average, or (Dec 2026) jumps well over it, or moves either way. public/runners/alerts.js repeats these rules for the checks made while the app is closed;
 * tests/deal-alerts.test.ts holds both to the same answers.
 */
import type { Quote } from "./quotes";

/** Which moves a watch reports: lowest buyout under the 7-day average (deals), over it (jumps), or either. */
export type MoveDir = "below" | "above" | "both";

export interface DealWatch {
  id: string;
  /** Missing on watches made before Dec 2026: "below". */
  dir?: MoveDir;
  /** Watchlist watched: its items at the time of each check. */
  listId: string;
  house: number;
  /** Report a lowest buyout at least this many percent under (or over, see dir) the 7-day average. */
  pct: number;
  /** Items already reported and when (seconds). An item can be reported again once it has recovered. */
  reported: Record<string, number>;
  createdAt: number;
}

export interface DealHit {
  itemId: number;
  price: number;
  avg: number;
  /** Percent away from the 7-day average (under it for a deal, over it when `up`). */
  discount: number;
  /** True for a jump over the average. */
  up?: boolean;
}

/**
 * Ready-made alerts on the Alerts tab (Dec 2026): one tap watches the open watchlist in the selected auction house.
 * Each is a deal watch with a set direction and percent.
 */
export const QUICK_ALERTS: readonly { id: "drop" | "jump" | "move"; dir: MoveDir; pct: number }[] = [
  { id: "drop", dir: "below", pct: 30 },
  { id: "jump", dir: "above", pct: 30 },
  { id: "move", dir: "both", pct: 20 },
];

export const dirOf = (watch: Pick<DealWatch, "dir">): MoveDir => watch.dir ?? "below";

/** Thresholds offered, percent. */
export const DEAL_STEPS: readonly number[] = [20, 30, 50];
/** An item has recovered when its discount is this many points inside the threshold. */
export const RECOVERY_POINTS = 5;
/** The least time between two reports of one item, seconds. */
export const REPORT_AGAIN_S = 12 * 3600;
/** The least saved against the average, copper (10 silver): cheaper finds are not worth a notification. */
export const MIN_SAVING = 1_000;
/** An average more than this many times today's market price comes from a spike or a launch price, not a usual price. */
export const MAX_AVG_OVER_MARKET = 3;

/** The deal an item offers at a threshold, or null. It must sell at least once a day. */
export function dealOf(quote: Quote, pct: number): DealHit | null {
  return moveOf(quote, pct, "below");
}

/**
 * The move an item shows at a threshold, or null: a lowest buyout at least pct percent under the 7-day average (a
 * deal), over it (a jump), or either, worth at least MIN_SAVING against the average. It must sell at least once a day.
 */
export function moveOf(quote: Quote, pct: number, dir: MoveDir): DealHit | null {
  if (quote.listed <= 0 || quote.min <= 0 || quote.avg7d <= 0 || quote.market <= 0) return null;
  if ((quote.soldAvg7d ?? quote.soldPerDay ?? 0) < 1) return null;
  if (dir !== "above" && quote.avg7d <= MAX_AVG_OVER_MARKET * quote.market) {
    const discount = (1 - quote.min / quote.avg7d) * 100;
    if (discount >= pct && quote.avg7d - quote.min >= MIN_SAVING) return { itemId: quote.id, price: quote.min, avg: quote.avg7d, discount };
  }
  if (dir !== "below") {
    const rise = (quote.min / quote.avg7d - 1) * 100;
    if (rise >= pct && quote.min - quote.avg7d >= MIN_SAVING) return { itemId: quote.id, price: quote.min, avg: quote.avg7d, discount: rise, up: true };
  }
  return null;
}

/** True once an item is back near its average: its move is RECOVERY_POINTS inside the threshold, in the watched direction. */
function recoveredFrom(quote: Quote | undefined, pct: number, dir: MoveDir): boolean {
  if (!quote || !(quote.avg7d > 0)) return false;
  const under = (1 - quote.min / quote.avg7d) * 100;
  const limit = pct - RECOVERY_POINTS;
  if (dir === "below") return under < limit;
  if (dir === "above") return -under < limit;
  return Math.abs(under) < limit;
}

/**
 * Check one watch against fresh quotes: new deals (best first) and the updated record of what was reported. Items that
 * are no longer in the list are forgotten; items that are not listed right now keep their record. `watch` comes back
 * unchanged (the same object) when there is nothing to record.
 */
export function evaluateDealWatch(watch: DealWatch, itemIds: readonly number[], quotes: ReadonlyMap<number, Quote>, now: number): { watch: DealWatch; hits: DealHit[] } {
  const reported: Record<string, number> = {};
  const hits: DealHit[] = [];
  let changed = false;
  for (const [id, at] of Object.entries(watch.reported)) {
    const recovered = recoveredFrom(quotes.get(Number(id)), watch.pct, dirOf(watch));
    if (!itemIds.includes(Number(id)) || (recovered && now - at >= REPORT_AGAIN_S)) changed = true;
    else reported[id] = at;
  }
  for (const id of itemIds) {
    const quote = quotes.get(id);
    if (!quote || reported[id] != null) continue;
    const hit = moveOf(quote, watch.pct, dirOf(watch));
    if (!hit) continue;
    hits.push(hit);
    reported[id] = now;
    changed = true;
  }
  hits.sort((a, b) => b.discount - a.discount);
  return { watch: changed ? { ...watch, reported } : watch, hits };
}

/** Add records of reports made elsewhere (the background runner), keeping the later time for each item. */
export function mergeReported(watches: readonly DealWatch[], extra: Record<string, Record<string, number>>): DealWatch[] {
  return watches.map((w) => {
    const add = extra[w.id];
    if (!add || Object.keys(add).length === 0) return w;
    const reported = { ...w.reported };
    for (const [id, at] of Object.entries(add)) reported[id] = Math.max(at, reported[id] ?? 0);
    return { ...w, reported };
  });
}

/**
 * A watch as the background runner gets it. The runner ships inside the Android app, not in web updates: a runner from
 * before jumps reads every watch as a deal watch, so a jump or either-way watch carries a percent no deal reaches
 * (over 100) and its real one in movePct, which only a newer runner reads.
 */
export function runnerWatch<W extends DealWatch>(watch: W): W & { movePct?: number } {
  if (dirOf(watch) === "below") return watch;
  return { ...watch, pct: 101, movePct: watch.pct };
}
