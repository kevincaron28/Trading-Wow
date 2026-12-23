/**
 * Raid baskets' fire resistance lists (23 Dec 2026, ROADMAP F3), read from the game's own item texts, never typed in by
 * hand. Blizzard advises fire resistance for Onyxia's Lair (docs/WOW_FOREVER_CONTEXT.md), so its basket adds:
 *   - fire protection: consumables (item class 0) whose "Use:" line absorbs fire damage (Fire Protection Potions...);
 *   - fire resistance gear: armour (item class 4) with a "+N Fire Resistance" line of at least FIRE_GEAR_MIN.
 * Tooltips come from the published `tip/` shards (collector/tooltips.ts), names and classes from `items.json`.
 *
 * Run from the repo root with a copy of the data branch's items.json and tip/ folder:
 *   node collector/build-raids.ts <data dir>      (writes src/data/raids.ts)
 */
import { readdirSync, readFileSync, writeFileSync } from "node:fs";
import { join } from "node:path";

type TipLine = [string, string?, string?];
type Tips = Record<string, { en?: TipLine[] }>;
/** items.json row: [en, fr, quality, class, subclass, icon]. */
type CatalogRow = [string, string, number, number, number, string];

export const FIRE_GEAR_MIN = 10;

export interface RaidTables {
  built: string;
  /** Consumables that absorb fire damage, by item id. */
  fireProtection: number[];
  /** Armour with at least FIRE_GEAR_MIN fire resistance: [item id, fire resistance]. */
  fireGear: [number, number][];
}

const lines = (tips: Tips, id: string): string[] => (tips[id]?.en ?? []).map((l) => l[0]);

/** Consumables whose Use line absorbs fire damage, in id order. */
export function fireProtection(tips: Tips, catalog: Record<string, CatalogRow>): number[] {
  return Object.keys(tips)
    .filter((id) => catalog[id]?.[3] === 0 && lines(tips, id).some((l) => /^Use: Absorbs [\d,]+( to [\d,]+)? fire damage\b/i.test(l)))
    .map(Number)
    .sort((a, b) => a - b);
}

/** Armour with a "+N Fire Resistance" line of at least `min`, most resistance first, then by id. */
export function fireGear(tips: Tips, catalog: Record<string, CatalogRow>, min = FIRE_GEAR_MIN): [number, number][] {
  const out: [number, number][] = [];
  for (const id of Object.keys(tips)) {
    if (catalog[id]?.[3] !== 4) continue;
    const fr = lines(tips, id).map((l) => /^\+(\d+) Fire Resistance$/.exec(l)).find(Boolean);
    if (fr && Number(fr[1]) >= min) out.push([Number(id), Number(fr[1])]);
  }
  return out.sort((a, b) => b[1] - a[1] || a[0] - b[0]);
}

export function raidModule(t: RaidTables): string {
  return [
    "// Written by collector/build-raids.ts from the game's own item texts (tip/ and items.json on the data branch). Do not edit.",
    "",
    `export const RAID_TABLES = ${JSON.stringify(t)} as { built: string; fireProtection: number[]; fireGear: [number, number][] };`,
    "",
  ].join("\n");
}

if (import.meta.url === `file://${process.argv[1]}`) {
  const dir = process.argv[2];
  if (!dir) throw new Error("usage: node collector/build-raids.ts <data dir with items.json and tip/>");
  const catalog = JSON.parse(readFileSync(join(dir, "items.json"), "utf8")) as Record<string, CatalogRow>;
  const tips: Tips = {};
  for (const f of readdirSync(join(dir, "tip"))) if (f.endsWith(".json")) Object.assign(tips, (JSON.parse(readFileSync(join(dir, "tip", f), "utf8")) as { items: Tips }).items);
  const t: RaidTables = { built: new Date().toISOString().slice(0, 10), fireProtection: fireProtection(tips, catalog), fireGear: fireGear(tips, catalog) };
  writeFileSync("src/data/raids.ts", raidModule(t));
  console.log(`fire protection: ${t.fireProtection.map((id) => catalog[String(id)]?.[0]).join(", ")}`);
  console.log(`fire resistance gear (${t.fireGear.length}): ${t.fireGear.map(([id, fr]) => `${catalog[String(id)]?.[0]} +${fr}`).join(", ")}`);
}
