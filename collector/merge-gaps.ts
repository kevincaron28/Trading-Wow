/**
 * Add recovered hourly prices (fill/, collector/backfill-gaps.ts) to the price history (h2/), once per version.
 *
 *   node collector/merge-gaps.ts <dataDir>        (collector/publish.sh, before the prices are published)
 *
 * Rules (owner, 2 Dec 2026):
 * - only hours where the house has no snapshot of ours: an hour we have is never touched, and an item missing from one
 *   of our snapshots was not listed then (nothing is added for it);
 * - a recovered row is an ordinary row, [hour, min, market, quantity, auctions, null (sales unknown)]: every recorded
 *   price is a GoldCandle price, and nothing public says where a row came from. Its market is the source's median
 *   rescaled to the item's own ratio of market to lowest buyout (since 3 Dec 2026, store.ts filledMarket: the median
 *   inflated our market prices; collector/rescale-filled.ts fixed the rows merged before);
 * - nothing is interpolated: an hour no source has stays a gap.
 * Provenance stays private (state/ is never published): state/provenance/filled.json lists each house's filled hours
 * and their source code, and the fill/ files are moved to state/provenance/fill-{version}/ once merged, so a source can
 * be removed later if a permission changes. The day's candle is rebuilt from its hourly rows; recaps within
 * collector/recaps.ts's look-back that cover a filled hour are deleted so the next runs rebuild them (already posted
 * recaps are not posted again: discord-posted.json). One shard file at a time, so it fits the collector VM's memory.
 */
import { existsSync, mkdirSync, readFileSync, readdirSync, renameSync, rmSync, writeFileSync } from "node:fs";
import { join } from "node:path";
import { FILLED_PATH, HOURLY_KEEP_SECONDS, dayCandle, filledMarket, nearOwnMarket, ownMarketRatio, ownRows, type Filled, type HourRow, type ItemHistory, type Shard } from "./store.ts";
import { KINDS, LOOKBACK, periods, regionOf } from "./recaps.ts";
import type { Region } from "./regions.ts";

type FillRow = [number, number, number, number, number];
const readJson = <T>(path: string, fallback: T): T => (existsSync(path) ? (JSON.parse(readFileSync(path, "utf8")) as T) : fallback);

/** Merge one item's recovered rows into its history. Returns the hours added. */
export function mergeItem(history: ItemHistory, rows: readonly FillRow[], houseHours: ReadonlySet<number>, minHour: number): number {
  const have = new Set(history.h.map((r) => r[0]));
  const days = new Set<number>();
  // The source's median runs above our market value: rescaled to the item's own ratio (store.ts, FILLED_MARKET_CAP).
  const ratio = ownMarketRatio(history);
  const own = ownRows(history);
  let added = 0;
  for (const [h, median, min, quantity, auctions] of rows) {
    if (have.has(h) || houseHours.has(h) || h <= minHour) continue;
    const row: HourRow = [h, min, filledMarket(min, median, ratio, nearOwnMarket(own, h)), quantity, auctions, null];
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

/** Merge a house's fill/ into its h2/: items touched, rows added and the hours filled. */
export function mergeHouse(dataDir: string, house: number, now: number): { items: number; rows: number; hours: Set<number> } {
  const added = new Set<number>();
  const h2 = join(dataDir, "h2", String(house));
  const fill = join(dataDir, "fill", String(house));
  if (!existsSync(fill) || !existsSync(h2)) return { items: 0, rows: 0, hours: added };
  // The house's own snapshot hours, one shard at a time.
  const houseHours = new Set<number>();
  for (const f of readdirSync(h2)) {
    if (!f.endsWith(".json")) continue;
    for (const it of Object.values(readJson<Shard>(join(h2, f), { v: 1, items: {} }).items)) for (const r of it.h) houseHours.add(r[0]);
  }
  const minHour = Math.floor((now - HOURLY_KEEP_SECONDS) / 3600);
  let items = 0;
  let rows = 0;
  for (const f of readdirSync(fill)) {
    if (!f.endsWith(".json")) continue;
    const fills = readJson<{ items: Record<string, FillRow[]> }>(join(fill, f), { items: {} }).items;
    const path = join(h2, f);
    const shard = readJson<Shard>(path, { v: 1, items: {} });
    let changed = false;
    for (const [id, fillRows] of Object.entries(fills)) {
      const history = shard.items[id];
      // An item we never saw on this house gets no history from another source alone.
      if (!history) continue;
      const n = mergeItem(history, fillRows, houseHours, minHour);
      if (!n) continue;
      for (const [h] of fillRows) if (!houseHours.has(h) && h > minHour) added.add(h);
      items++;
      rows += n;
      changed = true;
    }
    if (changed) writeFileSync(path, JSON.stringify(shard));
  }
  return { items, rows, hours: added };
}

/** Delete the house's recaps (within the look-back, so they are rebuilt) whose period covers a filled hour. */
export function staleRecaps(dataDir: string, house: number, hours: ReadonlySet<number>, latestH: number, region: Region = regionOf(dataDir)): string[] {
  const dir = join(dataDir, "recap", String(house));
  const gone: string[] = [];
  for (const kind of KINDS) {
    for (const [startH, endH, key] of periods(kind, latestH, LOOKBACK[kind], region)) {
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
  const meta = readJson<{ version?: number; source?: number; houses?: Record<string, unknown> } | null>(join(dataDir, "fill", "meta.json"), null);
  if (!meta?.version) return;
  const now = Date.now() / 1000;
  const snapshots = new Map(readJson<{ houses: { id: number; snapshot: number }[] }>(join(dataDir, "meta.json"), { houses: [] }).houses.map((h) => [h.id, h.snapshot]));
  const filledPath = join(dataDir, ...FILLED_PATH);
  const filled = readJson<Filled>(filledPath, {});
  let total = 0;
  for (const house of Object.keys(meta.houses ?? {})) {
    const r = mergeHouse(dataDir, Number(house), now);
    const gone = staleRecaps(dataDir, Number(house), r.hours, Math.floor((snapshots.get(Number(house)) ?? now) / 3600));
    console.log(`fill ${house}: ${r.rows} rows added to ${r.items} items over ${r.hours.size} hours; recaps to rebuild: ${gone.join(", ") || "none"}`);
    if (r.hours.size) {
      const bySource = (filled[house] ??= {});
      const key = String(meta.source ?? 0);
      bySource[key] = [...new Set([...(bySource[key] ?? []), ...r.hours])].sort((a, b) => a - b);
    }
    total += r.rows;
  }
  // The fill files leave the published data: kept privately with the record of what was filled.
  mkdirSync(join(dataDir, "state", "provenance"), { recursive: true });
  writeFileSync(filledPath, JSON.stringify(filled));
  const kept = join(dataDir, "state", "provenance", `fill-${meta.version}`);
  rmSync(kept, { recursive: true, force: true });
  renameSync(join(dataDir, "fill"), kept);
  // collector/publish.sh publishes after this line (fill/ left the data, and rows may have been added).
  console.log(total > 0 ? `fill: merged ${total} rows` : "fill: nothing to add");
}

if (process.argv[1]?.endsWith("merge-gaps.ts")) main();
