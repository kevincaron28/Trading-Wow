import { describe, expect, it } from "vitest";
import { readFileSync } from "node:fs";
import { parseRecipes, type RecipeFile } from "../src/lib/crafting";
import { bestCooldown, cooldownCrafts, cooldownHours, cooldownItems, worthDoing } from "../src/lib/cooldowns";
import { toQuote } from "../src/lib/quotes";
import { BUILT_IN_WATCHLISTS } from "../src/data/watchlists";

const book = parseRecipes({
  recipes: [
    [9840, 171, 12360, 1, 1, [[12359, 1], [12363, 1]]], // Transmute: Arcanite (shared group 310)
    [9948, 171, 7082, 1, 1, [[7080, 1]]], // Transmute: Water to Air (shared group 310)
    [10487, 197, 14342, 1, 1, [[14256, 2]]], // Mooncloth (its own cooldown)
    [6020, 171, 3577, 1, 1, [[3575, 1]]], // Transmute: Iron to Gold (its own, 1 hour)
    [1, 171, 999, 1, 1, [[998, 1]]], // no cooldown: not in the index
  ],
  vendor: {},
  cooldowns: { 9840: [169_200, 310], 9948: [82_800, 310], 10487: [342_000, 0], 6020: [3_600, 0] },
});

// toQuote(id, [min, market, listed, auctions, prev24h, avg7d, soldPerDay])
const q = (id: number, price: number, auctions = 5, sold = 10) => toQuote(id, [price, price, 20, auctions, 0, price, sold]);

describe("cooldown crafts", () => {
  it("reads the cooldowns from recipes.json and lists the crafted items and their materials", () => {
    expect(book.cooldowns.get(9840)).toEqual({ seconds: 169_200, group: 310 });
    expect(cooldownItems(book)).toEqual([12360, 12359, 12363, 7082, 7080, 14342, 14256, 3577, 3575]);
  });

  it("ranks by gold a day (profit per cooldown over the cooldown's length) and marks the best of a shared group", () => {
    const quotes = new Map([
      [12360, q(12360, 500_000)], [12359, q(12359, 50_000)], [12363, q(12363, 300_000)], // Arcanite: 475,000 - 350,000 every 47 h
      [7082, q(7082, 100_000)], [7080, q(7080, 20_000)], // Water to Air: 95,000 - 20,000 every 23 h
      [14342, q(14342, 300_000)], [14256, q(14256, 100_000)], // Mooncloth: 285,000 - 200,000 every 95 h
      [3577, q(3577, 1_000)], // Iron to Gold: iron unpriced
    ]);
    const rows = cooldownCrafts(book, quotes, "market", 0.05);
    expect(rows.map((r) => [r.recipe.id, r.profit, r.perDay, r.bestInGroup])).toEqual([
      [9948, 75_000, Math.round((75_000 * 24) / 23), true], // 78,261 a day: beats Arcanite, which pays more per cooldown
      [9840, 125_000, Math.round((125_000 * 24) / 47), false], // 63,830 a day, and it shares Water to Air's cooldown
      [10487, 85_000, Math.round((85_000 * 24) / 95), true], // 21,474 a day
      [6020, null, null, true],
    ]);
    expect(rows[1]!.pct).toBeCloseTo((125_000 / 350_000) * 100);
    expect(rows[0]!.soldPerDay).toBe(10);
    expect(bestCooldown(rows, quotes)?.recipe.id).toBe(9948);
  });

  it("says no craft is worth a cooldown when the margin, the gold or the sales are too small", () => {
    const thin = new Map([[14342, q(14342, 210_600)], [14256, q(14256, 100_000)]]); // 200,070 - 200,000: 70 copper
    expect(bestCooldown(cooldownCrafts(book, thin, "market", 0.05), thin)).toBeNull();
    const unsold = new Map([[14342, q(14342, 300_000, 5, 0)], [14256, q(14256, 100_000)]]);
    const rows = cooldownCrafts(book, unsold, "market", 0.05);
    expect(rows.find((r) => r.item === 14342)!.profit).toBe(85_000);
    expect(worthDoing(rows.find((r) => r.item === 14342)!, unsold)).toBe(false);
  });

  it("shows cooldowns in whole hours", () => {
    expect([3_600, 7_200, 82_800, 169_200, 342_000].map(cooldownHours)).toEqual([1, 2, 23, 47, 95]);
  });

  it("ships the game's cooldowns and a watchlist that matches them", () => {
    const raw = JSON.parse(readFileSync(new URL("../src/data/recipes.json", import.meta.url), "utf8")) as RecipeFile;
    const real = parseRecipes(raw);
    expect(real.cooldowns.size).toBeGreaterThanOrEqual(10);
    expect(real.cooldowns.get(10487)?.seconds).toBe(342_000); // Mooncloth
    const list = BUILT_IN_WATCHLISTS.find((w) => w.id === "cooldowns")!;
    expect(list.items).toEqual(cooldownItems(real));
  });
});
