/**
 * After collect: fill and correct the catalog (items.json) and the tooltips (tip/*.json) from WoW Forever's own item
 * tables (state/game-items.json, written once a day by collector/game-items.ts; collector/game-tables.ts says why).
 *
 *   node collector/game-apply.ts <dataDir> [--game <path to game-items.json>] [--catalog-only]
 *
 * - An item seen on the auction house (or in a recipe) that Blizzard's API does not know gets its catalog row and
 *   tooltip from the tables (Forever's new items: 319 of 7,949 listed items on 17 Dec 2026).
 * - Rows that only had a name (class -1, no icon) are completed.
 * - Names, quality, class, vendor prices, required level, armour, stats, melee damage and changed effect texts follow
 *   the game where Blizzard's API lags it (`correctCatalogRow`, `correctTip`).
 * Writes only the files that change. Without game-items.json (first run, GitHub Actions failover) it does nothing.
 * `--catalog-only` (other regions' folders, which keep no tooltips) touches items.json only.
 */
import { existsSync, readdirSync, readFileSync, renameSync, writeFileSync } from "node:fs";
import { join, resolve } from "node:path";
import { fileURLToPath } from "node:url";
import { correctCatalogRow, correctTip, gameCatalogRow, gameTipEntry, type GameItems } from "./game-tables.ts";
import { TIP_SHARDS, TIP_VERSION, type TipShard } from "./tooltips.ts";

type CatalogRow = [string, string, number, number, number, string];

export interface ApplyResult {
  added: number;
  completed: number;
  corrected: number;
  tipsAdded: number;
  tipsCorrected: number;
  catalogChanged: boolean;
  shardsChanged: Set<number>;
}

/**
 * Applies the game tables to a catalog and its tooltip shards in place. `wanted`: item ids that should be in the
 * catalog (seen on the auction house or in a recipe) even when Blizzard's API never named them.
 */
export function applyGameItems(catalog: Record<string, CatalogRow>, tips: TipShard[] | null, game: GameItems, wanted: Iterable<number>): ApplyResult {
  const r: ApplyResult = { added: 0, completed: 0, corrected: 0, tipsAdded: 0, tipsCorrected: 0, catalogChanged: false, shardsChanged: new Set() };
  const subs = game.subclasses ?? {};
  for (const id of wanted) {
    const g = game.items[id];
    if (!catalog[id] && g) {
      catalog[id] = gameCatalogRow(g);
      r.added++;
      r.catalogChanged = true;
    }
  }
  for (const [id, row] of Object.entries(catalog)) {
    const g = game.items[id];
    if (!g) continue;
    const nameOnly = row[3] === -1 || !row[5];
    const next = correctCatalogRow(row, g);
    if (next !== row) {
      catalog[id] = next;
      r.catalogChanged = true;
      if (nameOnly) r.completed++;
      else r.corrected++;
    }
    if (!tips) continue;
    const shard = tips[Number(id) % TIP_SHARDS]!;
    const tip = shard.items[id];
    if (!tip || tip.g || !tip.en.length) {
      // No tooltip, an empty one (Blizzard had nothing), or one built from the tables before: (re)build it from today's
      // tables. An item whose game record gives no lines either (junk, plain trade goods) keeps Blizzard's empty one.
      const built = { ...gameTipEntry(g, subs), g: 1 as const };
      if (built.en.length || !tip) {
        if (JSON.stringify(built) !== JSON.stringify(tip)) {
          shard.items[id] = built;
          r.shardsChanged.add(Number(id) % TIP_SHARDS);
          if (!tip) r.tipsAdded++;
        }
        continue;
      }
    }
    const fixed = correctTip(tip, g, subs);
    if (fixed !== tip) {
      shard.items[id] = fixed;
      r.shardsChanged.add(Number(id) % TIP_SHARDS);
      r.tipsCorrected++;
    }
  }
  return r;
}

/** Item ids listed on the auction house now (latest/*.json) and every recipe's crafted item and reagents. */
function wantedIds(dataDir: string): Set<number> {
  const ids = new Set<number>();
  const latest = join(dataDir, "latest");
  if (existsSync(latest)) {
    for (const f of readdirSafe(latest)) {
      if (!f.endsWith(".json")) continue;
      try {
        for (const id of Object.keys((JSON.parse(readFileSync(join(latest, f), "utf8")) as { items?: object }).items ?? {})) ids.add(Number(id));
      } catch {
        // A half-written house file is the next run's to read.
      }
    }
  }
  const recipeFile = new URL("../src/data/recipes.json", import.meta.url);
  if (existsSync(recipeFile)) {
    const book = JSON.parse(readFileSync(recipeFile, "utf8")) as { recipes: [number, number, number, number, number, [number, number][]][] };
    for (const rec of book.recipes) {
      ids.add(rec[2]);
      for (const [id] of rec[5]) ids.add(id);
    }
  }
  return ids;
}

function readdirSafe(dir: string): string[] {
  try {
    return readdirSync(dir);
  } catch {
    return [];
  }
}

function writeJson(path: string, value: unknown): void {
  writeFileSync(`${path}.tmp`, JSON.stringify(value));
  renameSync(`${path}.tmp`, path);
}

function main(): void {
  const dataDir = process.argv[2];
  if (!dataDir) {
    console.error("usage: node collector/game-apply.ts <dataDir> [--game <game-items.json>] [--catalog-only]");
    process.exit(2);
  }
  const gi = process.argv.indexOf("--game");
  const gamePath = gi > 0 ? process.argv[gi + 1]! : join(dataDir, "state", "game-items.json");
  const catalogOnly = process.argv.includes("--catalog-only");
  const log = (msg: string) => console.log(`[game-apply] ${msg}`);
  if (!existsSync(gamePath)) {
    log(`no ${gamePath} yet: nothing to do`);
    return;
  }
  const started = Date.now();
  const game = JSON.parse(readFileSync(gamePath, "utf8")) as GameItems;
  const catalogPath = join(dataDir, "items.json");
  const catalog = existsSync(catalogPath) ? (JSON.parse(readFileSync(catalogPath, "utf8")) as Record<string, CatalogRow>) : {};
  let tips: TipShard[] | null = null;
  if (!catalogOnly) {
    tips = Array.from({ length: TIP_SHARDS }, (_, k) => {
      const p = join(dataDir, "tip", `${k}.json`);
      const shard = existsSync(p) ? (JSON.parse(readFileSync(p, "utf8")) as TipShard) : null;
      return shard && shard.v === TIP_VERSION ? shard : { v: TIP_VERSION, items: {} };
    });
  }
  const r = applyGameItems(catalog, tips, game, wantedIds(dataDir));
  if (r.catalogChanged) writeJson(catalogPath, catalog);
  for (const k of r.shardsChanged) writeJson(join(dataDir, "tip", `${k}.json`), tips![k]);
  log(
    `build ${game.build}: catalog +${r.added} new, ${r.completed} completed, ${r.corrected} corrected; tooltips +${r.tipsAdded} new, ` +
      `${r.tipsCorrected} corrected (${r.shardsChanged.size} shards) in ${Date.now() - started} ms`,
  );
}

if (process.argv[1] && fileURLToPath(import.meta.url) === resolve(process.argv[1])) main();
