/**
 * Camp index (23 Dec 2026, ROADMAP F7): WoW Forever's camp objects (Sharpening Wheel, Faction Banner, Incense Candle,
 * Tanning Rack, the campfire kits and the rest), next to Cooldown Crafts: what each costs to craft from its materials,
 * what it sells for, and, for the advanced ones, what the Blueprint that teaches it costs on the auction house.
 *
 * Which items are camp objects and which Blueprint teaches each comes from the game's own item texts
 * (collector/build-camp.ts writes src/data/camp.ts); the materials from src/data/recipes.json. Blueprints are listed and
 * sold on every US house (checked on the published prices, 23 Dec 2026), so their prices are shown whenever listed.
 *
 * Profit per craft = the object's price after the auction house cut, minus its materials (priced as on the Crafts list).
 * Like the Cooldown Crafts index this is a table, not a level.
 */
import { craftCost, type CraftCost, type Recipe, type RecipeBook } from "./crafting.ts";
import { salesPerDay, type Quote } from "./quotes.ts";

export interface CampFile {
  built: string;
  rule?: string;
  objects: number[];
  blueprints: [number, number][];
}

export interface CampRow {
  /** The camp object (the placeable item). */
  item: number;
  /** The recipe used (the cheapest priced one when there are several), or null when no recipe makes it. */
  recipe: Recipe | null;
  cost: CraftCost | null;
  /** Price of one object (the price field asked for), or null when it is not listed. */
  sell: number | null;
  /** One craft's output after the house cut, minus its materials: null when a price is missing. */
  profit: number | null;
  pct: number | null;
  soldPerDay: number | null;
  /** The Blueprint that teaches it (advanced objects only), and its price when listed. */
  blueprint: number | null;
  blueprintPrice: number | null;
  blueprintSoldPerDay: number | null;
}

/** Every camp object and Blueprint, objects first: the "Camp & stations" watchlist holds them all. */
export function campItems(camp: CampFile): number[] {
  return [...camp.objects, ...camp.blueprints.map(([bp]) => bp)];
}

/** Every camp object at the given prices, most profit per craft first (unpriced last), then by item id. */
export function campRows(book: RecipeBook, camp: CampFile, quotes: ReadonlyMap<number, Quote>, field: "market" | "min", cut: number): CampRow[] {
  const price = (id: number) => quotes.get(id)?.[field];
  const listed = (id: number) => {
    const q = quotes.get(id);
    return q && q.auctions > 0 && q[field] > 0 ? q[field] : null;
  };
  const teaches = new Map(camp.blueprints.map(([bp, obj]) => [obj, bp]));
  const rows = camp.objects.map((item): CampRow => {
    const options = (book.byItem.get(item) ?? []).map((r) => ({ r, c: craftCost(r, price, book.vendor) }));
    options.sort((a, b) => (a.c.perCraft ?? Infinity) - (b.c.perCraft ?? Infinity) || a.r.id - b.r.id);
    const best = options[0] ?? null;
    const sell = listed(item);
    const perCraft = best?.c.perCraft ?? null;
    const profit = sell == null || perCraft == null || !best ? null : Math.round(sell * best.r.makes * (1 - cut) - perCraft);
    const q = quotes.get(item);
    const bp = teaches.get(item) ?? null;
    return {
      item,
      recipe: best?.r ?? null,
      cost: best?.c ?? null,
      sell,
      profit,
      pct: profit != null && perCraft! > 0 ? (profit / perCraft!) * 100 : null,
      soldPerDay: q ? salesPerDay(q) : null,
      blueprint: bp,
      blueprintPrice: bp == null ? null : listed(bp),
      blueprintSoldPerDay: bp == null || !quotes.get(bp) ? null : salesPerDay(quotes.get(bp)!),
    };
  });
  return rows.sort((a, b) => (b.profit ?? -Infinity) - (a.profit ?? -Infinity) || a.item - b.item);
}
