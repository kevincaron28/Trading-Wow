/**
 * Camp index list (23 Dec 2026, ROADMAP F7): which items are WoW Forever's camp objects and which Blueprint teaches each,
 * read from the game's own item texts, never typed in by hand.
 *
 * Rule: a camp object is an item whose tooltip says it is a camp feature ("All camping features share a cooldown",
 * "placement of up to N additional camp features", "Requires a Campfire nearby"); a Blueprint is an item whose "Use:"
 * line "Teaches you how to place ... at a campsite", and the item it makes is the tooltip's own last line (the created
 * item, Blizzard's API preview). Tooltips come from the published `tip/` shards (collector/tooltips.ts) and names from
 * `items.json`, both on the data branch; recipes from src/data/recipes.json.
 *
 * Run from the repo root with a copy of the data branch's items.json and tip/ folder:
 *   node collector/build-camp.ts <data dir>      (writes src/data/camp.ts)
 */
import { readdirSync, readFileSync, writeFileSync } from "node:fs";
import { join } from "node:path";

type TipLine = [string, string?, string?];
export interface TipFile { items: Record<string, { en?: TipLine[] }> }
/** items.json row: [en, fr, quality, class, subclass, icon]. */
export type CatalogRow = [string, string, number, number, number, string];

export interface CampFile {
  built: string;
  rule: string;
  /** Camp objects (the placeable items), by item id. */
  objects: number[];
  /** [Blueprint item id, the camp object it teaches]. */
  blueprints: [number, number][];
}

const CAMP_TEXT = /All camping features share a cooldown|additional camp features|Requires a Campfire nearby/i;
const BLUEPRINT_TEXT = /^Use: Teaches you how to place .+ at a campsite\.?$/i;

const text = (lines: TipLine[] | undefined): string => (lines ?? []).map((l) => l[0]).join("\n");

/** Item ids whose tooltip says they are camp features, in id order. Blueprints themselves are left out. */
export function campObjects(tips: Record<string, { en?: TipLine[] }>): number[] {
  return Object.entries(tips)
    .filter(([, tip]) => CAMP_TEXT.test(text(tip.en)) && !(tip.en ?? []).some((l) => BLUEPRINT_TEXT.test(l[0])))
    .map(([id]) => Number(id))
    .sort((a, b) => a - b);
}

/**
 * Blueprints and the camp object each teaches: the tooltip's created-item line (its last line, quality-coloured) names
 * the object; the name must match exactly one camp object in the catalog, else the Blueprint is left out.
 */
export function campBlueprints(tips: Record<string, { en?: TipLine[] }>, catalog: Record<string, CatalogRow>, objects: readonly number[]): [number, number][] {
  const byName = new Map<string, number[]>();
  for (const id of objects) {
    const name = catalog[String(id)]?.[0];
    if (name) byName.set(name, [...(byName.get(name) ?? []), id]);
  }
  const out: [number, number][] = [];
  for (const [id, tip] of Object.entries(tips)) {
    const lines = tip.en ?? [];
    if (!lines.some((l) => BLUEPRINT_TEXT.test(l[0]))) continue;
    const last = lines[lines.length - 1];
    if (!last || last[1] !== "q") continue;
    const match = byName.get(last[0]);
    if (match?.length === 1) out.push([Number(id), match[0]!]);
  }
  return out.sort((a, b) => a[0] - b[0]);
}

export function buildCamp(tips: Record<string, { en?: TipLine[] }>, catalog: Record<string, CatalogRow>, built: string): CampFile {
  const objects = campObjects(tips);
  return {
    built,
    rule: "tooltip says camp feature; Blueprint = 'Teaches you how to place ... at a campsite', object = its created-item line",
    objects,
    blueprints: campBlueprints(tips, catalog, objects),
  };
}

/** src/data/camp.ts as written by this script. */
export function campModule(camp: CampFile): string {
  return [
    "// Written by collector/build-camp.ts from the game's own item texts (tip/ and items.json on the data branch). Do not edit.",
    'import type { CampFile } from "../lib/camp.ts";',
    "",
    `export const CAMP: CampFile = ${JSON.stringify(camp)};`,
    "",
  ].join("\n");
}

if (import.meta.url === `file://${process.argv[1]}`) {
  const dir = process.argv[2];
  if (!dir) throw new Error("usage: node collector/build-camp.ts <data dir with items.json and tip/>");
  const catalog = JSON.parse(readFileSync(join(dir, "items.json"), "utf8")) as Record<string, CatalogRow>;
  const tips: TipFile["items"] = {};
  for (const f of readdirSync(join(dir, "tip"))) if (f.endsWith(".json")) Object.assign(tips, (JSON.parse(readFileSync(join(dir, "tip", f), "utf8")) as TipFile).items);
  const camp = buildCamp(tips, catalog, new Date().toISOString().slice(0, 10));
  writeFileSync("src/data/camp.ts", campModule(camp));
  console.log(`${camp.objects.length} camp objects, ${camp.blueprints.length} Blueprints:`);
  for (const id of camp.objects) {
    const bp = camp.blueprints.find(([, o]) => o === id);
    console.log(`  ${id} ${catalog[String(id)]?.[0] ?? "?"}${bp ? ` <- ${bp[0]} ${catalog[String(bp[0])]?.[0]}` : ""}`);
  }
}
