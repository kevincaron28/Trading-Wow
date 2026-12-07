/**
 * Rows of the Android home-screen widget (7 Dec 2026): the first four items of a watchlist, with the price, the
 * 24-hour change and its direction, ready to show (android/.../GoldCandleWidget.java only draws them).
 * public/runners/alerts.js builds the same rows while the app is closed; tests/widget.test.ts holds both to it.
 */
import { formatMoney } from "./money";
import type { Lang } from "./i18n";
import { changeOver, type Quote } from "./quotes";

export const WIDGET_ROWS = 4;

export interface WidgetRow { name: string; price: string; change: string; dir: -1 | 0 | 1 }
export interface WidgetData { title: string; house: string; updated: number; rows: WidgetRow[] }

export function formatChange(pct: number | null, lang: Lang): string {
  if (pct == null || !Number.isFinite(pct)) return "–";
  const text = `${pct > 0 ? "+" : ""}${pct.toFixed(1)}`;
  return lang === "fr" ? `${text.replace(".", ",")} %` : `${text}%`;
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
