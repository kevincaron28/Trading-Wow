/**
 * Level up calculator (26 Dec 2026, ROADMAP item 51): the cheapest crafts to raise a profession from one skill to another
 * at one house's prices, the recipes to buy on the way, two backup crafts per step and one shopping list.
 *
 * The method is the GoldCandle addon's (Learning.lua `ns.levelRoute`, Crafting.lua `ns.skillChance`): at every skill point,
 * the craft with the lowest expected cost for that point, a recipe's price spread over the points it can still give.
 * How many crafts a point takes is an estimate: always one while the recipe is orange, then a chance that falls from its
 * yellow skill to nothing at its grey skill. A material or a recipe without a price is never given one: the craft is left
 * out and counted, so the screen can say so. Data: src/data/leveling.json (collector/build-leveling.ts).
 */
import { RECIPE_MERCHANTS } from "../data/recipeMerchants.ts";
import { reagentUnit } from "./crafting.ts";

export type LearnHow = "A" | "T" | "X" | "V" | "F" | "Q" | "?";
/** Same rows as collector/build-leveling.ts writes. */
export type LevelRow = [number, number, number, number, number, number, number, LearnHow, [number, number][], [number, number, number, number][], number, string?, string?];
export interface LevelFile { built: string; recipes: LevelRow[] }

/** A recipe item, such as "Pattern: Azure Silk Gloves". */
export interface TeachItem {
  item: number;
  /** Skill it asks for. */
  skill: number;
  /** Merchant price in copper, 0 when no merchant is known to sell it. */
  merchant: number;
  /** Binds when picked up: never on the auction house. */
  binds: boolean;
  /** Only for one specialization (goblin engineers, tribal leatherworkers...). */
  specialization: boolean;
}

export interface LevelRecipe {
  id: number;
  profession: number;
  /** Crafted item, 0 for an enchant. */
  item: number;
  makes: number;
  yellow: number;
  grey: number;
  /** Skill needed to learn it from a trainer (or the lowest a recipe item asks for); 0 when not known. */
  learn: number;
  how: LearnHow;
  reagents: { id: number; qty: number }[];
  teach: TeachItem[];
  /** What a merchant pays for one crafted item. */
  sells: number;
  /** English and French names, for enchants and items the catalog may not have. */
  name?: { en: string; fr: string };
}

export function parseLeveling(file: LevelFile): LevelRecipe[] {
  return file.recipes.map(([id, profession, item, makes, yellow, grey, learn, how, reagents, teach, sells, en, fr]) => ({
    id, profession, item, makes, yellow, grey, learn, how, sells,
    reagents: reagents.map(([r, qty]) => ({ id: r, qty })),
    teach: teach.map(([t, skill, merchant, flags]) => ({ item: t, skill, merchant, binds: (flags & 1) !== 0, specialization: (flags & 2) !== 0 })),
    ...(en ? { name: { en, fr: fr ?? en } } : {}),
  }));
}

/** Professions raised with crafts alone. Mining's smelting gives points up to 140 and from 155 to 185 (see gathering.ts). */
export const LEVEL_PROFESSIONS = [171, 164, 185, 333, 202, 129, 165, 197] as const;
export const MINING = 186;
export const MAX_SKILL = 300;

/** How the next rank is learned: from a trainer, from a book a merchant sells, or as a quest's reward. */
export interface Rank {
  /** The skill the rank before stops at. */
  cap: number;
  /** Skill and character level it asks for; level 0 when no source names one. */
  skill: number;
  level: number;
  /** Copper, before any reputation discount; a quest costs nothing. */
  cost: number;
  /** The book, its English name's quest, and who has it: [name, zone, side]. */
  book?: number;
  quest?: string;
  who?: readonly (readonly [string, string, ("alliance" | "horde")?])[];
}

/**
 * Ranks and prices from Icy Veins' and wow-professions.com's WoW Forever guides, 26 Dec 2026. Gathering trainers ask the same
 * (27 Dec 2026): raiddex.com lists Expert and Artisan for all nine primary professions, before any reputation discount, and
 * overgear.com and wow-boost.com all three. In the game gitm.gg paid 45 silver for Expert Skinning and saw Artisan at 4 gold
 * 50: a tenth less, as a reputation discount would make it.
 */
export const RANKS: readonly Rank[] = [
  { cap: 75, skill: 50, level: 10, cost: 500 },
  { cap: 150, skill: 125, level: 20, cost: 5_000 },
  { cap: 225, skill: 200, level: 35, cost: 50_000 },
];
/** Gathering asks for lower character levels (Icy Veins' overview). */
const GATHER_RANKS: readonly Rank[] = [
  { cap: 75, skill: 50, level: 0, cost: 500 },
  { cap: 150, skill: 125, level: 10, cost: 5_000 },
  { cap: 225, skill: 200, level: 25, cost: 50_000 },
];
/**
 * Cooking, First Aid and Fishing: a trainer, then a book, then a quest (Warcraft Wiki's Forever pages). The books' price and
 * the skill and level they ask for are the game's own (the items' tooltips). The trainer's 5 silver: rankedboost.com for Cooking
 * and First Aid, space4games.com and howtovideogame.com for Fishing, which also asks for level 10.
 */
const secondary = (book: number, trainerLevel: number, level: number, sellers: NonNullable<Rank["who"]>, quest: string, givers: NonNullable<Rank["who"]>): readonly Rank[] => [
  { cap: 75, skill: 50, level: trainerLevel, cost: 500 },
  { cap: 150, skill: 125, level, cost: 10_000, book, who: sellers },
  { cap: 225, skill: 225, level: 35, cost: 0, quest, who: givers },
];
const OTHER_RANKS: Readonly<Record<number, readonly Rank[]>> = {
  182: GATHER_RANKS, 186: GATHER_RANKS, 393: GATHER_RANKS,
  185: secondary(16072, 0, 0, [["Shandrina", "Ashenvale", "alliance"], ["Wulan", "Desolace", "horde"]], "Clamlette Surprise", [["Dirge Quikcleave", "Tanaris"]]),
  129: secondary(16084, 0, 0, [["Deneb Walker", "Arathi Highlands", "alliance"], ["Balai Lok'Wein", "Dustwallow Marsh", "horde"]], "Triage", [["Doctor Gustaf VanHowzen", "Dustwallow Marsh", "alliance"], ["Doctor Gregory Victor", "Arathi Highlands", "horde"]]),
  356: secondary(16083, 10, 20, [["Old Man Heming", "Stranglethorn Vale"]], "Nat Pagle, Angler Extreme", [["Nat Pagle", "Dustwallow Marsh"]]),
};
export const ranksOf = (profession: number): readonly Rank[] => OTHER_RANKS[profession] ?? RANKS;

/** The ranks to train between two skills. */
export const trainStops = (profession: number, from: number, to: number): Rank[] => ranksOf(profession).filter((r) => from <= r.cap && r.cap < to);

/** Chance that a craft gives a point at `skill`: 1 below yellow, then down to 0 at grey (the addon's `ns.skillChance`). */
export function skillChance(r: Pick<LevelRecipe, "yellow" | "grey">, skill: number): number {
  if (skill >= r.grey) return 0;
  if (skill < r.yellow) return 1;
  return Math.max(0.05, (r.grey - skill) / Math.max(1, r.grey - r.yellow));
}

/** The color the game shows a recipe in at `skill`, for the same skills as the addon. */
export function skillColor(r: Pick<LevelRecipe, "yellow" | "grey">, skill: number): "orange" | "yellow" | "green" | "grey" {
  if (skill >= r.grey) return "grey";
  if (skill < r.yellow) return "orange";
  return skill < Math.floor((r.yellow + r.grey) / 2) ? "yellow" : "green";
}

/** Where recipes may be bought: a merchant, the auction house, or whichever is cheaper. */
export type RecipeChoice = "cheapest" | "merchant" | "ah";

export interface RecipeBuy {
  /** learned: with the profession; trainer: price not known; known: the player has it. */
  from: "learned" | "trainer" | "known" | "merchant" | "ah";
  /** Copper; 0 for learned and known, null for a trainer (not counted in the totals). */
  price: number | null;
  /** Recipe item, for merchant and auction house. */
  item?: number;
  /** Skill to learn it. */
  skill: number;
}

/** Why a recipe is not in a route. */
export type LeftOut = "noPrice" | "noRecipe" | "skipped";

/** Where the player gets a recipe under their choice, or null when there is no known way at a known price. */
export function recipeBuy(r: LevelRecipe, choice: RecipeChoice, known: boolean, price: (id: number) => number | null | undefined, side?: LevelOptions["side"]): RecipeBuy | null {
  if (known) return { from: "known", price: 0, skill: 0 };
  if (r.how === "A") return { from: "learned", price: 0, skill: 1 };
  if (r.how === "T") return { from: "trainer", price: null, skill: r.learn };
  let best: RecipeBuy | null = null;
  for (const t of r.teach) {
    if (t.specialization) continue;
    const only = RECIPE_MERCHANTS[t.item]?.only;
    if (choice !== "ah" && t.merchant > 0 && !(side && only && only !== side) && (!best || t.merchant < best.price!)) best = { from: "merchant", price: t.merchant, item: t.item, skill: t.skill };
    const ah = choice === "merchant" || t.binds ? null : price(t.item);
    if (ah != null && ah > 0 && (!best || ah < best.price!)) best = { from: "ah", price: ah, item: t.item, skill: t.skill };
  }
  return best;
}

export interface LevelOptions {
  profession: number;
  from: number;
  to: number;
  choice: RecipeChoice;
  /** Auction price of an item in the house, null when not listed. */
  price: (id: number) => number | null | undefined;
  /** Merchant price per unit of trade supplies. */
  vendor: ReadonlyMap<number, number>;
  /** The player's faction, for merchants that serve one faction only. */
  side?: "alliance" | "horde";
  /** Recipes the player already has. */
  known?: ReadonlySet<number>;
  /** Recipes the player can't or won't use. */
  skip?: ReadonlySet<number>;
  /** A recipe's own source, when it differs from `choice`. */
  choiceFor?: ReadonlyMap<number, RecipeChoice>;
  /** Make bolts, leather and other materials with the profession's own trainer recipes when that is cheaper. */
  make?: boolean;
  /** Rank crafts at their materials less what a merchant pays for the result (what the addon does). */
  resale?: boolean;
  /** false: the addon's point-by-point route, without the tidying described at planLevels. */
  tidy?: boolean;
  /** Backup crafts the player swapped in: use `recipe` from skill `from` until `to`. */
  pins?: readonly { from: number; to: number; recipe: number }[];
}

/** One material of a craft: bought at a merchant or the house, or made with a recipe of the same profession. */
export interface LevelMaterial {
  id: number;
  qty: number;
  unit: number;
  from: "merchant" | "ah" | "make";
  /** For `make`: the recipe that makes it, and its own materials. */
  via?: LevelRecipe;
  parts?: LevelMaterial[];
}

interface Candidate {
  recipe: LevelRecipe;
  buy: RecipeBuy;
  /** Materials of one craft, and from which skill on: a bolt can be made only once its recipe is learned. */
  mats: { from: number; list: LevelMaterial[]; cost: number }[];
}

export interface LevelBackup {
  recipe: LevelRecipe;
  buy: RecipeBuy;
  /** Skills it can stand in for (the whole step, or as far as it gives points). */
  from: number;
  to: number;
  crafts: number;
  /** Copper more than the step's craft over the same points, recipe included; can be a little below 0. */
  extra: number;
}

export interface LevelStep {
  recipe: LevelRecipe;
  from: number;
  to: number;
  /** Expected crafts, rounded up. */
  crafts: number;
  materials: LevelMaterial[];
  /** Materials of one craft, copper. */
  perCraft: number;
  /** What the step costs in materials, less what earlier steps already made for it. */
  cost: number;
  /** Set on the first step that uses a recipe the player must get. */
  buy: RecipeBuy | null;
  color: ReturnType<typeof skillColor>;
  backups: LevelBackup[];
}

/** Skill points no usable craft gives. */
export interface LevelGap { from: number; to: number }

export interface LevelPlan {
  steps: LevelStep[];
  /** Where the next rank is due. */
  stops: Rank[];
  gaps: LevelGap[];
  materials: number;
  recipes: number;
  training: number;
  /** What the player spends: materials, recipes and training (trainer recipes not counted). */
  total: number;
  /** What a merchant pays for the crafts that no later step uses. */
  back: number;
  /** Those crafts: item, how many, and what a merchant pays for one. */
  leftovers: { item: number; units: number; sells: number }[];
  crafts: number;
  /** Points the route gives, and points asked for. */
  points: number;
  wanted: number;
  /** Trainer recipes in the route, whose price is not counted. */
  trainerRecipes: number;
  /** Recipes that could give points in this range but are left out, and why. */
  leftOut: { recipe: LevelRecipe; why: LeftOut }[];
}

/** Materials of one craft at known prices, or null when one has no price. */
function materialsOf(r: LevelRecipe, o: LevelOptions, makers: ReadonlyMap<number, LevelRecipe>): Candidate["mats"] | null {
  const plain: LevelMaterial[] = [];
  const made: { skill: number; at: number; mat: LevelMaterial }[] = [];
  let priced = true;
  for (const [i, { id, qty }] of r.reagents.entries()) {
    const { unit, source } = reagentUnit(id, o.price(id), o.vendor);
    plain.push({ id, qty, unit: unit ?? 0, from: source === "vendor" ? "merchant" : "ah" });
    const via = makers.get(id);
    if (via && via !== r) {
      const parts: LevelMaterial[] = [];
      for (const m of via.reagents) {
        const p = reagentUnit(m.id, o.price(m.id), o.vendor);
        if (p.unit != null) parts.push({ id: m.id, qty: m.qty, unit: p.unit, from: p.source === "vendor" ? "merchant" : "ah" });
      }
      const cost = parts.reduce((n, m) => n + m.unit * m.qty, 0) / via.makes;
      if (parts.length === via.reagents.length && cost < (unit ?? Infinity)) made.push({ skill: Math.max(1, via.learn), at: i, mat: { id, qty, unit: cost, from: "make", via, parts } });
    }
    if (unit == null) {
      if (!made.some((m) => m.at === i)) return null;
      priced = false;
    }
  }
  const total = (list: LevelMaterial[]) => list.reduce((n, m) => n + m.unit * m.qty, 0);
  const out: Candidate["mats"] = priced ? [{ from: 0, list: plain, cost: total(plain) }] : [];
  const unpriced = plain.map((m, i) => (m.unit > 0 ? -1 : i)).filter((i) => i >= 0);
  for (const skill of [...new Set(made.map((m) => m.skill))].sort((a, b) => a - b)) {
    const usable = made.filter((m) => m.skill <= skill);
    if (unpriced.some((i) => !usable.some((m) => m.at === i))) continue;
    const list = plain.map((m, i) => usable.find((x) => x.at === i)?.mat ?? m);
    out.push({ from: skill, list, cost: total(list) });
  }
  return out.length ? out : null;
}

/** The recipes of a profession that can give a point between two skills, and why the others can't be used. */
function levelCandidates(recipes: readonly LevelRecipe[], o: LevelOptions): { candidates: Candidate[]; leftOut: LevelPlan["leftOut"] } {
  const candidates: Candidate[] = [];
  const leftOut: LevelPlan["leftOut"] = [];
  const makers = new Map<number, LevelRecipe>();
  if (o.make) {
    for (const r of recipes) {
      if (r.profession !== o.profession || !r.item || o.skip?.has(r.id)) continue;
      if (r.how === "A" || r.how === "T" || o.known?.has(r.id)) makers.set(r.item, r);
    }
  }
  for (const recipe of recipes) {
    if (recipe.profession !== o.profession || recipe.grey <= o.from || Math.max(recipe.learn, 1) >= o.to) continue;
    if (o.skip?.has(recipe.id)) { leftOut.push({ recipe, why: "skipped" }); continue; }
    const buy = recipeBuy(recipe, o.choiceFor?.get(recipe.id) ?? o.choice, o.known?.has(recipe.id) ?? false, o.price, o.side);
    if (!buy) { leftOut.push({ recipe, why: "noRecipe" }); continue; }
    const mats = materialsOf(recipe, o, makers);
    if (!mats) { leftOut.push({ recipe, why: "noPrice" }); continue; }
    candidates.push({ recipe, buy, mats });
  }
  return { candidates, leftOut };
}

/** Whole crafts from an expected number (the addon's rounding: 12.01 is 12). */
const wholeCrafts = (n: number): number => Math.ceil(n - 0.01);

interface Run { c: Candidate; mats: Candidate["mats"][number]; from: number; to: number; expected: number; buy: RecipeBuy | null }
interface Route { runs: Run[]; gaps: LevelGap[]; missing: number; score: number }

/**
 * The cheapest route. `tidy: false` is the addon's own method, point by point. The default then drops recipes that the
 * point-by-point choice picked for a few points only: always when the route gets cheaper without them (a recipe bought for
 * two points), and when it costs next to nothing more (each at most 0.2% of the route, 1% in all), because every extra
 * recipe is one more thing to learn at a price a trainer keeps to itself.
 */
export function planLevels(recipes: readonly LevelRecipe[], options: LevelOptions): LevelPlan {
  const from = Math.max(1, Math.min(MAX_SKILL, Math.floor(options.from)));
  const to = Math.max(from, Math.min(MAX_SKILL, Math.floor(options.to)));
  const o = { ...options, from, to };
  const { candidates, leftOut } = levelCandidates(recipes, o);
  const byId = new Map(candidates.map((c) => [c.recipe.id, c]));
  const points = to - from;
  // Per candidate and skill: chance of a point, materials row in use and cost of the point.
  const chance = candidates.map((c) => Float64Array.from({ length: points }, (_, i) => (c.buy.skill <= from + i ? skillChance(c.recipe, from + i) : 0)));
  const matsAt = candidates.map((c) => Array.from({ length: points }, (_, i) => c.mats.filter((m) => m.from <= from + i).pop() ?? null));
  const pointCost = candidates.map((c, k) => Float64Array.from({ length: points }, (_, i) => {
    const m = matsAt[k]![i];
    if (!m || !(chance[k]![i]! > 0)) return Infinity;
    return (o.resale ? Math.max(0, m.cost - c.recipe.sells * c.recipe.makes) : m.cost) / chance[k]![i]!;
  }));
  const index = new Map(candidates.map((c, k) => [c, k]));

  const route = (without: ReadonlySet<number>): Route => {
    const owned = new Set<Candidate>();
    const runs: Run[] = [];
    const gaps: LevelGap[] = [];
    let score = 0;
    let missing = 0;
    for (let i = 0; i < points; i++) {
      const at = from + i;
      const pin = o.pins?.find((p) => p.from <= at && at < p.to);
      const pinned = pin ? byId.get(pin.recipe) : undefined;
      let best = pinned && pointCost[index.get(pinned)!]![i]! < Infinity ? index.get(pinned)! : -1;
      if (best < 0) {
        let bestScore = Infinity;
        for (let k = 0; k < candidates.length; k++) {
          let cost = pointCost[k]![i]!;
          if (cost >= bestScore) continue;
          const c = candidates[k]!;
          if (without.has(c.recipe.id)) continue;
          if (c.buy.price && !owned.has(c)) cost += c.buy.price / Math.max(1, Math.min(c.recipe.grey, to) - at);
          if (cost < bestScore) { best = k; bestScore = cost; }
        }
      }
      if (best < 0) {
        missing++;
        const last = gaps[gaps.length - 1];
        if (last && last.to === at) last.to = at + 1;
        else gaps.push({ from: at, to: at + 1 });
        continue;
      }
      const c = candidates[best]!;
      const mats = matsAt[best]![i]!;
      const buy = !owned.has(c) && c.buy.from !== "learned" && c.buy.from !== "known" ? c.buy : null;
      owned.add(c);
      score += pointCost[best]![i]! + (buy?.price ?? 0);
      const last = runs[runs.length - 1];
      if (last && last.c === c && last.mats === mats && last.to === at) { last.to = at + 1; last.expected += 1 / chance[best]![i]!; }
      else runs.push({ c, mats, from: at, to: at + 1, expected: 1 / chance[best]![i]!, buy });
    }
    return { runs, gaps, missing, score };
  };

  let best = route(new Set());
  if (o.tidy !== false) {
    const dropped = new Set<number>();
    const limit = best.score * 1.01;
    const pinned = new Set(o.pins?.map((p) => p.recipe));
    for (let round = 0; round < 40; round++) {
      let next: { route: Route; id: number } | null = null;
      for (const id of new Set(best.runs.map((r) => r.c.recipe.id))) {
        if (pinned.has(id)) continue;
        const trial = route(new Set([...dropped, id]));
        if (trial.missing > best.missing || (next && trial.score >= next.route.score)) continue;
        const cheaper = trial.score < best.score - 0.5;
        const simpler = new Set(trial.runs.map((r) => r.c)).size < new Set(best.runs.map((r) => r.c)).size;
        if (cheaper || (simpler && trial.score <= best.score * 1.002 && trial.score <= limit)) next = { route: trial, id };
      }
      if (!next) break;
      dropped.add(next.id);
      best = next.route;
    }
  }

  const have = new Set(best.runs.map((r) => r.c));
  const steps = best.runs.map((run): LevelStep => ({
    recipe: run.c.recipe, from: run.from, to: run.to, crafts: wholeCrafts(run.expected), materials: run.mats.list, perCraft: Math.round(run.mats.cost), cost: 0, buy: run.buy,
    color: skillColor(run.c.recipe, run.from), backups: backups(run),
  }));
  const settled = settle(steps);
  settled.costs.forEach((cost, i) => { steps[i]!.cost = cost; });
  const stops = trainStops(o.profession, from, to);
  const materials = settled.costs.reduce((n, c) => n + c, 0);
  const bought = steps.reduce((n, s) => n + (s.buy?.price ?? 0), 0);
  const training = stops.reduce((n, s) => n + s.cost, 0);
  return {
    steps, stops, gaps: best.gaps, materials, recipes: bought, training,
    total: materials + bought + training,
    back: settled.back,
    leftovers: settled.leftovers,
    crafts: steps.reduce((n, s) => n + s.crafts, 0),
    points: points - best.missing,
    wanted: points,
    trainerRecipes: steps.filter((s) => s.buy?.from === "trainer").length,
    leftOut,
  };

  /** The two next cheapest crafts for a step, over as many of its points as they give from its start. */
  function backups(run: Run): LevelBackup[] {
    const mine = index.get(run.c)!;
    const out: { b: LevelBackup; perPoint: number }[] = [];
    for (let k = 0; k < candidates.length; k++) {
      if (k === mine) continue;
      const c = candidates[k]!;
      let extra = (have.has(c) ? 0 : c.buy.price ?? 0) - (run.buy?.price ?? 0);
      let expected = 0;
      let end = run.from;
      for (; end < run.to && pointCost[k]![end - from]! < Infinity; end++) {
        extra += pointCost[k]![end - from]! - pointCost[mine]![end - from]!;
        expected += 1 / chance[k]![end - from]!;
      }
      // Not worth offering for a sliver of a long step.
      if (end - run.from < Math.min(5, run.to - run.from)) continue;
      out.push({ b: { recipe: c.recipe, buy: c.buy, from: run.from, to: end, crafts: wholeCrafts(expected), extra: Math.round(extra) }, perPoint: extra / (end - run.from) });
    }
    return out.sort((a, b) => a.perPoint - b.perPoint || a.b.recipe.id - b.b.recipe.id).slice(0, 2).map((x) => x.b);
  }
}

// The shopping list ------------------------------------------------------------------------------------------------

export interface BuyRow {
  item: number;
  units: number;
  /** Copper per unit. */
  unit: number;
  from: "merchant" | "ah";
  /** A recipe item ("Pattern: ..."). */
  recipe: boolean;
}

/** Crafts of a step that fall below `until`. */
function craftsBefore(s: LevelStep, until: number): number {
  if (s.from >= until) return 0;
  if (s.to <= until) return s.crafts;
  let n = 0;
  for (let at = s.from; at < until; at++) n += 1 / skillChance(s.recipe, at);
  return Math.min(s.crafts, wholeCrafts(n));
}

/**
 * Walks the steps in order: what earlier steps made (bolts, leather, powder) is used up before anything is bought, and a
 * material the player makes is bought as its own materials. Gives each step's cost, what to buy, and what a merchant pays
 * for the crafts left over.
 */
function settle(steps: readonly LevelStep[], until = MAX_SKILL + 1): { costs: number[]; rows: BuyRow[]; back: number; leftovers: LevelPlan["leftovers"] } {
  const stock = new Map<number, { units: number; sells: number }>();
  const rows = new Map<number, BuyRow>();
  const costs: number[] = [];
  const buy = (item: number, units: number, unit: number, from: BuyRow["from"], recipe = false): number => {
    const row = rows.get(item);
    if (row) row.units += units;
    else rows.set(item, { item, units, unit, from, recipe });
    return units * unit;
  };
  for (const s of steps) {
    const crafts = craftsBefore(s, until);
    let cost = 0;
    for (const m of crafts ? s.materials : []) {
      let need = m.qty * crafts;
      const left = stock.get(m.id);
      if (left) {
        const used = Math.min(need, Math.floor(left.units));
        left.units -= used;
        need -= used;
      }
      if (need <= 0) continue;
      if (m.from !== "make") { cost += buy(m.id, need, m.unit, m.from); continue; }
      const times = Math.ceil(need / m.via!.makes);
      for (const x of m.parts!) cost += buy(x.id, x.qty * times, x.unit, x.from === "merchant" ? "merchant" : "ah");
    }
    costs.push(Math.round(cost));
    if (crafts && s.recipe.item) {
      const row = stock.get(s.recipe.item) ?? { units: 0, sells: s.recipe.sells };
      row.units += crafts * s.recipe.makes;
      stock.set(s.recipe.item, row);
    }
    if (crafts && s.buy?.item && s.buy.price) buy(s.buy.item, 1, s.buy.price, s.buy.from === "merchant" ? "merchant" : "ah", true);
  }
  const leftovers = [...stock].map(([item, x]) => ({ item, units: Math.floor(x.units), sells: x.sells })).filter((x) => x.units > 0);
  const back = leftovers.reduce((n, x) => n + x.units * x.sells, 0);
  return { costs, rows: [...rows.values()].sort((a, b) => b.units * b.unit - a.units * a.unit || a.item - b.item), back, leftovers };
}

/** Everything to buy for the route, or only for the skills before a training stop; one row per item, dearest first. */
export function shoppingList(plan: Pick<LevelPlan, "steps">, until?: number): BuyRow[] {
  return settle(plan.steps, until).rows;
}

/**
 * What the crafts nobody needs could bring on the auction house after its cut: at most one day of the item's own sales
 * each, because a house won't take hundreds of the same levelling craft; the rest goes to a merchant. An item with no
 * price, no counted sales, or worth more to a merchant is counted at the merchant's price.
 */
export function houseBack(leftovers: LevelPlan["leftovers"], quote: (id: number) => { price: number; perDay: number } | null, cut: number): number {
  let sum = 0;
  for (const { item, units, sells } of leftovers) {
    const q = quote(item);
    const each = q ? q.price * (1 - cut) : 0;
    const n = each > sells ? Math.min(units, Math.floor(q!.perDay)) : 0;
    sum += n * each + (units - n) * sells;
  }
  return Math.round(sum);
}

/**
 * What the same list cost on each of the last days: every auction house row at its price that day (its last known price,
 * at most three days old), merchant goods at the merchant's price. Days where a row has no price are left out, so a day's
 * total is never a partial one. Times are the days' starts, oldest first.
 */
export function listByDay(rows: readonly BuyRow[], daily: ReadonlyMap<number, readonly { time: number; close: number }[]>, days: readonly number[]): { time: number; total: number }[] {
  const out: { time: number; total: number }[] = [];
  for (const time of days) {
    let total = 0;
    let whole = true;
    for (const r of rows) {
      if (r.from === "merchant") { total += r.units * r.unit; continue; }
      let close = 0;
      for (const c of daily.get(r.item) ?? []) if (c.time <= time && time - c.time <= 3 * 86_400) close = c.close;
      if (!(close > 0)) { whole = false; break; }
      total += r.units * close;
    }
    if (whole) out.push({ time, total: Math.round(total) });
  }
  return out;
}

/** Limits of the addon's list line (docs/GOLDCANDLE_LIST_FORMAT.md in the Guilded repository). */
export const LIST_MAX_ITEMS = 200;
export const LIST_MAX_UNITS = 10_000;
export const LIST_MAX_NAME = 40;
/** The most to pay per unit in the copied list, over today's price: the addon's own "Buy at the house" margin. */
export const LIST_MARGIN = 0.1;

/**
 * The auction house part of a list as one line for the GoldCandle addon:
 * `GC1;<name>;<item id>x<units>@<most copper per unit>;...;#<items>`. Null when there is nothing to buy there.
 */
export function addonList(name: string, rows: readonly BuyRow[]): string | null {
  const ah = rows.filter((r) => r.from === "ah" && r.unit > 0 && r.units > 0).slice(0, LIST_MAX_ITEMS);
  if (!ah.length) return null;
  const title = [...name.replace(/[;|\r\n]+/g, " ").replace(/^[#\s]+/, "").trim()].slice(0, LIST_MAX_NAME).join("").trim() || "Level up";
  const parts = ah.map((r) => `${r.item}x${Math.min(LIST_MAX_UNITS, Math.ceil(r.units))}@${Math.ceil(r.unit * (1 + LIST_MARGIN) - 1e-6)}`);
  return `GC1;${title};${parts.join(";")};#${parts.length}`;
}
