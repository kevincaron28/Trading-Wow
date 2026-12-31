/** Level up calculator (ROADMAP item 51): recipe data, skill-up estimate, route, backup crafts and the shopping list. */
import { describe, expect, it } from "vitest";
import { readFileSync } from "node:fs";
import { expand, levelRows, parseHotfixes, parseSources, plainName, readTeachItem, type LevelInputs } from "../collector/build-leveling";
import { RECIPE_MERCHANTS } from "../src/data/recipeMerchants";
import { LANGS } from "../src/lib/i18n";
import { PROFESSIONS } from "../src/lib/crafting";
import { FISH_STEPS, HERB_NODES, MINING_NODES, SKIN_STEPS } from "../src/data/gathering";
import { ALL_PROFESSIONS, PRIMARY_PROFESSIONS, SECONDARY_PROFESSIONS, gatherGuide, isGathering, skinnableLevel } from "../src/lib/gathering";
import { LEVEL_TEXTS, lt } from "../src/lib/lang/levelup";
import { LEVEL_PROFESSIONS, addonList, houseBack, listByDay, parseLeveling, planLevels, ranksOf, shoppingList, skillChance, skillColor, trainStops, type LevelOptions, type LevelRecipe } from "../src/lib/leveling";
import { NO_CHOICES, loadLevelSettings, skillInput } from "../src/app/levelup";

const shipped = parseLeveling(JSON.parse(readFileSync(new URL("../src/data/leveling.json", import.meta.url), "utf8")));
const book = JSON.parse(readFileSync(new URL("../src/data/recipes.json", import.meta.url), "utf8")) as { recipes: [number, number, number, number, number, [number, number][]][] };

const TAILORING = 197;
const recipe = (r: Partial<LevelRecipe> & { id: number }): LevelRecipe => ({ profession: TAILORING, item: 1000 + r.id, makes: 1, yellow: 50, grey: 100, learn: 1, how: "T", reagents: [{ id: 1, qty: 1 }], teach: [], sells: 0, ...r });
const prices: Record<number, number> = { 1: 10, 2: 30, 3: 100 };
const options = (o: Partial<LevelOptions> = {}): LevelOptions => ({ profession: TAILORING, from: 1, to: 50, choice: "cheapest", price: (id) => prices[id] ?? null, vendor: new Map([[9, 4]]), ...o });

describe("skill-up estimate", () => {
  it("is certain while orange, falls from yellow to grey, and is the addon's curve", () => {
    const r = { yellow: 15, grey: 55 };
    expect(skillChance(r, 14)).toBe(1);
    expect(skillChance(r, 15)).toBe(1);
    expect(skillChance(r, 35)).toBe(0.5);
    expect(skillChance(r, 54)).toBe(0.05);
    expect(skillChance(r, 55)).toBe(0);
    expect([14, 15, 35, 55].map((n) => skillColor(r, n))).toEqual(["orange", "yellow", "green", "grey"]);
  });

  it("gives about the crafts players count: Rough Sharpening Stone from 1 to 30 in some 32 crafts", () => {
    const stone = shipped.find((r) => r.item === 2862)!;
    const plan = planLevels([stone], { profession: 164, from: 1, to: 30, choice: "cheapest", price: () => 10, vendor: new Map() });
    expect(plan.crafts).toBeGreaterThanOrEqual(30);
    expect(plan.crafts).toBeLessThanOrEqual(35);
  });
});

describe("route", () => {
  it("takes the cheapest craft per point and stops where nothing gives one", () => {
    const plan = planLevels([recipe({ id: 1, yellow: 20, grey: 30 }), recipe({ id: 2, reagents: [{ id: 2, qty: 1 }], yellow: 40, grey: 45 })], options());
    expect(plan.steps.map((s) => s.recipe.id)).toEqual([1, 2]);
    expect(plan.steps[0]!.from).toBe(1);
    // Recipe 1 costs 10 / chance: past the point where that is more than 30, recipe 2 is cheaper.
    expect(plan.steps[0]!.to).toBe(27);
    expect(plan.gaps).toEqual([{ from: 45, to: 50 }]);
    expect(plan.points).toBe(44);
    expect(plan.wanted).toBe(49);
  });

  it("never prices what has no price: the craft is left out and counted", () => {
    const plan = planLevels([recipe({ id: 1 }), recipe({ id: 2, reagents: [{ id: 77, qty: 1 }] })], options());
    expect(plan.steps.map((s) => s.recipe.id)).toEqual([1]);
    expect(plan.leftOut.map((l) => [l.recipe.id, l.why])).toEqual([[2, "noPrice"]]);
  });

  it("waits for the skill a recipe asks for", () => {
    const plan = planLevels([recipe({ id: 1, reagents: [{ id: 3, qty: 1 }], grey: 200, yellow: 200 }), recipe({ id: 2, learn: 20, grey: 200, yellow: 200 })], options());
    expect(plan.steps.map((s) => [s.recipe.id, s.from, s.to])).toEqual([[1, 1, 20], [2, 20, 50]]);
  });

  const sold = recipe({ id: 5, how: "V", learn: 5, yellow: 200, grey: 220, teach: [{ item: 500, skill: 5, merchant: 40, binds: false, specialization: false }] });
  const dear = recipe({ id: 6, reagents: [{ id: 3, qty: 1 }], yellow: 200, grey: 220 });

  it("buys a recipe where the player chose, counts it once, and leaves it out when that place has no price", () => {
    const at = (choice: LevelOptions["choice"], ah: number | null) => planLevels([sold, dear], options({ choice, price: (id) => (id === 500 ? ah : prices[id] ?? null) }));
    expect(at("cheapest", 25).steps[1]!.buy).toMatchObject({ from: "ah", price: 25, item: 500, skill: 5 });
    expect(at("cheapest", 60).steps[1]!.buy).toMatchObject({ from: "merchant", price: 40 });
    expect(at("merchant", 25).recipes).toBe(40);
    expect(at("ah", 60).recipes).toBe(60);
    const none = at("ah", null);
    expect(none.steps.map((s) => s.recipe.id)).toEqual([6]);
    expect(none.leftOut.map((l) => l.why)).toEqual(["noRecipe"]);
    // Bound recipes are never on the auction house, whatever a price says.
    const bound = { ...sold, teach: [{ ...sold.teach[0]!, merchant: 0, binds: true }] };
    expect(planLevels([bound, dear], options({ price: (id) => (id === 500 ? 25 : prices[id] ?? null) })).steps.map((s) => s.recipe.id)).toEqual([6]);
  });

  it("does not send a player to the other faction's only merchant", () => {
    const scorpid = { ...sold, teach: [{ item: 5483, skill: 5, merchant: 140, binds: false, specialization: false }] };
    const ids = (side?: "alliance" | "horde") => planLevels([scorpid, dear], options({ ...(side ? { side } : {}) })).steps.map((s) => s.recipe.id);
    expect(ids("horde")).toContain(5);
    expect(ids("alliance")).toEqual([6]);
    expect(ids()).toContain(5);
  });

  it("one recipe can have its own source, a known one costs nothing, a skipped one is gone", () => {
    const price = (id: number) => (id === 500 ? 25 : prices[id] ?? null);
    expect(planLevels([sold, dear], options({ price, choiceFor: new Map([[5, "merchant"]]) })).recipes).toBe(40);
    const known = planLevels([sold, dear], options({ price, known: new Set([5]) }));
    expect(known.steps.map((s) => s.recipe.id)).toEqual([5]);
    expect(known.recipes).toBe(0);
    expect(planLevels([sold, dear], options({ price, skip: new Set([5]) })).steps.map((s) => s.recipe.id)).toEqual([6]);
  });

  it("does not use recipes of an unknown source or of a specialization until the player knows them", () => {
    const loot = recipe({ id: 7, how: "?", learn: 0 });
    const goblin = recipe({ id: 8, how: "X", learn: 1 });
    expect(planLevels([loot, goblin], options()).steps).toEqual([]);
    expect(planLevels([loot, goblin], options({ known: new Set([7]) })).steps.map((s) => s.recipe.id)).toEqual([7]);
  });

  it("offers two backup crafts, and swapping one in changes the route, the total and the list", () => {
    const all = [recipe({ id: 1, yellow: 60 }), recipe({ id: 2, yellow: 60, reagents: [{ id: 2, qty: 1 }] }), recipe({ id: 3, yellow: 60, reagents: [{ id: 3, qty: 1 }] }), recipe({ id: 4, yellow: 60, reagents: [{ id: 3, qty: 2 }] })];
    const plan = planLevels(all, options());
    expect(plan.steps).toHaveLength(1);
    const backup = plan.steps[0]!.backups;
    expect(backup.map((b) => [b.recipe.id, b.from, b.to, b.extra])).toEqual([[2, 1, 50, 49 * 20], [3, 1, 50, 49 * 90]]);
    const swapped = planLevels(all, options({ pins: [{ from: 1, to: 50, recipe: 2 }] }));
    expect(swapped.steps.map((s) => s.recipe.id)).toEqual([2]);
    expect(swapped.total).toBe(plan.total + backup[0]!.extra);
    expect(shoppingList(plan).map((r) => r.item)).toEqual([1]);
    expect(shoppingList(swapped).map((r) => r.item)).toEqual([2]);
  });

  it("stops for the next rank with its price, the same at the trainer of a secondary profession", () => {
    const wide = recipe({ id: 1, yellow: 400, grey: 400 });
    const plan = planLevels([wide], options({ to: 300 }));
    expect(plan.stops.map((s) => [s.cap, s.skill, s.level, s.cost])).toEqual([[75, 50, 10, 500], [150, 125, 20, 5_000], [225, 200, 35, 50_000]]);
    expect(plan.training).toBe(55_500);
    const cooking = planLevels([{ ...wide, profession: 185 }], options({ profession: 185, to: 100 }));
    expect(cooking.stops.map((s) => s.cost)).toEqual([500]);
    expect(cooking.training).toBe(500);
  });

  it("makes a material itself when that is cheaper, from the skill its recipe asks for", () => {
    const bolt = recipe({ id: 1, item: 3, learn: 10, yellow: 11, grey: 12, reagents: [{ id: 1, qty: 2 }] });
    const shirt = recipe({ id: 2, yellow: 200, grey: 200, reagents: [{ id: 3, qty: 1 }] });
    const bought = planLevels([bolt, shirt], options({ from: 20 }));
    expect(bought.materials).toBe(30 * 100);
    const made = planLevels([bolt, shirt], options({ from: 20, make: true }));
    expect(made.materials).toBe(30 * 20);
    expect(shoppingList(made)).toEqual([{ item: 1, units: 60, unit: 10, from: "ah", recipe: false }]);
  });

  it("uses up what earlier steps made before buying more, and counts what a merchant pays for the rest", () => {
    const bolt = recipe({ id: 1, item: 3, yellow: 21, grey: 21, reagents: [{ id: 1, qty: 1 }], sells: 2 });
    const shirt = recipe({ id: 2, item: 50, learn: 21, yellow: 200, grey: 200, reagents: [{ id: 3, qty: 1 }], sells: 5 });
    const plan = planLevels([bolt, shirt], options());
    expect(plan.steps.map((s) => s.crafts)).toEqual([20, 29]);
    // 20 bolts made on the way, 9 bought.
    expect(shoppingList(plan)).toEqual([{ item: 3, units: 9, unit: 100, from: "ah", recipe: false }, { item: 1, units: 20, unit: 10, from: "ah", recipe: false }]);
    expect(plan.materials).toBe(20 * 10 + 9 * 100);
    expect(plan.back).toBe(29 * 5);
  });

  it("drops a recipe bought for a few points when the route is cheaper without it", () => {
    const base = recipe({ id: 1, yellow: 200, grey: 200, reagents: [{ id: 2, qty: 1 }] });
    // Point by point, 60 copper spread over what it can still give looks cheap; it goes grey before that pays.
    const trap = recipe({ id: 2, how: "V", learn: 1, yellow: 10, grey: 40, reagents: [{ id: 9, qty: 1 }], teach: [{ item: 500, skill: 1, merchant: 900, binds: false, specialization: false }] });
    const plain = planLevels([base, trap], options({ tidy: false }));
    const tidy = planLevels([base, trap], options());
    expect(tidy.total).toBeLessThanOrEqual(plain.total);
    expect(tidy.gaps).toEqual([]);
  });
});

/** The addon's `ns.levelRoute` (Guilded repo, addon/GoldCandle/Learning.lua) with merchant resale left out, line for line. */
function addonRoute(recipes: readonly LevelRecipe[], o: LevelOptions): { id: number; from: number; to: number }[] {
  const out: { id: number; from: number; to: number }[] = [];
  const list = planCandidates(recipes, o);
  const owned = new Set<number>();
  for (let at = o.from; at < o.to; at++) {
    let best: (typeof list)[number] | null = null;
    let bestScore = Infinity;
    for (const c of list) {
      const chance = c.req <= at ? skillChance(c.r, at) : 0;
      if (chance <= 0) continue;
      let score = c.cost / chance;
      if (c.price && !owned.has(c.r.id)) score += c.price / Math.max(1, Math.min(c.r.grey, o.to) - at);
      if (score < bestScore) { best = c; bestScore = score; }
    }
    if (!best) break;
    owned.add(best.r.id);
    const last = out[out.length - 1];
    if (last?.id === best.r.id) last.to = at + 1;
    else out.push({ id: best.r.id, from: at, to: at + 1 });
  }
  return out;
}
function planCandidates(recipes: readonly LevelRecipe[], o: LevelOptions) {
  return recipes.filter((r) => r.profession === o.profession && (r.how === "A" || r.how === "T")).flatMap((r) => {
    let cost = 0;
    for (const m of r.reagents) {
      const unit = Math.min(o.vendor.get(m.id) ?? Infinity, o.price(m.id) ?? Infinity);
      cost += unit * m.qty;
    }
    return Number.isFinite(cost) ? [{ r, cost, req: r.learn, price: 0 }] : [];
  });
}

describe("shipped recipes", () => {
  it("gives the addon's route for the same prices and recipes", () => {
    // Any fixed prices do: a spread of values from the item id.
    const price = (id: number) => 20 + ((id * 7919) % 997);
    for (const profession of LEVEL_PROFESSIONS) {
      const o: LevelOptions = { profession, from: 1, to: 300, choice: "merchant", price, vendor: new Map(), tidy: false };
      const trainers = shipped.filter((r) => r.how === "A" || r.how === "T");
      const mine = planLevels(trainers, o).steps.map((s) => ({ id: s.recipe.id, from: s.from, to: s.to }));
      const theirs = addonRoute(trainers, o);
      expect(mine.slice(0, theirs.length), String(profession)).toEqual(theirs);
    }
  });

  it("covers every profession from 1 to 300 when every material has a price", () => {
    for (const profession of LEVEL_PROFESSIONS) {
      const plan = planLevels(shipped, { profession, from: 1, to: 300, choice: "cheapest", price: () => 100, vendor: new Map() });
      expect(plan.gaps, String(profession)).toEqual([]);
    }
  });

  it("has sound rows: skills in order, reagents, the crafts list's own recipes unchanged", () => {
    const ids = new Set<number>();
    const known = new Map(book.recipes.map((r) => [r[0], r]));
    for (const r of shipped) {
      expect(ids.has(r.id)).toBe(false);
      ids.add(r.id);
      expect(r.yellow).toBeGreaterThan(0);
      expect(r.grey).toBeGreaterThanOrEqual(r.yellow);
      expect(r.reagents.length).toBeGreaterThan(0);
      if (r.item) expect(known.get(r.id)?.[5]).toEqual(r.reagents.map((x) => [x.id, x.qty]));
      else expect(r.name?.en).toBeTruthy();
      if (r.how === "A" || r.how === "T") expect(r.learn).toBeGreaterThan(0);
      // A merchant's price only where a merchant is known to sell the recipe.
      if (r.how !== "V") expect(r.teach.every((x) => x.merchant === 0)).toBe(true);
    }
    expect(shipped.filter((r) => !r.item).length).toBeGreaterThan(150);
    expect(book.recipes.every((r) => r[2] > 0)).toBe(true);
  });
});

describe("every profession of WoW Forever", () => {
  it("covers the nine primary and three secondary ones, each with a craft route or a guide", () => {
    // The game's list, as Icy Veins' and Warcraft Tavern's WoW Forever overviews give it.
    const names = (list: readonly number[]) => list.map((p) => PROFESSIONS[p]!.en).sort();
    expect(names(PRIMARY_PROFESSIONS)).toEqual(["Alchemy", "Blacksmithing", "Enchanting", "Engineering", "Herbalism", "Leatherworking", "Mining", "Skinning", "Tailoring"]);
    expect(names(SECONDARY_PROFESSIONS)).toEqual(["Cooking", "First Aid", "Fishing"]);
    expect([...ALL_PROFESSIONS].sort()).toEqual(Object.keys(PROFESSIONS).map(Number).sort());
    for (const p of ALL_PROFESSIONS) {
      if (isGathering(p)) expect(gatherGuide(p, 1, 300).length, String(p)).toBeGreaterThan(0);
      else expect(shipped.some((r) => r.profession === p), String(p)).toBe(true);
    }
  });

  it("guides from 1 to 300 without a hole, on either side", () => {
    for (const p of ALL_PROFESSIONS.filter(isGathering)) {
      for (const side of ["alliance", "horde", undefined] as const) {
        const steps = gatherGuide(p, 1, 300, side);
        expect(steps[0]!.from).toBe(1);
        expect(steps[steps.length - 1]!.to).toBe(300);
        steps.slice(1).forEach((g, i) => expect(g.from).toBe(steps[i]!.to));
        for (const g of steps) expect(g.zones.length, `${p} ${g.from} ${side}`).toBeGreaterThan(0);
      }
    }
  });

  it("names something that gives a point at every skill", () => {
    for (const nodes of [MINING_NODES, HERB_NODES]) for (let skill = 1; skill < 300; skill++) expect(nodes.some((n) => n.min <= skill && skill < n.grey), String(skill)).toBe(true);
    // Also with only the veins and herbs of the zones that the guide names, on either side.
    for (const p of [186, 182]) for (const side of ["alliance", "horde"] as const) for (const g of gatherGuide(p, 1, 300, side)) {
      for (let skill = g.from; skill < g.to; skill++) expect(g.nodes.some((n) => n.min <= skill && skill < n.grey), `${p} ${side} ${skill}`).toBe(true);
    }
    for (const g of SKIN_STEPS) for (const side of ["alliance", "horde"] as const) {
      for (let skill = g.from; skill < g.to; skill++) expect(g.beasts.some((b) => (!b.side || b.side === side) && b.from <= skill && skill < b.to), `${side} ${skill}`).toBe(true);
      // The easiest beasts named can be skinned as soon as the row starts.
      for (const b of g.beasts) expect(skinnableLevel(b.from), b.names[0]).toBeGreaterThanOrEqual(b.levels[0]);
    }
    for (const f of FISH_STEPS) expect(f.from + (f.lure?.plus ?? 0), String(f.from)).toBeGreaterThanOrEqual(f.cast);
  });

  it("cuts the guide to the skills asked for and to the player's side", () => {
    expect(gatherGuide(186, 140, 155).map((g) => [g.from, g.to])).toEqual([[140, 155]]);
    expect(gatherGuide(186, 140, 155)[0]!.nodes.map((n) => n.item)).toEqual([2772, 2775, 2771]);
    expect(gatherGuide(182, 1, 70, "horde")[0]!.zones).not.toContain("Elwynn Forest");
    expect(gatherGuide(393, 1, 75, "alliance")[0]!.beasts.map((b) => b.zone)).toEqual(["Elwynn Forest"]);
  });

  it("knows which beasts a skill can skin", () => {
    // The guides' examples: level 15 asks 50, 19 asks 90, 20 asks 100, 40 asks 200, 41 asks 205.
    expect([1, 9, 10, 50, 90, 99, 100, 200, 204, 205, 300].map(skinnableLevel)).toEqual([10, 10, 11, 15, 19, 19, 20, 40, 40, 41, 60]);
  });

  it("smelts where that gives points and leaves the rest to mining", () => {
    const plan = planLevels(shipped, { profession: 186, from: 1, to: 300, choice: "cheapest", price: (id) => (id < 3000 ? 100 : 100_000), vendor: new Map(), make: true });
    expect(plan.gaps).toEqual([{ from: 140, to: 155 }, { from: 185, to: 300 }]);
    expect(plan.leftOut).toEqual([]);
    // wow-professions.com's list for the same smelts: 140 copper, 70 tin, 43 silver (and about 60 more to 125), 20 iron to 138, 25 gold to 177.
    const units = new Map(shoppingList(plan).map((r) => [r.item, r.units]));
    expect(units.get(2776)).toBeGreaterThan(25);
    expect(units.get(2776)).toBeLessThan(70);
  });

  it("tells how each rank is learned: a trainer, a book at the game's price, a quest", () => {
    expect(trainStops(186, 1, 300).map((r) => [r.cap, r.skill, r.level, r.cost])).toEqual([[75, 50, 0, 500], [150, 125, 10, 5_000], [225, 200, 25, 50_000]]);
    for (const p of SECONDARY_PROFESSIONS) {
      const [trainer, book, quest] = ranksOf(p);
      expect([trainer!.cost, book!.cost, quest!.cost]).toEqual([500, 10_000, 0]);
      for (const side of ["alliance", "horde"]) for (const r of [book!, quest!]) expect(r.who!.some(([, , of]) => !of || of === side)).toBe(true);
    }
    expect(SECONDARY_PROFESSIONS.map((p) => [p, ranksOf(p)[0]!.level])).toEqual(expect.arrayContaining([[185, 0], [129, 0], [356, 10]]));
    expect(trainStops(197, 1, 300)).toHaveLength(3);
  });
});

describe("what the crafts bring and what the list cost", () => {
  it("counts at most a day of sales on the house, the rest at a merchant", () => {
    const left = [{ item: 1, units: 40, sells: 5 }, { item: 2, units: 10, sells: 50 }, { item: 3, units: 4, sells: 1 }];
    const quote = (id: number) => (id === 1 ? { price: 100, perDay: 12.8 } : id === 2 ? { price: 40, perDay: 99 } : null);
    expect(houseBack(left, quote, 0.05)).toBe(12 * 95 + 28 * 5 + 10 * 50 + 4);
  });
  it("prices the same list on past days and skips a day that misses a price", () => {
    const D = 86_400;
    const rows = [{ item: 1, units: 10, unit: 9, from: "ah" as const, recipe: false }, { item: 2, units: 2, unit: 7, from: "merchant" as const, recipe: false }];
    const daily = new Map([[1, [{ time: 10 * D, close: 5 }, { time: 11 * D, close: 6 }]]]);
    expect(listByDay(rows, daily, [9 * D, 10 * D, 11 * D, 14 * D, 15 * D])).toEqual([{ time: 10 * D, total: 64 }, { time: 11 * D, total: 74 }, { time: 14 * D, total: 74 }]);
  });
});

describe("recipe merchants", () => {
  it("names merchants only for recipe items sold for gold", () => {
    const sold = new Set(shipped.flatMap((r) => r.teach.filter((x) => x.merchant > 0).map((x) => x.item)));
    for (const [id, m] of Object.entries(RECIPE_MERCHANTS)) {
      expect(sold.has(Number(id)), id).toBe(true);
      expect(m.at.length, id).toBeGreaterThan(0);
    }
  });
});

describe("list for the addon", () => {
  const rows = [
    { item: 2589, units: 120, unit: 31.2, from: "ah" as const, recipe: false },
    { item: 2320, units: 40, unit: 10, from: "merchant" as const, recipe: false },
    { item: 30001, units: 1, unit: 4545, from: "ah" as const, recipe: true },
  ];
  it("writes the agreed line: auction goods only, whole copper rounded up, the count last", () => {
    expect(addonList("Tailoring 1-75", rows)).toBe("GC1;Tailoring 1-75;2589x120@35;30001x1@5000;#2");
    expect(addonList("Tailoring", [rows[1]!])).toBeNull();
  });
  it("keeps the name and amounts inside the format", () => {
    expect(addonList("#a;b|c", rows)!.split(";")[1]).toBe("a b c");
    expect([...addonList("é".repeat(60), rows)!.split(";")[1]!]).toHaveLength(40);
    expect(addonList(";", rows)!.split(";")[1]).toBe("Level up");
    expect(addonList("x", [{ ...rows[0]!, units: 20_000 }])).toContain("x10000@");
    const many = Array.from({ length: 250 }, (_, i) => ({ ...rows[0]!, item: i + 1 }));
    expect(addonList("x", many)!.endsWith(";#200")).toBe(true);
  });
  it("can stop at a training rank", () => {
    const plan = planLevels([recipe({ id: 1, yellow: 400, grey: 400 })], options({ to: 100 }));
    expect(shoppingList(plan)[0]!.units).toBe(99);
    expect(shoppingList(plan, 75)[0]!.units).toBe(74);
  });
});

describe("recipe data builder", () => {
  it("reads the source list: skills, sets of names, and refuses a line it can't read", () => {
    expect(parseSources("# note\n[Tailoring]\nA Bolt\nC Shirt\nT25 {Red,Blue} Robe; Vest\nV Hat")).toEqual([
      { profession: 197, name: "Bolt", how: "A", skill: 1 }, { profession: 197, name: "Shirt", how: "T", skill: 1 },
      { profession: 197, name: "Red Robe", how: "T", skill: 25 }, { profession: 197, name: "Blue Robe", how: "T", skill: 25 }, { profession: 197, name: "Vest", how: "T", skill: 25 },
      { profession: 197, name: "Hat", how: "V", skill: 0 },
    ]);
    expect(() => parseSources("[Tailoring]\nT Robe")).toThrow(/line 2/);
    expect(() => parseSources("[Juggling]")).toThrow(/profession/);
    expect(expand("{a,b} {c,d}")).toEqual(["a c", "a d", "b c", "b d"]);
    expect(plainName("Elixir of Ogre’s Might (Forever)")).toBe("elixir of ogres might");
  });

  it("reads a recipe item's tooltip", () => {
    const tip = { b: 500, en: [["Binds when picked up"], ["Requires Tribal Leatherworking"], ["Requires Leatherworking (50)"], ["Light Leather (4), Coarse Thread (2)"], ["Fine Leather Gloves", "q"]] as [string, string?][] };
    expect(readTeachItem(2408, "Pattern: Fine Leather Gloves", tip)).toEqual({ id: 2408, taught: "Fine Leather Gloves", profession: 165, skill: 50, makes: "Fine Leather Gloves", reagents: "Light Leather (4), Coarse Thread (2)", flags: 3 });
    expect(readTeachItem(1, "Libram of Focus", { en: [["Requires Level 50"]] })).toBeNull();
  });

  it("joins the tables, keeps unknown sources as unknown and drops what has no skill colors", () => {
    const input: LevelInputs = {
      recipes: [[1, 197, 100, 1, 1, [[5, 2]]], [2, 197, 101, 1, 1, [[5, 1]]], [3, 197, 102, 1, 1, [[5, 1]]], [4, 197, 103, 1, 1, [[5, 1]]]],
      cooldowns: { 4: [1, 0] },
      csv: [
        { key: "100", profession: "Tailoring", name: "Red Robe", reagents: "5:9", yellow: "60", grey: "90" },
        { key: "101", profession: "Tailoring", name: "Blue Robe", reagents: "5:1", yellow: "70", grey: "95" },
        { key: "102", profession: "Tailoring", name: "Odd Robe", reagents: "5:1", yellow: "0", grey: "0" },
        { key: "103", profession: "Tailoring", name: "Slow Robe", reagents: "5:1", yellow: "60", grey: "90" },
        { key: "-7", profession: "Enchanting", name: "Enchant Hat - Cheer", reagents: "5:3", yellow: "20", grey: "40" },
      ],
      items: { 5: ["Cloth", "Tissu", 1, 7, 5, ""], 100: ["Red Robe", "Robe rouge", 1, 4, 1, ""], 200: ["Pattern: Red Robe", "Patron : Robe rouge", 1, 9, 2, ""], 201: ["Formula: Enchant Hat - Cheer", "Formule : enchantement de chapeau", 1, 9, 8, ""] },
      tips: new Map([[200, { b: 300, en: [["Requires Tailoring (40)"], ["Cloth (2)"], ["Red Robe", "q"]] }], [201, { b: 80, en: [["Requires Enchanting (10)"]] }], [100, { s: 12, en: [] }]]),
      sources: "[Tailoring]\nV Red Robe",
    };
    const { rows, report } = levelRows(input);
    expect(rows).toEqual([
      [1, 197, 100, 1, 60, 90, 40, "V", [[5, 2]], [[200, 40, 300, 0]], 12],
      [2, 197, 101, 1, 70, 95, 0, "?", [[5, 1]], [], 0, "Blue Robe", "Blue Robe"],
      [-7, 333, 0, 1, 20, 40, 10, "?", [[5, 3]], [[201, 10, 0, 0]], 0, "Enchant Hat - Cheer", "Enchantement de chapeau"],
    ]);
    expect([report.noSkill, report.cooldown]).toEqual([1, 1]);
    // A lowered reagent count replaces the old one; a table that already has the new one is left as it is, and said so.
    const lowered = levelRows({ ...input, hotfixes: "# note\nEnchant Hat - Cheer: 5 3>1 (Cloth)" });
    expect(lowered.rows[2]![8]).toEqual([[5, 1]]);
    expect(lowered.report.oldHotfixes).toEqual([]);
    const done = levelRows({ ...input, hotfixes: "Enchant Hat - Cheer: 5 4>3 (Cloth)\nEnchant Shoe - Speed: 5 2>1 (Cloth)" });
    expect(done.rows).toEqual(rows);
    expect(done.report.oldHotfixes).toHaveLength(2);
    expect(() => parseHotfixes("Enchant Hat - Cheer: Cloth 3 to 1")).toThrow(/line 1/);
  });

  it("ships the enchants with the counts of the December 8 hotfix", () => {
    const wanted = parseHotfixes(readFileSync(new URL("../collector/enchant-hotfixes.txt", import.meta.url), "utf8"));
    expect(wanted).toHaveLength(10);
    for (const { name, changes } of wanted) {
      const enchant = shipped.filter((r) => r.item === 0 && r.name?.en === name);
      expect(enchant, name).toHaveLength(1);
      for (const [item, , now] of changes) expect(enchant[0]!.reagents.find((x) => x.id === item)?.qty, `${name} ${item}`).toBe(now);
    }
  });
});

describe("the view's texts and settings", () => {
  it("every language has every text with its placeholders", () => {
    const holes = (s: string) => (s.match(/\{\w+\}/g) ?? []).sort().join(",");
    for (const lang of LANGS) {
      for (const [key, text] of Object.entries(LEVEL_TEXTS.en)) {
        const mine = LEVEL_TEXTS[lang][key as keyof typeof LEVEL_TEXTS.en];
        expect(mine, `${lang}.${key}`).toBeTruthy();
        expect(holes(mine), `${lang}.${key}`).toBe(holes(text));
      }
    }
    expect(lt("fr", "gap", { from: 45, to: 50 })).toContain("de 45 à 50");
  });

  it("keeps a typed skill in range and starts at 1 to 300", () => {
    expect([skillInput("500", 1, 7), skillInput("0", 1, 7), skillInput("", 1, 7), skillInput("abc", 1, 7), skillInput("42.9", 1, 7)]).toEqual([300, 1, 7, 7, 42]);
    expect(loadLevelSettings()).toMatchObject({ profession: 171, choice: "cheapest", prices: "now", make: true, resale: false, by: {} });
    expect([NO_CHOICES.from, NO_CHOICES.to]).toEqual([1, 300]);
  });
});
