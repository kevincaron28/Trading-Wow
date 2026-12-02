/**
 * Keep where earlier prices came from out of the published data (owner, 2 Dec 2026: every recorded price is a Goblin
 * Ledger price; the provenance is kept privately so a source can be removed if a permission changes).
 *
 *   node collector/private-provenance.ts <dataDir>        (collector/publish.sh; does nothing once done)
 *
 * Moves into the collector's private state/provenance/ (state/ is never published, on the data branch or R2):
 * - early/ rows' 5th value (the source bit mask) -> state/provenance/early-sources/{house}/{shard}.json
 *   ({ items: { id: [[day, sources]] } }); the published rows become [day, market, min, quantity];
 * - early/meta.json's source names (sourceBits) -> state/provenance/early-meta.json; the published meta keeps only
 *   when the history was merged and its coverage;
 * - the raw source folders on the data branch (ext/, tsm/, seed/, audit/; the app no longer reads them) ->
 *   state/provenance/raw/.
 * Prices are unchanged. Prints "provenance: moved" when it changed the published data (publish.sh publishes then).
 */
import { existsSync, mkdirSync, readFileSync, readdirSync, renameSync, rmSync, writeFileSync } from "node:fs";
import { join } from "node:path";

export const RAW_DIRS = ["ext", "tsm", "seed", "audit"] as const;

/** Split early rows into published rows (4 values) and their private sources; null when nothing to split. */
export function splitEarly(items: Record<string, number[][]>): { published: Record<string, number[][]>; sources: Record<string, [number, number][]> } | null {
  let any = false;
  const published: Record<string, number[][]> = {};
  const sources: Record<string, [number, number][]> = {};
  for (const [id, rows] of Object.entries(items)) {
    published[id] = rows.map((r) => r.slice(0, 4));
    const withSource = rows.filter((r) => r.length > 4).map((r) => [r[0]!, r[4]!] as [number, number]);
    if (withSource.length) {
      sources[id] = withSource;
      any = true;
    }
  }
  return any ? { published, sources } : null;
}

export function moveProvenance(dataDir: string): string[] {
  const done: string[] = [];
  const priv = join(dataDir, "state", "provenance");
  const early = join(dataDir, "early");
  if (existsSync(early)) {
    for (const house of readdirSync(early)) {
      const dir = join(early, house);
      if (house.endsWith(".json") || !existsSync(dir)) continue;
      let files = 0;
      for (const f of readdirSync(dir)) {
        if (!f.endsWith(".json")) continue;
        const path = join(dir, f);
        const shard = JSON.parse(readFileSync(path, "utf8")) as { items: Record<string, number[][]> };
        const split = splitEarly(shard.items);
        if (!split) continue;
        const out = join(priv, "early-sources", house);
        mkdirSync(out, { recursive: true });
        writeFileSync(join(out, f), JSON.stringify({ items: split.sources }));
        writeFileSync(path, JSON.stringify({ ...shard, items: split.published }));
        files++;
      }
      if (files) done.push(`early/${house}: ${files} files`);
    }
    const metaPath = join(early, "meta.json");
    if (existsSync(metaPath)) {
      const meta = JSON.parse(readFileSync(metaPath, "utf8")) as Record<string, unknown>;
      if ("sourceBits" in meta) {
        mkdirSync(priv, { recursive: true });
        writeFileSync(join(priv, "early-meta.json"), JSON.stringify(meta));
        const { sourceBits: _gone, ...published } = meta;
        writeFileSync(metaPath, JSON.stringify(published));
        done.push("early/meta.json");
      }
    }
  }
  for (const name of RAW_DIRS) {
    const from = join(dataDir, name);
    if (!existsSync(from)) continue;
    const to = join(priv, "raw", name);
    mkdirSync(join(priv, "raw"), { recursive: true });
    rmSync(to, { recursive: true, force: true });
    renameSync(from, to);
    done.push(`${name}/`);
  }
  return done;
}

if (process.argv[1]?.endsWith("private-provenance.ts")) {
  const done = moveProvenance(process.argv[2]!);
  if (done.length) console.log(`provenance: moved ${done.join(", ")}`);
}
