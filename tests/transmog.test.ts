import { describe, expect, it } from "vitest";
import { asGood, collectorLooks, median, randomSuffixes, readGear, transmogModule } from "../collector/build-transmog";
import { COLLECTOR_LOOKS } from "../src/data/transmog";
import { BUILT_IN_WATCHLISTS } from "../src/data/watchlists";

type Line = [string, string?, string?];
// Tooltips as Blizzard's API gives them (tip/ shards, 26 Dec 2026).
const chest = (stats: number, level = 34, extra: Line[] = [], armor = 231): { en: Line[] } => ({
  en: [["Binds when equipped"], ["Chest", "", "Mail"], [`${armor} Armor`], [`+${stats} Stamina`], ["Durability 100 / 100"], [`Requires Level ${level}`], ...extra],
});
const row = (cls = 4): [string, string, number, number, number, string] => ["x", "x", 3, cls, 3, ""];
// latest/ row: [min, market, listed, auctions, 24 h ago, 7-day average, sold in 24 h, last snapshot, sold a day over 7 days]
const at = (price: number, sold = 4, listed = 2) => [price, price, listed, listed, 0, price, sold, price, sold];

describe("collector looks (ROADMAP F12)", () => {
  it("reads slot, type, level, stats and effects from the tooltip", () => {
    expect(readGear(chest(27, 34, [["Equip: Improves your chance to hit by 1%.", "g"]]).en)).toEqual({ boe: true, kind: "Chest/Mail", level: 34, stats: 27, armor: 231, dps: 0, effects: 1 });
    expect(readGear([["Main Hand", "", "Sword"], ["96 - 178 Damage", "", "Speed 2.90"], ["(47.2 damage per second)"], ["+10 Spell Power"], ["+7 Swords"]]))
      .toEqual({ boe: false, kind: "Main Hand/Sword", level: 0, stats: 6, armor: 0, dps: 47.2, effects: 1 });
    expect(asGood(readGear(chest(27).en), readGear(chest(30, 36).en))).toBe(true);
    expect(asGood(readGear(chest(27).en), readGear(chest(20).en))).toBe(false);
    expect(asGood(readGear(chest(27).en), readGear(chest(40, 60).en))).toBe(false);
    expect(median([5, 1, 9])).toBe(5); expect(median([1, 3])).toBe(2);
  });

  it("lists a piece only when gear just as good costs a quarter of it or less, and sells", () => {
    const tips = { 1: chest(27), 2: chest(28), 3: chest(30, 36), 4: chest(27, 30), 5: chest(29), 6: chest(27, 34, [["Use: Something.", "g"]]) };
    const cat = Object.fromEntries(Object.keys(tips).map((k) => [k, row()]));
    const prices = { 1: at(689_000), 2: at(30_000), 3: at(28_000), 4: at(20_000), 5: at(40_000), 6: at(900_000) };
    const looks = (p: Record<string, number[]> = prices, suffix = new Set<string>(), t: typeof tips = tips) => collectorLooks(t, cat, p, suffix).map((l) => l.item);
    expect(collectorLooks(tips, cat, prices, new Set())).toEqual([{ item: 1, price: 689_000, reference: 30_000, peers: 5 }]);
    expect(looks({ ...prices, 1: at(100_000) })).toEqual([]); // under four times
    expect(looks({ ...prices, 1: at(689_000, 0) })).toEqual([]); // nobody buys it at that price
    expect(looks({ ...prices, 1: at(689_000, 4, 0) })).toEqual([]); // none on sale
    expect(looks(prices, new Set(["1"]))).toEqual([]); // random suffixes share one id: prices are mixed
    expect(looks({ 1: prices[1], 2: prices[2], 3: prices[3] })).toEqual([]); // too few pieces to compare with
  });

  it("knows the items sold with random suffixes, and writes the module", () => {
    expect([...randomSuffixes({ items: { 727: [["b12718", 499, 1, 1]], 10328: [["", 1, 1, 1]] } })]).toEqual(["727"]);
    expect(transmogModule([{ item: 10328, price: 1, reference: 1, peers: 3 }], "2026-12-26")).toContain("COLLECTOR_LOOKS: readonly number[] = [10328];");
  });

  it("ships a watchlist of them", () => {
    expect(COLLECTOR_LOOKS.length).toBeGreaterThanOrEqual(10);
    expect(BUILT_IN_WATCHLISTS.find((w) => w.id === "looks")!.items).toEqual([...COLLECTOR_LOOKS]);
  });
});
