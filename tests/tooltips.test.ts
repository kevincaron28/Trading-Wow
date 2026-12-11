import { describe, expect, it } from "vitest";
import { localize, tipEntry, tooltipLines, tipShard } from "../collector/tooltips.ts";

const L = (en: string, fr: string) => ({ en_US: en, fr_FR: fr, de_DE: en });

// Shaped like Blizzard's /data/wow/item/{id} answer without a locale (every text in every locale).
const sword = {
  id: 1234,
  name: L("Ironblade of Testing", "Lame de fer de test"),
  sell_price: 2735,
  purchase_price: 13675,
  level: 32,
  required_level: 27,
  is_equippable: true,
  preview_item: {
    item: { id: 1234 },
    name: L("Ironblade of Testing", "Lame de fer de test"),
    quality: { type: "UNCOMMON", name: L("Uncommon", "Inhabituel") },
    binding: { type: "ON_EQUIP", name: L("Binds when equipped", "Lié quand équipé") },
    inventory_type: { type: "WEAPON", name: L("One-Hand", "À une main") },
    item_subclass: { name: L("Sword", "Épée") },
    weapon: {
      damage: { display_string: L("21 - 40 Damage", "Dégâts : 21 - 40") },
      attack_speed: { display_string: L("Speed 2.40", "Vitesse 2,40") },
      dps: { display_string: L("(12.7 damage per second)", "(12,7 dégâts par seconde)") },
    },
    stats: [
      { type: { type: "STRENGTH" }, value: 5, display: { display_string: L("+5 Strength", "+5 Force"), color: { r: 255, g: 255, b: 255, a: 1 } } },
      { type: { type: "CRIT" }, value: 1, is_equip_bonus: true, display: { display_string: L("Equip: +1% critical", "Équipé : +1 % critique"), color: { r: 0, g: 255, b: 0, a: 1 } } },
    ],
    spells: [{ spell: { id: 1 }, description: L("Chance on hit: Wounds the target.", "Chances quand vous touchez : Blesse la cible.") }],
    sell_price: { value: 2735, display_strings: { header: L("Sell Price:", "Prix de vente :"), gold: "0", silver: "27", copper: "35" } },
    requirements: { level: { value: 27, display_string: L("Requires Level 27", "Niveau 27 requis") } },
    durability: { value: 75, display_string: L("Durability 75 / 75", "Durabilité 75 / 75") },
    description: L("Made for tests.", "Fait pour les tests."),
  },
};

describe("item tooltips", () => {
  it("picks one locale everywhere and falls back on English", () => {
    expect(localize({ a: L("Hi", "Salut"), b: [L("x", "")] }, "fr")).toEqual({ a: "Salut", b: ["x"] });
  });

  it("reads preview_item in the game's order", () => {
    const lines = tooltipLines(localize(sword, "en") as Record<string, unknown>);
    expect(lines).toEqual([
      ["Binds when equipped"],
      ["One-Hand", "", "Sword"],
      ["21 - 40 Damage", "", "Speed 2.40"],
      ["(12.7 damage per second)"],
      ["+5 Strength"],
      ["Equip: +1% critical", "g"],
      ["Durability 75 / 75"],
      ["Requires Level 27"],
      ["Chance on hit: Wounds the target.", "g"],
      ['"Made for tests."', "y"],
    ]);
  });

  it("keeps both languages and vendor prices, no levels when the preview has them", () => {
    const e = tipEntry(sword);
    expect(e.s).toBe(2735);
    expect(e.b).toBe(13675);
    expect(e.il).toBeUndefined();
    expect(e.fr[1]).toEqual(["À une main", "", "Épée"]);
    expect(e.fr.at(-1)).toEqual(['"Fait pour les tests."', "y"]);
  });

  it("an item without a preview gets its type and numeric levels only", () => {
    const e = tipEntry({ sell_price: 5, level: 10, required_level: 5, is_equippable: false, item_class: { name: L("Trade Goods", "Artisanat") }, item_subclass: { name: L("Herb", "Herbes") } });
    expect(e.en).toEqual([["Herb", "d"]]);
    expect(e.il).toBeUndefined();
    expect(e.rl).toBe(5);
    expect(e.s).toBe(5);
  });

  it("an empty body (404 everywhere) is stored as an empty entry", () => {
    expect(tipEntry({})).toEqual({ en: [], fr: [] });
    expect(tipShard(130)).toBe(2);
  });
});
