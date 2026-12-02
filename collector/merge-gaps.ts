/**
 * Add recovered hours (gap-h/, collector/backfill-gaps.ts) to the price history (h2/), once per gap-h version.
 *
 *   node collector/merge-gaps.ts <dataDir>        (collector/publish.sh, before the prices are published)
 *
 * Rules (owner, 2 Dec 2026):
 * - only hours where the house has no snapshot of ours: an hour we have is never touched, and an item missing from one
 *   of our snapshots was not listed then (nothing is added for it);
 * - the recovered row is [hour, min, median, quantity, auctions, null (sales unknown), null, HOUR_SOURCE.ahledger];
 * - nothing is interpolated: an hour no source has stays a gap.
 * The day's candle is rebuilt from its hourly rows. One shard file at a time, so it fits the collector VM's memory.
 * Recaps that cover a recovered hour and are still within collector/recaps.ts's look-back are deleted, so the next runs
 * rebuild them with the recovered prices (already posted recaps are not posted again: discord-posted.json).
 * Writes state/gaps-merged.json ({ written }: the gap-h version merged) so a version is merged once.
 */
import { existsSync, mkdirSync, readFileSync, readdirSync, rmSync, writeFileSync } from "node:fs";
import { join } from "node:path";
import { HOUR_SOURCE, HOURLY_KEEP_SECONDS, dayCandle, type HourRow, type ItemHistory, type Shard } from "./store.ts";
import { KINDS, LOOKBACK, periods } from "./recaps.ts";

type GapRow = [number, number, number, number, number];
const readJson = <T>(path: string, fallback: T): T => (existsSync(path) ? (JSON.parse(readFileSync(path, "utf8")) as T) : fallback);

/** Merge one item's recovered rows into its history. Returns the hours added. */
export function mergeItem(history: ItemHistory, rows: readonly GapRow[], houseHours: ReadonlySet<number>, minHour: number): number {
  const have = new Set(history.h.map((r) => r[0]));
  const days = new Set<number>();
  let added = 0;
  for (const [h, median, min, quantity, auctions] of rows) {
    if (have.has(h) || houseHours.has(h) || h <= minHour) continue;
    const row: HourRow = [h, min, median, quantity, auctions, null, null, HOUR_SOURCE.ahledger];
    history.h.push(row);
    have.add(h);
    days.add(Math.floor((h * 3600) / 86_400));
    added++;
  }
  if (!added) return 0;
  history.h.sort((a, b) => a[0] - b[0]);
  for (const day of days) {
    const candle = dayCandle(history.h, day)!;
    history.d = [...history.d.filter((r) => r[0] !== day), candle].sort((a, b) => a[0] - b[0]);
  }
  return added;
}

/** Merge a house's gap-h/ into its h2/: returns items touched and rows added. */
export function mergeHouse(dataDir: string, house: number, now: number): { items: number; rows: number; hours: Set<number> } {
  const added = new Set<number>();
  const h2 = join(dataDir, "h2", String(house));
  const gap = join(dataDir, "gap-h", String(house));
  if (!existsSync(gap) || !existsSync(h2)) return { items: 0, rows: 0, hours: added };
  // The house's own snapshot hours, one shard at a time.
  const houseHours = new Set<number>();
  for (const f of readdirSync(h2)) {
    if (!f.endsWith(".json")) continue;
    for (const it of Object.values(readJson<Shard>(join(h2, f), { v: 1, items: {} }).items)) for (const r of it.h) houseHours.add(r[0]);
  }
  const minHour = Math.floor((now - HOURLY_KEEP_SECONDS) / 3600);
  let items = 0;
  let rows = 0;
  for (const f of readdirSync(gap)) {
    if (!f.endsWith(".json")) continue;
    const gaps = readJson<{ items: Record<string, GapRow[]> }>(join(gap, f), { items: {} }).items;
    const path = join(h2, f);
    const shard = readJson<Shard>(path, { v: 1, items: {} });
    let changed = false;
    for (const [id, gapRows] of Object.entries(gaps)) {
      const history = shard.items[id];
      // An item we never saw on this house keeps no history from another source alone.
      if (!history) continue;
      const n = mergeItem(history, gapRows, houseHours, minHour);
      for (const [h] of gapRows) if (n && !houseHours.has(h) && h > minHour) added.add(h);
      if (n) {
        items++;
        rows += n;
        changed = true;
      }
    }
    if (changed) writeFileSync(path, JSON.stringify(shard));
  }
  return { items, rows, hours: added };
}

/** Delete the house's recaps (within the look-back, so they are rebuilt) whose period covers a recovered hour. */
export function staleRecaps(dataDir: string, house: number, hours: ReadonlySet<number>, latestH: number): string[] {
  const dir = join(dataDir, "recap", String(house));
  const gone: string[] = [];
  for (const kind of KINDS) {
    for (const [startH, endH, key] of periods(kind, latestH, LOOKBACK[kind])) {
      const file = join(dir, `${kind}-${key}.json`);
      if (!existsSync(file) || ![...hours].some((h) => h > startH && h <= endH)) continue;
      rmSync(file);
      gone.push(`${kind}-${key}`);
    }
  }
  return gone;
}

function main(): void {
  const dataDir = process.argv[2]!;
  const meta = readJson<{ written?: number; houses?: Record<string, unknown> } | null>(join(dataDir, "gap-h", "meta.json"), null);
  if (!meta?.written) return;
  const statePath = join(dataDir, "state", "gaps-merged.json");
  if (readJson<{ written?: number }>(statePath, {}).written === meta.written) {
    console.log("gaps: already merged");
    return;
  }
  const now = Date.now() / 1000;
  const snapshots = new Map(readJson<{ houses: { id: number; snapshot: number }[] }>(join(dataDir, "meta.json"), { houses: [] }).houses.map((h) => [h.id, h.snapshot]));
  let total = 0;
  for (const house of Object.keys(meta.houses ?? {})) {
    const r = mergeHouse(dataDir, Number(house), now);
    const gone = staleRecaps(dataDir, Number(house), r.hours, Math.floor((snapshots.get(Number(house)) ?? now) / 3600));
    console.log(`gaps ${house}: ${r.rows} recovered rows added to ${r.items} items over ${r.hours.size} hours; recaps to rebuild: ${gone.join(", ") || "none"}`);
    total += r.rows;
  }
  // collector/publish.sh publishes when this line says rows were added.
  if (total > 0) console.log(`gaps: merged ${total} recovered rows`);
  mkdirSync(join(dataDir, "state"), { recursive: true });
  writeFileSync(statePath, JSON.stringify({ written: meta.written, at: Math.floor(now) }));
}

if (process.argv[1]?.endsWith("merge-gaps.ts")) main();
