import { describe, expect, it } from "vitest";
import {
  cooldown,
  correctCatalogRow,
  correctLines,
  correctTip,
  gameTipLines,
  itemArmor,
  itemStats,
  parseCsv,
  spellText,
  type GameItem,
  type GameItems,
} from "../collector/game-tables.ts";
import { applyGameItems } from "../collector/game-apply.ts";
import { cooldownsFromTables, recipesFromTables } from "../collector/build-recipes-wago.ts";
import type { TipShard } from "../collector/tooltips.ts";

const subs = { "4:2": ["Leather", "Cuir"], "2:7": ["Sword", "Epée"], "4:1": ["Cloth", "Tissu"] } as Record<string, [string, string]>;
const trousers: GameItem = {
  n: "Grovekeeper Trousers", q: 4, c: 4, s: 2, ic: 132577, il: 60, rl: 60, inv: 7, bd: 2, sp: 33238, bp: 166190,
  ar: 162, st: [[7, 20], [5, 19], [45, 21]],
};

describe("game tables: reading", () => {
  it("parses quoted CSV fields and keeps only the asked columns and rows", () => {
    const text = 'ID,Name_lang,X\n1,"A, ""quoted""\nline",9\n2,B,8\n';
    expect(parseCsv(text)).toEqual([{ ID: "1", Name_lang: 'A, "quoted"\nline', X: "9" }, { ID: "2", Name_lang: "B", X: "8" }]);
    expect(parseCsv(text, ["ID"], (r) => r.ID === "2")).toEqual([{ ID: "2" }]);
  });

  it("computes stats from the item level budget (Thinking Cap: 17 Intellect)", () => {
    const rpp = new Map([["42", { GoodF_0: "17" } as Record<string, string>]]);
    const sparse = { InventoryType: "1", ItemLevel: "42", OverallQualityID: "2", StatModifier_bonusStat_0: "5", StatPercentEditor_0: "10000" } as Record<string, string>;
    expect(itemStats(sparse, rpp)).toEqual([[5, 17]]);
  });

  it("computes armour from totals × slot × quality, cloaks as cloth", () => {
    const t = {
      quality: new Map([["38", { Qualitymod_2: "1" }]]),
      total: new Map([["38", { Leather: "200", Cloth: "100" }]]),
      shield: new Map([["38", { Quality_2: "500" }]]),
      location: new Map([["1", { Leathermodifier: "0.43" }], ["16", { Clothmodifier: "0.5" }]]),
    } as unknown as Parameters<typeof itemArmor>[3];
    expect(itemArmor(4, 2, { ItemLevel: "38", OverallQualityID: "2", InventoryType: "1" }, t)).toBe(86);
    expect(itemArmor(4, 0, { ItemLevel: "38", OverallQualityID: "2", InventoryType: "16" }, t)).toBe(50);
    expect(itemArmor(4, 6, { ItemLevel: "38", OverallQualityID: "2", InventoryType: "14" }, t)).toBe(500);
  });

  it("fills spell numbers: ranges from the variance, totals over the duration, plurals; drops what it cannot read", () => {
    const t = {
      en: new Map([
        ["1", { Description_lang: "Launches a bolt causing $s2 Frost damage, slowing by $s1% for $d." }],
        ["2", { Description_lang: "Bleeds for $o1 damage over $d." }],
        ["3", { Description_lang: "Gives $s1 $lcharge:charges;." }],
        ["4", { Description_lang: "Uses ${$m1*2} things." }],
      ]),
      fr: new Map(),
      effects: new Map([
        ["1", [{ EffectIndex: "0", EffectBasePointsF: "-50" }, { EffectIndex: "1", EffectBasePointsF: "50", Variance: "0.4" }]],
        ["2", [{ EffectIndex: "0", EffectBasePointsF: "31", EffectAuraPeriod: "3000" }]],
        ["3", [{ EffectIndex: "0", EffectBasePointsF: "1" }]],
        ["4", [{ EffectIndex: "0", EffectBasePointsF: "1" }]],
      ]),
      misc: new Map([["1", { DurationIndex: "9" }], ["2", { DurationIndex: "8" }]]),
      duration: new Map([["9", { Duration: "5000" }], ["8", { Duration: "15000" }]]),
    } as unknown as Parameters<typeof spellText>[2];
    expect(spellText("1", "en", t)).toBe("Launches a bolt causing 40 to 60 Frost damage, slowing by 50% for 5 sec.");
    expect(spellText("2", "en", t)).toBe("Bleeds for 155 damage over 15 sec.");
    expect(spellText("3", "en", t)).toBe("Gives 1 charge.");
    expect(spellText("4", "en", t)).toBeNull();
    expect(cooldown(120_000, "en")).toBe(" (2 Min Cooldown)");
    expect(cooldown(120_000, "fr")).toBe(" (2 min de recharge.)");
  });
});

describe("game tables: tooltips", () => {
  it("builds a whole tooltip for an item Blizzard does not know, in both languages", () => {
    expect(gameTipLines(trousers, "en", subs)).toEqual([
      ["Binds when equipped"], ["Legs", "", "Leather"], ["162 Armor"], ["+20 Stamina"], ["+19 Intellect"], ["+21 Spell Power", "g"], ["Requires Level 60"],
    ]);
    expect(gameTipLines(trousers, "fr", subs)).toEqual([
      ["Lié quand équipé"], ["Jambes", "", "Cuir"], ["Armure : 162"], ["+20 Endurance"], ["+19 Intelligence"], ["+21 Puissance des sorts", "g"], ["Niveau 60 requis"],
    ]);
  });

  it("corrects required level, armour and stats, but keeps a 1-point rounding difference", () => {
    const g: GameItem = { ...trousers, rl: 58, ar: 170, st: [[7, 21], [5, 19]] };
    const blizzard: [string, string?, string?][] = [["Binds when equipped"], ["Legs", "", "Leather"], ["162 Armor"], ["+20 Stamina"], ["+19 Intellect"], ["Durability 75 / 75"], ["Requires Level 60"]];
    expect(correctLines(blizzard as never, g, "en", subs)).toEqual([
      ["Binds when equipped"], ["Legs", "", "Leather"], ["170 Armor"], ["+20 Stamina"], ["+19 Intellect"], ["Durability 75 / 75"], ["Requires Level 58"],
    ]);
    const changed: GameItem = { ...g, st: [[4, 12], [7, 10]] };
    expect(correctLines(blizzard as never, changed, "en", subs).filter((l) => l[0].startsWith("+"))).toEqual([["+12 Strength"], ["+10 Stamina"]]);
  });

  it("replaces an effect text only when its numbers changed, keeping Blizzard's cooldown", () => {
    const g: GameItem = { ...trousers, st: undefined, ar: undefined, rl: 60, fx: [[0, "Restores 640 to 960 Health.", "Rend 640 à 960 points de vie."]], fxn: 1 };
    const same = [["Use: Restores 640 to 960 health.  Tastes good. (8 Min Cooldown)", "g"]];
    expect(correctLines(same as never, g, "en", subs)).toBe(same);
    const old = [["Use: Restores 300 to 700 health. (30 Mins Cooldown)", "g"]];
    expect(correctLines(old as never, g, "en", subs)).toEqual([["Use: Restores 640 to 960 Health. (30 Mins Cooldown)", "g"]]);
  });

  it("drops Blizzard's old Equip line when the game turned it into a stat", () => {
    const g: GameItem = { ...trousers, ar: 54, rl: 50, st: [[5, 14], [43, 4]] };
    const blizzard = [["54 Armor"], ["+14 Intellect"], ["Requires Level 50"], ["Equip: Restores 4 mana per 5 sec.", "g"]];
    expect(correctLines(blizzard as never, g, "en", subs)).toEqual([["54 Armor"], ["+14 Intellect"], ["+4 Mana Regeneration per 5 sec", "g"], ["Requires Level 50"]]);
  });

  it("returns the same objects when nothing changes", () => {
    const tip = { en: gameTipLines(trousers, "en", subs), fr: gameTipLines(trousers, "fr", subs), s: 33238, b: 166190 };
    expect(correctTip(tip, trousers, subs)).toBe(tip);
    expect(correctTip({ ...tip, s: 1 }, trousers, subs).s).toBe(33238);
  });

  it("corrects catalog rows: the game's name and quality win, French and icon only when missing", () => {
    const g: GameItem = { ...trousers, n: "Nomad Trousers", f: "Pantalon nomade", q: 3 };
    expect(correctCatalogRow(["Gypsy Trousers", "Pantalon de gitan", 2, 4, 2, "123"], g)).toEqual(["Nomad Trousers", "Pantalon de gitan", 3, 4, 2, "123"]);
    expect(correctCatalogRow(["Skyseer's Pants", "Skyseer's Pants", 1, -1, -1, ""], g)).toEqual(["Nomad Trousers", "Pantalon nomade", 3, 4, 2, "132577"]);
  });
});

describe("game-apply", () => {
  it("adds unknown listed items, completes name-only rows, and changes nothing on a second run", () => {
    const game: GameItems = { v: 1, build: "x", at: 0, subclasses: subs, items: { "273884": trousers, "263015": { ...trousers, n: "Skyseer's Pants", q: 2 } } };
    const catalog: Record<string, [string, string, number, number, number, string]> = { "263015": ["Skyseer's Pants", "Skyseer's Pants", 1, -1, -1, ""] };
    const tips: TipShard[] = Array.from({ length: 64 }, () => ({ v: 1, items: {} }));
    const first = applyGameItems(catalog, tips, game, [273884, 263015, 999]);
    expect(first).toMatchObject({ added: 1, completed: 1, tipsAdded: 2 });
    expect(catalog["273884"]![0]).toBe("Grovekeeper Trousers");
    expect(tips[273884 % 64]!.items["273884"]!.g).toBe(1);
    const second = applyGameItems(catalog, tips, game, [273884, 263015]);
    expect(second).toMatchObject({ added: 0, completed: 0, corrected: 0, tipsAdded: 0, tipsCorrected: 0, catalogChanged: false });
    expect(second.shardsChanged.size).toBe(0);
  });
});

describe("recipes from the game tables", () => {
  it("takes the tables' reagents, keeps a known recipe's quantity range, adds new recipes and vendor prices", () => {
    const t: Parameters<typeof recipesFromTables>[0] = {
      abilities: [{ ID: "1353", SkillLine: "165", Spell: "2149" }, { ID: "57129", SkillLine: "164", Spell: "1277780" }, { ID: "9", SkillLine: "40", Spell: "9" }],
      effects: [
        { SpellID: "2149", Effect: "24", EffectItemType: "2302", EffectBasePointsF: "1", DifficultyID: "0" },
        { SpellID: "1277780", Effect: "24", EffectItemType: "266145", EffectBasePointsF: "2", DifficultyID: "0" },
        { SpellID: "9", Effect: "24", EffectItemType: "5530", EffectBasePointsF: "1", DifficultyID: "0" },
      ],
      reagents: [
        { SpellID: "2149", Reagent_0: "2318", ReagentCount_0: "2", Reagent_1: "2320", ReagentCount_1: "1" },
        { SpellID: "1277780", Reagent_0: "11371", ReagentCount_0: "8" } as Record<string, string>,
        { SpellID: "9", Reagent_0: "1", ReagentCount_0: "1" } as Record<string, string>,
      ],
      sparse: [{ ID: "2320", BuyPrice: "10", VendorStackCount: "1" }],
    };
    const { recipes, vendor } = recipesFromTables(t, [[1353, 165, 2302, 1, 3, [[2320, 1], [2318, 3]]]]);
    expect(recipes).toEqual([[1353, 165, 2302, 1, 3, [[2320, 1], [2318, 2]]], [57129, 164, 266145, 2, 2, [[11371, 8]]]]);
    expect(vendor).toEqual({ "2320": 10 });
  });

  it("reads recipe cooldowns: own, shared by category, from category charges; skips short ones and other difficulties", () => {
    const abilities = [
      { ID: "1", Spell: "11" }, // own 4-day cooldown
      { ID: "2", Spell: "12" }, // shared 1-day category cooldown (transmute-like)
      { ID: "3", Spell: "13" }, // same category
      { ID: "4", Spell: "14" }, // 1.5 s: a global cooldown, not a craft cooldown
      { ID: "5", Spell: "15" }, // cooldown from its charge category
      { ID: "6", Spell: "16" }, // only a heroic-difficulty row
      { ID: "7", Spell: "17" }, // not a recipe we keep
    ];
    const cooldowns = [
      { SpellID: "11", DifficultyID: "0", RecoveryTime: "345600000", CategoryRecoveryTime: "0" },
      { SpellID: "12", DifficultyID: "0", RecoveryTime: "0", CategoryRecoveryTime: "86400000" },
      { SpellID: "13", DifficultyID: "0", RecoveryTime: "0", CategoryRecoveryTime: "86400000" },
      { SpellID: "14", DifficultyID: "0", RecoveryTime: "1500", CategoryRecoveryTime: "0" },
      { SpellID: "16", DifficultyID: "2", RecoveryTime: "86400000", CategoryRecoveryTime: "0" },
      { SpellID: "17", DifficultyID: "0", RecoveryTime: "86400000", CategoryRecoveryTime: "0" },
    ];
    const categories = [
      { SpellID: "12", DifficultyID: "0", Category: "1205", ChargeCategory: "0" },
      { SpellID: "13", DifficultyID: "0", Category: "1205", ChargeCategory: "0" },
      { SpellID: "15", DifficultyID: "0", Category: "0", ChargeCategory: "900" },
    ];
    const categoryInfo = [{ ID: "900", ChargeRecoveryTime: "259200000" }];
    expect(cooldownsFromTables({ abilities, cooldowns, categories, categoryInfo }, new Set([1, 2, 3, 4, 5, 6]))).toEqual({
      "1": [345_600, 0],
      "2": [86_400, 1205],
      "3": [86_400, 1205],
      "5": [259_200, 900],
    });
    expect(cooldownsFromTables({ abilities }, new Set([1]))).toEqual({});
  });
});
