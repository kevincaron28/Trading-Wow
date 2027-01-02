/**
 * Basket weights shared by the market indexes (collector/indexes.ts) and a watchlist's own change (basket.ts): each raw
 * value's share of the total, no share above `cap`, the excess spread over the others. Equal shares when the cap leaves
 * no other way.
 */
export function capWeights(raw: readonly number[], cap: number): number[] {
  let w = raw.map((x) => Math.max(0, x));
  const sum = w.reduce((a, b) => a + b, 0) || 1;
  w = w.map((x) => x / sum);
  if (cap * w.length < 1) return w.map(() => 1 / w.length);
  for (let i = 0; i < 50; i++) {
    const over = w.map((x) => x > cap);
    if (!over.some(Boolean)) break;
    const excess = w.reduce((s, x, j) => s + (over[j] ? x - cap : 0), 0);
    const freeSum = w.reduce((s, x, j) => s + (over[j] ? 0 : x), 0);
    w = w.map((x, j) => (over[j] ? cap : freeSum > 0 ? x + (excess * x) / freeSum : x));
  }
  return w;
}
