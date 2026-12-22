/**
 * Recipe table from WoW Forever's own tables (17 Dec 2026), hotfixes applied (wago.tools, product wowf): rewrites
 * src/data/recipes.json in the format collector/build-recipes.ts made from Blizzard's API.
 *
 *   node collector/build-recipes-wago.ts [--build 1.60.1.71427]
 *
 * Why: checked against the live game (an auction addon's record of 598 recipes Kevin's characters know, build 71427),
 * these tables had every reagent list right; the Blizzard-built table had 34 of them wrong (Forever lowered many
 * reagent counts) and lacked the recipes added since 20 Nov 2026. Recipe ids stay Blizzard's (SkillLineAbility ids),
 * profession ids are the skill lines. How many items a craft makes: kept from the current file for a known recipe
 * (the tables hold one number, Blizzard's API a range), else the tables' number. Vendor prices of the trade-supply
 * reagents come from ItemSparse's buy price. Run after a game patch, review `git diff src/data/recipes.json`, commit.
 *
 * Cooldowns (21 Dec 2026, Cooldown Crafts index): recipes whose spell has a cooldown in SpellCooldowns (the longer of
 * its own and its category's recovery time), written as `cooldowns: { recipeId: [seconds, group] }`. `group` is the
 * spell's SpellCategories category when the category carries the cooldown, so recipes that share one cooldown (such as
 * transmutes) can be told apart from those with their own; 0 when the cooldown is the spell's alone. The run prints
 * every cooldown recipe with its spell name for review.
 */
import { readFileSync, writeFileSync } from "node:fs";
import { downloadTable, latestBuild, parseCsv } from "./game-tables.ts";
import { VENDOR_REAGENTS_LIST } from "./vendor-reagents.ts";

/** Skill lines the app shows (src/lib/crafting.ts PROFESSIONS). */
const PROFESSIONS = new Set([171, 164, 185, 333, 202, 129, 356, 182, 165, 186, 393, 197]);
/** SpellEffect.Effect values that create an item. */
const MAKES_ITEM = new Set([24, 59, 157]);

type RecipeRow = [number, number, number, number, number, [number, number][]];

export interface RecipeTables {
  abilities: Record<string, string>[];
  effects: Record<string, string>[];
  reagents: Record<string, string>[];
  sparse: Record<string, string>[];
  /** SpellCooldowns and SpellCategories rows (optional: without them no recipe has a cooldown). */
  cooldowns?: Record<string, string>[];
  categories?: Record<string, string>[];
  /** SpellCategory rows: a category with charges (ChargeRecoveryTime) holds the cooldown of the spells in it. */
  categoryInfo?: Record<string, string>[];
}

/** Recipe id → [cooldown in seconds, shared cooldown group (0 = the recipe's own)]. */
export type RecipeCooldowns = Record<string, [number, number]>;

/** Cooldowns of the given recipes from SpellCooldowns / SpellCategories (base difficulty rows only). */
export function cooldownsFromTables(t: Pick<RecipeTables, "abilities" | "cooldowns" | "categories" | "categoryInfo">, recipeIds: ReadonlySet<number>): RecipeCooldowns {
  const base = (r: Record<string, string>) => Number(r.DifficultyID || 0) === 0;
  const cdOf = new Map((t.cooldowns ?? []).filter(base).map((r) => [r.SpellID!, r]));
  const catRow = new Map((t.categories ?? []).filter(base).map((r) => [r.SpellID!, r]));
  const chargeMs = new Map((t.categoryInfo ?? []).map((r) => [Number(r.ID), Number(r.ChargeRecoveryTime || 0)]));
  const out: RecipeCooldowns = {};
  for (const a of t.abilities) {
    const id = Number(a.ID);
    if (!recipeIds.has(id)) continue;
    const cd = cdOf.get(a.Spell!);
    const cats = catRow.get(a.Spell!);
    const category = Number(cats?.Category || 0);
    const chargeCategory = Number(cats?.ChargeCategory || 0);
    const own = Number(cd?.RecoveryTime || 0);
    const shared = Number(cd?.CategoryRecoveryTime || 0);
    const charge = chargeMs.get(chargeCategory) ?? 0;
    const ms = Math.max(own, shared, charge);
    // Global cooldowns and short casts are not crafting cooldowns: an hour at least.
    if (!(ms >= 3_600_000)) continue;
    const group = ms === own && own > shared && own > charge ? 0 : ms === charge && charge > shared ? chargeCategory : category;
    out[id] = [Math.round(ms / 1000), group];
  }
  return out;
}

/** The recipe rows and vendor prices from the tables; `current` keeps known recipes' crafted quantity ranges. */
export function recipesFromTables(t: RecipeTables, current: RecipeRow[]): { recipes: RecipeRow[]; vendor: Record<string, number> } {
  const known = new Map(current.map((r) => [r[0], r]));
  const madeBy = new Map<string, { item: number; count: number }>();
  for (const e of t.effects) {
    if (Number(e.DifficultyID || 0) !== 0 || !MAKES_ITEM.has(Number(e.Effect)) || !(Number(e.EffectItemType) > 0)) continue;
    if (!madeBy.has(e.SpellID!)) madeBy.set(e.SpellID!, { item: Number(e.EffectItemType), count: Math.max(1, Math.round(Number(e.EffectBasePointsF) || 1)) });
  }
  const reagentsOf = new Map(t.reagents.map((r) => [r.SpellID!, r]));
  const recipes: RecipeRow[] = [];
  for (const a of t.abilities) {
    const prof = Number(a.SkillLine);
    if (!PROFESSIONS.has(prof)) continue;
    const made = madeBy.get(a.Spell!);
    if (!made) continue;
    const r = reagentsOf.get(a.Spell!);
    const list: [number, number][] = [];
    for (let i = 0; i < 8; i++) {
      const id = Number(r?.[`Reagent_${i}`] || 0);
      const n = Number(r?.[`ReagentCount_${i}`] || 0);
      if (id > 0 && n > 0) list.push([id, n]);
    }
    if (!list.length) continue;
    const id = Number(a.ID);
    const old = known.get(id);
    const [min, max] = old && old[2] === made.item ? [old[3], old[4]] : [made.count, made.count];
    // Keep the old order of reagents when the set is the same (smaller diffs).
    if (old && old[5].length === list.length && old[5].every(([rid]) => list.some(([x]) => x === rid))) list.sort((x, y) => old[5].findIndex(([r2]) => r2 === x[0]) - old[5].findIndex(([r2]) => r2 === y[0]));
    recipes.push([id, prof, made.item, min, max, list]);
  }
  recipes.sort((a, b) => a[0] - b[0]);
  const reagentIds = new Set(recipes.flatMap((r) => r[5].map(([rid]) => rid)));
  const buy = new Map(t.sparse.map((r) => [Number(r.ID), Number(r.BuyPrice) / Math.max(1, Number(r.VendorStackCount) || 1)]));
  const vendor: Record<string, number> = {};
  for (const vid of [...new Set(VENDOR_REAGENTS_LIST)].sort((a, b) => a - b)) {
    const price = buy.get(vid);
    if (reagentIds.has(vid) && price && price > 0) vendor[vid] = Math.round(price);
  }
  return { recipes, vendor };
}

async function main(): Promise<void> {
  const i = process.argv.indexOf("--build");
  const build = i > 0 ? process.argv[i + 1]! : await latestBuild();
  const file = new URL("../src/data/recipes.json", import.meta.url);
  const current = JSON.parse(readFileSync(file, "utf8")) as { recipes: RecipeRow[]; vendor: Record<string, number> };
  const t: RecipeTables = {
    abilities: parseCsv(await downloadTable("SkillLineAbility", build), ["ID", "SkillLine", "Spell"]),
    effects: parseCsv(await downloadTable("SpellEffect", build), ["SpellID", "Effect", "EffectItemType", "EffectBasePointsF", "DifficultyID"], (r) => MAKES_ITEM.has(Number(r.Effect))),
    reagents: parseCsv(await downloadTable("SpellReagents", build)),
    sparse: parseCsv(await downloadTable("ItemSparse", build), ["ID", "BuyPrice", "VendorStackCount"]),
  };
  const craftSpells = new Set(t.abilities.filter((a) => PROFESSIONS.has(Number(a.SkillLine))).map((a) => a.Spell!));
  const cdText = await downloadTable("SpellCooldowns", build);
  const catText = await downloadTable("SpellCategories", build);
  for (const [name, text, cols] of [["SpellCooldowns", cdText, ["SpellID", "RecoveryTime", "CategoryRecoveryTime"]], ["SpellCategories", catText, ["SpellID", "Category"]]] as const) {
    const header = text.slice(0, text.indexOf("\n")).split(",");
    const lost = cols.filter((c) => !header.includes(c));
    if (lost.length) throw new Error(`${name}: no column ${lost.join(", ")} (columns: ${header.join(", ")})`);
  }
  t.cooldowns = parseCsv(cdText, ["SpellID", "DifficultyID", "RecoveryTime", "CategoryRecoveryTime"], (r) => craftSpells.has(r.SpellID!));
  t.categories = parseCsv(catText, ["SpellID", "DifficultyID", "Category", "ChargeCategory"], (r) => craftSpells.has(r.SpellID!));
  const used = new Set(t.categories.flatMap((r) => [r.Category, r.ChargeCategory]).filter((x) => x && x !== "0"));
  t.categoryInfo = parseCsv(await downloadTable("SpellCategory", build), ["ID", "ChargeRecoveryTime"], (r) => used.has(r.ID!));
  const { recipes, vendor } = recipesFromTables(t, current.recipes);
  const cooldowns = cooldownsFromTables(t, new Set(recipes.map((r) => r[0])));
  writeFileSync(file, JSON.stringify({ built: new Date().toISOString().slice(0, 10), namespace: `wago ${build} (hotfixes)`, recipes, vendor, cooldowns }) + "\n");
  const spellOf = new Map(t.abilities.map((a) => [Number(a.ID), a.Spell!]));
  const wanted = new Set(Object.keys(cooldowns).map((id) => spellOf.get(Number(id))!));
  const names = new Map(parseCsv(await downloadTable("SpellName", build), ["ID", "Name_lang"], (r) => wanted.has(r.ID!)).map((r) => [r.ID!, r.Name_lang!]));
  console.log(`${Object.keys(cooldowns).length} recipes with a cooldown (recipe, profession, crafted item, hours, shared group, spell name):`);
  for (const r of recipes) {
    const cd = cooldowns[r[0]];
    if (cd) console.log(`  ${r[0]}\t${r[1]}\t${r[2]}\t${(cd[0] / 3600).toFixed(1)} h\t${cd[1] || "-"}\t${names.get(spellOf.get(r[0])!) ?? "?"}`);
  }
  const before = new Map(current.recipes.map((r) => [r[0], JSON.stringify(r[5].slice().sort())]));
  const added = recipes.filter((r) => !before.has(r[0])).length;
  const changed = recipes.filter((r) => before.has(r[0]) && before.get(r[0]) !== JSON.stringify(r[5].slice().sort())).length;
  const gone = current.recipes.filter((r) => !recipes.some((x) => x[0] === r[0])).length;
  console.log(`build ${build}: ${recipes.length} recipes (${added} new, ${changed} with other reagents, ${gone} gone), ${Object.keys(vendor).length} vendor reagents priced`);
}

if (process.argv[1]?.endsWith("build-recipes-wago.ts")) await main();
