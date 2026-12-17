/**
 * Rows of the Android home-screen widget (7 Dec 2026): the first four items of a watchlist, with the price, the
 * 24-hour change and its direction, ready to show (android/.../GoldCandleWidget.java only draws them).
 * public/runners/alerts.js builds the same rows while the app is closed; tests/widget.test.ts holds both to it.
 */
import { formatMoney } from "./money";
import { localDecimal, percentSign, type Lang } from "./i18n.ts";
import { changeOver, type Quote } from "./quotes";
import { isLiquid, movers, type ClassOf, type Mover } from "./overview";

export const WIDGET_ROWS = 4;

export interface WidgetRow { name: string; price: string; change: string; dir: -1 | 0 | 1 }
export interface WidgetData { title: string; house: string; updated: number; rows: WidgetRow[] }

export function formatChange(pct: number | null, lang: Lang): string {
  if (pct == null || !Number.isFinite(pct)) return "–";
  const text = `${pct > 0 ? "+" : ""}${pct.toFixed(1)}`;
  return `${localDecimal(text, lang)}${percentSign(lang)}`;
}

export function widgetRows(items: readonly number[], quotes: ReadonlyMap<number, Quote>, names: (id: number) => string, lang: Lang): WidgetRow[] {
  return items.slice(0, WIDGET_ROWS).map((id) => {
    const q = quotes.get(id);
    const pct = changeOver(q, "1d").pct;
    return {
      name: names(id),
      price: q && q.market > 0 ? formatMoney(q.market, lang) : "–",
      change: formatChange(pct, lang),
      dir: pct == null || Math.abs(pct) < 0.05 ? 0 : pct > 0 ? 1 : -1,
    };
  });
}

/**
 * Second widget, "Market movers" (15 Dec 2026): the house's three biggest 24-hour risers and fallers, picked by the
 * Market tab's own rule (src/lib/overview.ts movers: liquid items, 20+ listed, 5+ sold and 20 g+ traded a day, no
 * relisted-stack jumps over 3x). The background runner repeats it while the app is closed; it has no item catalog, so
 * the app hands it the names of the items that may qualify (moverCandidates) and only those are ranked there.
 */
export const MOVER_ROWS = 3;
/** Most candidate names the app hands the runner (the busiest first). */
export const MOVER_CANDIDATES = 400;

export interface MoverRow { name: string; change: string; dir: -1 | 0 | 1 }
export interface MoversData { title: string; house: string; updated: number; up: MoverRow[]; down: MoverRow[] }

export function moverRows(list: readonly Mover[], names: (id: number) => string, lang: Lang): MoverRow[] {
  return list.slice(0, MOVER_ROWS).map((m) => ({ name: names(m.quote.id), change: formatChange(m.change, lang), dir: m.change > 0 ? 1 : -1 }));
}

/** Both columns of the movers widget, from the house's latest quotes. */
export function widgetMovers(quotes: Iterable<Quote>, classOf: ClassOf, names: (id: number) => string, lang: Lang): { up: MoverRow[]; down: MoverRow[] } {
  const all = [...quotes];
  return {
    up: moverRows(movers(all, classOf, { window: "1d", direction: "up", limit: MOVER_ROWS }), names, lang),
    down: moverRows(movers(all, classOf, { window: "1d", direction: "down", limit: MOVER_ROWS }), names, lang),
  };
}

/**
 * Items the runner may rank later: liquid ones (class rules included, which the runner cannot check) at half the
 * movers' thresholds, so an item that gets busier while the app is closed is still known. The busiest first.
 */
export function moverCandidates(quotes: Iterable<Quote>, classOf: ClassOf): number[] {
  const rows: [number, number][] = [];
  for (const q of quotes) {
    const sold = q.soldPerDay ?? 0;
    if (q.listed < 10 || sold < 2 || sold * q.market < 100_000 || !isLiquid(q, classOf(q.id))) continue;
    rows.push([q.id, sold * q.market]);
  }
  return rows.sort((a, b) => b[1] - a[1]).slice(0, MOVER_CANDIDATES).map(([id]) => id);
}
