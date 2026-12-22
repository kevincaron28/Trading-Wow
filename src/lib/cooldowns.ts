/**
 * Cooldown Crafts index (21 Dec 2026): the crafts WoW Forever lets a character make only once per cooldown
 * (transmutes, Mooncloth), with what one cooldown earns at the house's current prices.
 *
 * Which recipes have a cooldown, and how long, comes from the game's own spell tables (collector/build-recipes-wago.ts
 * writes it into src/data/recipes.json): nothing here is typed in by hand. Recipes in the same shared group use one
 * cooldown between them (every transmute but Iron to Gold and Mithril to Truesilver), so only the best of a group is
 * worth doing on a given day.
 *
 * Profit per cooldown = what the craft's output sells for after the auction house cut, minus its materials (the same
 * material prices as the Crafts list: merchant goods at the merchant price unless the auction house is cheaper).
 * Gold a day (Kevin, Dec 21) = profit per cooldown × 24 h ÷ the cooldown's hours: what the craft earns a day when it is
 * made each time the cooldown is ready. The list and the daily pick rank by it, so a 95-hour Mooncloth and a 23-hour
 * transmute compare fairly.
 */
import { craftCost, type CraftCost, type Recipe, type RecipeBook } from "./crafting.ts";
import { salesPerDay, sellsAtLeast, type Quote } from "./quotes.ts";

export interface CooldownRow {
  recipe: Recipe;
  /** The crafted item. */
  item: number;
  /** Cooldown, seconds. */
  seconds: number;
  /** Shared cooldown group, 0 when the recipe has its own. */
  group: number;
  cost: CraftCost;
  /** Price of one crafted item (the price field asked for), or null when it is not listed. */
  sell: number | null;
  /** Output of one craft after the house cut, minus the material cost: null when a price is missing. */
  profit: number | null;
  /** Profit as a percent of the material cost. */
  pct: number | null;
  /** Gold a day: profit per cooldown × 86,400 ÷ the cooldown in seconds, or null. */
  perDay: number | null;
  soldPerDay: number | null;
  /** The best of its shared group by profit (always true for a recipe with its own cooldown). */
  bestInGroup: boolean;
}

/** "Worth doing" (the daily show's line): at least 1 gold and 10% over the materials, and the output sells every day. */
export const WORTH = { minProfit: 10_000, minPct: 10, minSoldPerDay: 1, minAuctions: 2 } as const;

/** The crafted items and their materials, in recipe order without repeats: the "Cooldown crafts" watchlist. */
export function cooldownItems(book: RecipeBook): number[] {
  const out: number[] = [];
  const add = (id: number) => { if (!out.includes(id)) out.push(id); };
  for (const r of book.all) {
    if (!book.cooldowns.has(r.id)) continue;
    add(r.item);
    for (const g of r.reagents) add(g.id);
  }
  return out;
}

/** Every cooldown craft at the given prices, most gold a day first (unpriced ones last). The best of a shared group is
 * its first by gold a day: Arcanite locks the transmute cooldown for 47 hours, an elemental transmute for 23. */
export function cooldownCrafts(book: RecipeBook, quotes: ReadonlyMap<number, Quote>, field: "market" | "min", cut: number): CooldownRow[] {
  const price = (id: number) => quotes.get(id)?.[field];
  const rows: CooldownRow[] = [];
  for (const r of book.all) {
    const cd = book.cooldowns.get(r.id);
    if (!cd) continue;
    const q = quotes.get(r.item);
    const sell = q && q.auctions > 0 && q[field] > 0 ? q[field] : null;
    const cost = craftCost(r, price, book.vendor);
    const profit = sell == null || cost.perCraft == null ? null : Math.round(sell * r.makes * (1 - cut) - cost.perCraft);
    const pct = profit != null && cost.perCraft! > 0 ? (profit / cost.perCraft!) * 100 : null;
    const perDay = profit == null ? null : Math.round((profit * 86_400) / cd.seconds);
    rows.push({ recipe: r, item: r.item, seconds: cd.seconds, group: cd.group, cost, sell, profit, pct, perDay, soldPerDay: q ? salesPerDay(q) : null, bestInGroup: false });
  }
  rows.sort((a, b) => (b.perDay ?? -Infinity) - (a.perDay ?? -Infinity) || (b.profit ?? -Infinity) - (a.profit ?? -Infinity) || a.recipe.id - b.recipe.id);
  const seen = new Set<number>();
  for (const row of rows) {
    if (row.group === 0) row.bestInGroup = true;
    else if (!seen.has(row.group)) { seen.add(row.group); row.bestInGroup = true; }
  }
  return rows;
}

/** Whether a cooldown is worth spending on this craft today (WORTH). */
export function worthDoing(row: CooldownRow, quotes: ReadonlyMap<number, Quote>): boolean {
  const q = quotes.get(row.item);
  return row.profit != null && row.pct != null && row.profit >= WORTH.minProfit && row.pct >= WORTH.minPct && !!q && q.auctions >= WORTH.minAuctions && sellsAtLeast(q, WORTH.minSoldPerDay);
}

/** The craft most worth a cooldown today, or null when none is (WORTH). */
export function bestCooldown(rows: readonly CooldownRow[], quotes: ReadonlyMap<number, Quote>): CooldownRow | null {
  return rows.find((r) => worthDoing(r, quotes)) ?? null;
}

/** Whole hours of a cooldown, rounded up (WoW Forever's are 1, 2, 23, 47 and 95 hours). */
export function cooldownHours(seconds: number): number {
  return Math.ceil(seconds / 3_600 - 1e-9);
}
