/**
 * Daily step: WoW Forever's item tables (wago.tools, hotfixes applied) to <data>/state/game-items.json, which
 * collector/collect.ts reads to fill and correct item names, icons and tooltips (collector/game-tables.ts says why).
 *
 *   node collector/game-items.ts <dataDir> [--force]
 *
 * Does nothing when the file is younger than GAME_ITEMS_MAX_AGE_H hours (default 20) and the game build has not changed,
 * so it costs one small request on most runs. Never a reason to stop the prices: on any failure the old file stays and
 * the step exits 0 with a log line. state/ is private (not published). Peak memory about 300 MB (tables are read one at
 * a time and cut to the columns used).
 */
import { existsSync, mkdirSync, readFileSync, renameSync, writeFileSync } from "node:fs";
import { join } from "node:path";
import { buildGameItems, downloadTable, latestBuild, parseCsv, subclassNames, type GameItems, type Tables } from "./game-tables.ts";

const dataDir = process.argv[2] ?? "";
if (!dataDir) {
  console.error("usage: node collector/game-items.ts <dataDir> [--force]");
  process.exit(2);
}
const force = process.argv.includes("--force");
const MAX_AGE_H = Number(process.env.GAME_ITEMS_MAX_AGE_H ?? 20);
const out = join(dataDir, "state", "game-items.json");
const log = (msg: string) => console.log(`[game-items] ${msg}`);

const SPARSE_COLUMNS = [
  "ID", "Display_lang", "Description_lang", "OverallQualityID", "ItemLevel", "RequiredLevel", "InventoryType", "Bonding", "SellPrice",
  "BuyPrice", "MaxCount", "ItemDelay", "DmgVariance", "Flags_0", "Flags_1", "RequiredSkill", "RequiredSkillRank",
  ...Array.from({ length: 10 }, (_, k) => [`StatModifier_bonusStat_${k}`, `StatPercentEditor_${k}`]).flat(),
];

async function main(): Promise<void> {
  const old = existsSync(out) ? (JSON.parse(readFileSync(out, "utf8")) as GameItems) : null;
  const build = await latestBuild();
  const ageH = old ? (Date.now() / 1000 - old.at) / 3600 : Infinity;
  if (!force && old && old.build === build && ageH < MAX_AGE_H) {
    log(`up to date (build ${build}, ${ageH.toFixed(1)} h old, ${Object.keys(old.items).length} items)`);
    return;
  }
  const started = Date.now();
  const get = async (name: string, locale = "", columns?: readonly string[], where?: (r: Record<string, string>) => boolean) =>
    parseCsv(await downloadTable(name, build, locale), columns, where);

  // Item effects first: only their spells are kept from the (large) spell tables.
  const itemXEffect = await get("ItemXItemEffect", "", ["ItemEffectID", "ItemID"]);
  const itemEffect = await get("ItemEffect", "", ["ID", "LegacySlotIndex", "TriggerType", "CoolDownMSec", "CategoryCoolDownMSec", "SpellID"]);
  const spellIds = new Set(itemEffect.map((e) => e.SpellID!));
  const spellEffect = await get("SpellEffect", "", ["SpellID", "EffectIndex", "DifficultyID", "EffectBasePointsF", "Variance", "EffectAuraPeriod"], (r) => spellIds.has(r.SpellID!));
  // Descriptions may name another spell's numbers ($12345s1): keep those spells' effects too.
  const spell = await get("Spell", "", ["ID", "Description_lang"], (r) => spellIds.has(r.ID!));
  const spellFr = await get("Spell", "frFR", ["ID", "Description_lang"], (r) => spellIds.has(r.ID!));
  const others = new Set<string>();
  for (const r of [...spell, ...spellFr]) for (const m of (r.Description_lang ?? "").matchAll(/\$(\d+)[smotd]/g)) if (!spellIds.has(m[1]!)) others.add(m[1]!);
  if (others.size) spellEffect.push(...(await get("SpellEffect", "", ["SpellID", "EffectIndex", "DifficultyID", "EffectBasePointsF", "Variance", "EffectAuraPeriod"], (r) => others.has(r.SpellID!))));
  const allSpells = new Set([...spellIds, ...others]);
  const spellMisc = await get("SpellMisc", "", ["SpellID", "DifficultyID", "DurationIndex"], (r) => allSpells.has(r.SpellID!));

  const tables: Tables = {
    sparse: await get("ItemSparse", "", SPARSE_COLUMNS),
    sparseFr: await get("ItemSparse", "frFR", ["ID", "Display_lang", "Description_lang"]),
    item: await get("Item", "", ["ID", "ClassID", "SubclassID", "IconFileDataID"]),
    modifiedAppearance: await get("ItemModifiedAppearance", "", ["ItemID", "ItemAppearanceModifierID", "ItemAppearanceID"]),
    appearance: await get("ItemAppearance", "", ["ID", "DefaultIconFileDataID"]),
    subclass: await get("ItemSubClass"),
    subclassFr: await get("ItemSubClass", "frFR"),
    rpp: await get("RandPropPoints"),
    armorQuality: await get("ItemArmorQuality"),
    armorTotal: await get("ItemArmorTotal"),
    armorShield: await get("ItemArmorShield"),
    armorLocation: await get("ArmorLocation"),
    dps: {
      OneHand: await get("ItemDamageOneHand"),
      TwoHand: await get("ItemDamageTwoHand"),
      OneHandCaster: await get("ItemDamageOneHandCaster"),
      TwoHandCaster: await get("ItemDamageTwoHandCaster"),
    },
    itemXEffect,
    itemEffect,
    spell,
    spellFr,
    spellEffect,
    spellMisc,
    spellDuration: await get("SpellDuration"),
  };
  const items = buildGameItems(tables);
  const file: GameItems = {
    v: 1,
    build,
    at: Math.floor(Date.now() / 1000),
    items,
    subclasses: subclassNames(tables.subclass, tables.subclassFr),
  };
  mkdirSync(join(dataDir, "state"), { recursive: true });
  writeFileSync(`${out}.tmp`, JSON.stringify(file));
  renameSync(`${out}.tmp`, out);
  const added = old ? Object.keys(items).filter((id) => !old.items[id]).length : 0;
  log(`build ${build}: ${Object.keys(items).length} items (${added} new since ${old?.build ?? "none"}) in ${Math.round((Date.now() - started) / 1000)} s, heap ${Math.round(process.memoryUsage().heapUsed / 1e6)} MB`);
}

main().catch((error) => {
  // The old file (if any) stays; the prices go on without fresh tables.
  log(`failed, keeping the previous tables: ${error instanceof Error ? error.message : error}`);
});
