import { describe, expect, it } from "vitest";
import { readFileSync } from "node:fs";
import { parseRecipes, type RecipeFile } from "../src/lib/crafting";
import { campItems, campRows } from "../src/lib/camp";
import { toQuote } from "../src/lib/quotes";
import { CAMP } from "../src/data/camp";
import { BUILT_IN_WATCHLISTS } from "../src/data/watchlists";
import { buildCamp, campModule } from "../collector/build-camp";

// toQuote(id, [min, market, listed, auctions, prev24h, avg7d, soldPerDay])
const q = (id: number, price: number, auctions = 5, sold = 4) => toQuote(id, [price, price, 20, auctions, 0, price, sold]);

// Tooltips as Blizzard's API gives them (tip/ shards, 23 Dec 2026), shortened.
const tips = {
  "279944": { en: [["Requires Blacksmithing (20)"], ["Use: Constructs a sharpening wheel ...\r\n\r\nRequires a Campfire nearby. All camping features share a cooldown of 1 hour. (1 Hr Cooldown)", "g"]] },
  "279981": { en: [["Requires Cooking (1)"], ["Use: Builds a basic campfire that allows cooking and the placement of up to 3 additional camp features. (5 Min Cooldown)", "g"]] },
  "279988": { en: [["Requires Blacksmithing (140)"], ["Use: Places an Anvil ... Requires a Campfire nearby. All camping features share a cooldown of 1 hour.", "g"]] },
  "273086": { en: [["Requires Blacksmithing (140)"], ["Use: Teaches you how to place an Anvil at a campsite.", "g"], ["Bronze Bar (5), Coarse Grinding Stone (2), Medium Leather (2)"], ["Anvil", "q"]] },
  "273999": { en: [["Use: Teaches you how to place a Gizmo at a campsite.", "g"], ["Gizmo", "q"]] }, // teaches nothing we know: left out
  "2841": { en: [["Smelted from copper and tin."]] },
} as Record<string, { en: [string, string?][] }>;
const catalog = {
  "279944": ["Sharpening Wheel", "", 1, 0, 8, ""], "279981": ["Basic Campfire Kit", "", 1, 0, 8, ""], "279988": ["Anvil", "", 1, 0, 8, ""],
  "273086": ["Blueprint: Anvil", "", 2, 9, 4, ""], "273999": ["Blueprint: Gizmo", "", 2, 9, 4, ""], "2841": ["Bronze Bar", "", 1, 7, 7, ""],
} as Record<string, [string, string, number, number, number, string]>;

describe("camp index", () => {
  it("finds camp objects and Blueprints from the game's own tooltips", () => {
    const camp = buildCamp(tips, catalog, "2026-12-23");
    expect(camp.objects).toEqual([279944, 279981, 279988]);
    expect(camp.blueprints).toEqual([[273086, 279988]]);
    expect(campModule(camp)).toContain("export const CAMP: CampFile = ");
  });

  it("prices each object from its materials, with its Blueprint, most profit first", () => {
    const book = parseRecipes({
      recipes: [
        [52645, 164, 279944, 1, 1, [[2835, 1], [2840, 1]]], // Sharpening Wheel
        [57020, 164, 279988, 1, 1, [[2841, 5], [3478, 2], [2319, 2]]], // Anvil
        [52640, 185, 279981, 1, 1, [[4470, 1]]], // Basic Campfire Kit: Simple Wood from a merchant
      ],
      vendor: { 4470: 38 },
      cooldowns: {},
    });
    const camp = { built: "", objects: [279944, 279981, 279988], blueprints: [[273086, 279988]] as [number, number][] };
    const quotes = new Map([
      [279944, q(279944, 600)], [2835, q(2835, 100)], [2840, q(2840, 50)], // 570 - 150 = 420
      [279988, q(279988, 10_000)], [2841, q(2841, 1_000)], [3478, q(3478, 200)], [2319, q(2319, 300)], // 9,500 - 6,000 = 3,500
      [273086, q(273086, 50_099, 32, 13)],
      [279981, q(279981, 89)], // 85 - 38 (merchant wood) = 47
    ]);
    const rows = campRows(book, camp, quotes, "market", 0.05);
    expect(rows.map((r) => [r.item, r.profit, r.blueprint, r.blueprintPrice])).toEqual([
      [279988, 3_500, 273086, 50_099],
      [279944, 420, null, null],
      [279981, 47, null, null],
    ]);
    expect(rows[0]!.blueprintSoldPerDay).toBe(13);
    // An unlisted Blueprint shows no price; an unlisted object has no profit.
    const thin = campRows(book, camp, new Map([[2841, q(2841, 1_000)]]), "market", 0.05);
    expect(thin.find((r) => r.item === 279988)).toMatchObject({ profit: null, blueprintPrice: null });
  });

  it("the shipped list: every object has a recipe, every Blueprint teaches one object, and the watchlist holds them all", () => {
    const book = parseRecipes(JSON.parse(readFileSync("src/data/recipes.json", "utf8")) as RecipeFile);
    expect(CAMP.objects.length).toBeGreaterThanOrEqual(30);
    for (const id of CAMP.objects) expect(book.byItem.get(id)?.length).toBeGreaterThan(0);
    for (const [, obj] of CAMP.blueprints) expect(CAMP.objects).toContain(obj);
    // Skill 20 objects (Blizzard: Sharpening Wheel, Faction Banner, Incense Candle) need no Blueprint; Tanning Rack does.
    const teaches = new Set(CAMP.blueprints.map(([, o]) => o));
    expect([279944, 279972, 279962].some((id) => teaches.has(id))).toBe(false);
    expect(teaches.has(279941)).toBe(true);
    const list = BUILT_IN_WATCHLISTS.find((w) => w.id === "camp")!;
    expect([...list.items].sort()).toEqual([...campItems(CAMP)].sort());
  });
});
