import type { VariantRow } from "../data/live";

/**
 * Gear variants (random suffixes such as "of the Eagle"): the auction data names a variant by a number, not by its
 * suffix. Until names are known, a variant shows as "Variant 1, 2, ..." in a fixed order (by key), so the same suffix
 * keeps its number from hour to hour, with the raw key for anyone matching it in game.
 */
export const VARIANTS_STALE_S = 3 * 3600;

export interface VariantView { key: string; label: number; code: string; min: number; quantity: number; auctions: number; cheapest: boolean }

/** "r-40" -> "-40", "b1704.6654" -> "1704+6654". */
export function variantCode(key: string): string {
  return key.startsWith("r") ? key.slice(1) : key.startsWith("b") ? key.slice(1).split(".").join("+") : key;
}

/** Rows for one item, cheapest first, numbered by key order; [] when the file is older than the prices it sits next to. */
export function variantViews(rows: readonly VariantRow[] | undefined, fileTime: number, quoteTime: number | null): VariantView[] {
  if (!rows || rows.length < 2) return [];
  if (quoteTime != null && fileTime < quoteTime - VARIANTS_STALE_S) return [];
  const order = [...rows].map((r) => r[0]).sort((a, b) => a.localeCompare(b, "en", { numeric: true }));
  const cheapest = Math.min(...rows.map((r) => r[1]));
  return [...rows].sort((a, b) => a[1] - b[1]).map(([key, min, quantity, auctions]) => ({
    key, label: order.indexOf(key) + 1, code: variantCode(key), min, quantity, auctions, cheapest: min === cheapest,
  }));
}
