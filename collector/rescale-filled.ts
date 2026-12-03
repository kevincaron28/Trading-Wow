/**
 * Rescale the market price of the hours filled from another source (audit W1, 3 Dec 2026), once.
 *
 *   node collector/rescale-filled.ts <dataDir>        (collector/publish.sh; does nothing once done)
 *
 * The gap fill of 2 Dec (collector/merge-gaps.ts) wrote the source's median as the market value of each filled hour.
 * That median runs well above our market value (the average of the cheapest 15% listed), so the 7-day averages, deals,
 * deal alerts, charts, indexes and recaps read prices that were too high. For every hour listed in the private record
 * state/provenance/filled.json, and only on rows with a filled row's shape (store.ts isFilledRow), the market becomes
 * the lowest buyout times the item's own usual ratio, and at most twice our own prices around that hour (store.ts
 * filledMarket). Lowest buyouts, quantities and our own hours are not touched.
 *
 * Then, for each house it changed:
 * - the day candles of the filled days are rebuilt from their hourly rows (only days whose hours are all still kept);
 * - latest/{house}.json is rewritten (7-day average, 24-hour change);
 * - the recaps within collector/recaps.ts's look-back that cover a filled hour are deleted, and the house is queued in
 *   state/rebuild-recaps.json so collector/recaps.ts rebuilds all of them in the same run;
 * - the house is queued in state/reprice-indexes.json so collector/indexes.ts prices again the index reviews whose
 *   price window held a filled hour (the hourly index values are recomputed by every run anyway).
 * state/rescaled-filled.json records what was done (written to state/pending/ and moved there by collector/publish.sh
 * after the prices are published); while it exists the script does nothing. One shard file at a
 * time, so it fits the collector VM's memory. Prints "rescale: changed" when it changed the published data.
 */
import { existsSync, mkdirSync, readFileSync, readdirSync, renameSync, writeFileSync } from "node:fs";
import { join } from "node:path";
import { DAY, FILLED_PATH, HOUR, HOURLY_KEEP_SECONDS, dayCandle, filledMarket, isFilledRow, latestFor, nearOwnMarket, ownMarketRatio, ownRows, type Filled, type ItemHistory, type LatestRow, type Shard } from "./store.ts";
import { staleRecaps } from "./merge-gaps.ts";
import { REBUILD_RECAPS_PATH, REPRICE_INDEXES_PATH, queueHouses } from "./queue.ts";

export const RESCALE_VERSION = 1;
/** Done marker: written to state/pending/ and moved to state/ by collector/publish.sh once the prices are published. */
export const RESCALED_PATH = ["state", "rescaled-filled.json"] as const;
export const RESCALED_PENDING_PATH = ["state", "pending", "rescaled-filled.json"] as const;

const readJson = <T>(path: string, fallback: T): T => (existsSync(path) ? (JSON.parse(readFileSync(path, "utf8")) as T) : fallback);
function writeJson(path: string, value: unknown): void {
  mkdirSync(join(path, ".."), { recursive: true });
  writeFileSync(`${path}.tmp`, JSON.stringify(value));
  renameSync(`${path}.tmp`, path);
}

/** Rescale one item's filled rows in place: the rows changed and the days whose candle must be rebuilt. */
export function rescaleItem(history: ItemHistory, filled: ReadonlySet<number>): { rows: number; days: Set<number> } {
  const days = new Set<number>();
  let rows = 0;
  if (!history.h.some((r) => filled.has(r[0]) && isFilledRow(r))) return { rows, days };
  const ratio = ownMarketRatio(history, filled);
  const own = ownRows(history, filled);
  for (const r of history.h) {
    if (!filled.has(r[0]) || !isFilledRow(r)) continue;
    const market = filledMarket(r[1], r[2], ratio, nearOwnMarket(own, r[0]));
    if (market === r[2]) continue;
    r[2] = market;
    rows++;
    days.add(Math.floor((r[0] * HOUR) / DAY));
  }
  return { rows, days };
}

/** Rebuild an item's candles for the given days; a day whose first hours were already dropped keeps its candle. */
export function rebuildCandles(history: ItemHistory, days: Iterable<number>, minHour: number): number {
  let rebuilt = 0;
  for (const day of days) {
    if ((day * DAY) / HOUR <= minHour) continue;
    const candle = dayCandle(history.h, day);
    if (!candle) continue;
    history.d = [...history.d.filter((r) => r[0] !== day), candle].sort((a, b) => a[0] - b[0]);
    rebuilt++;
  }
  return rebuilt;
}

export interface HouseResult { items: number; rows: number; candles: number; candlesKept: number }

/** Rescale one house's h2/ shards (one file at a time) and rewrite its latest/ file when anything changed. */
export function rescaleHouse(dataDir: string, house: number, filled: ReadonlySet<number>, snapshot: number, now: number): HouseResult {
  const out: HouseResult = { items: 0, rows: 0, candles: 0, candlesKept: 0 };
  const dir = join(dataDir, "h2", String(house));
  if (!filled.size || !existsSync(dir)) return out;
  const minHour = Math.floor((now - HOURLY_KEEP_SECONDS) / HOUR);
  const latest: Record<string, LatestRow> = {};
  for (const f of readdirSync(dir)) {
    if (!f.endsWith(".json")) continue;
    const path = join(dir, f);
    const shard = readJson<Shard>(path, { v: 1, items: {} });
    let changed = false;
    for (const [id, history] of Object.entries(shard.items)) {
      const r = rescaleItem(history, filled);
      if (r.rows) {
        out.items++;
        out.rows += r.rows;
        const rebuilt = rebuildCandles(history, r.days, minHour);
        out.candles += rebuilt;
        out.candlesKept += r.days.size - rebuilt;
        changed = true;
      }
      const row = latestFor(history, snapshot);
      if (row) latest[id] = row;
    }
    if (changed) writeJson(path, shard);
  }
  if (out.rows) writeJson(join(dataDir, "latest", `${house}.json`), { t: snapshot, items: latest });
  return out;
}

/**
 * The filled hours of every house found from the rows' shape alone (store.ts isFilledRow): an hour counts when every
 * row of the house at that hour is a filled row. For copies of the published data, which have no private record
 * (collector/memory-check.sh, the before/after check); the collector uses state/provenance/filled.json.
 */
export function filledFromShape(dataDir: string): Filled {
  const out: Filled = {};
  const root = join(dataDir, "h2");
  for (const house of readdirSync(root)) {
    const filled = new Set<number>();
    const own = new Set<number>();
    for (const f of readdirSync(join(root, house))) {
      if (!f.endsWith(".json")) continue;
      for (const it of Object.values(readJson<Shard>(join(root, house, f), { v: 1, items: {} }).items)) for (const r of it.h) (isFilledRow(r) ? filled : own).add(r[0]);
    }
    const hours = [...filled].filter((h) => !own.has(h)).sort((a, b) => a - b);
    if (hours.length) out[house] = { shape: hours };
  }
  return out;
}

/** `only`: one house, without the done marker (collector/memory-check.sh measures each house in its own process). */
export function rescaleAll(dataDir: string, now: number, only: number | null = null): { changed: boolean; log: string[] } {
  const log: string[] = [];
  const markerPath = join(dataDir, ...RESCALED_PATH);
  if (only == null && (readJson<{ v?: number } | null>(markerPath, null)?.v ?? 0) >= RESCALE_VERSION) return { changed: false, log };
  const filledAll = readJson<Filled>(join(dataDir, ...FILLED_PATH), {});
  const snapshots = new Map(readJson<{ houses: { id: number; snapshot: number }[] }>(join(dataDir, "meta.json"), { houses: [] }).houses.map((h) => [h.id, h.snapshot]));
  const done: Record<string, HouseResult & { hours: number }> = {};
  const queue: Record<string, number[]> = {};
  for (const [house, bySource] of Object.entries(filledAll)) {
    if (only != null && Number(house) !== only) continue;
    const hours = new Set(Object.values(bySource).flat());
    const snapshot = snapshots.get(Number(house)) ?? now;
    const r = rescaleHouse(dataDir, Number(house), hours, snapshot, now);
    done[house] = { ...r, hours: hours.size };
    if (!r.rows) continue;
    const gone = staleRecaps(dataDir, Number(house), hours, Math.floor(snapshot / HOUR));
    queue[house] = [...hours].sort((a, b) => a - b);
    log.push(`rescale ${house}: ${r.rows} rows of ${r.items} items over ${hours.size} filled hours; ${r.candles} candles rebuilt${r.candlesKept ? `, ${r.candlesKept} kept (hours already dropped)` : ""}; recaps to rebuild: ${gone.join(", ") || "none"}`);
  }
  if (Object.keys(queue).length) {
    queueHouses(join(dataDir, ...REPRICE_INDEXES_PATH), queue);
    queueHouses(join(dataDir, ...REBUILD_RECAPS_PATH), queue);
  }
  // Pending until the prices are published: each run starts from the published data, so a run that dies before its
  // publish must rescale again.
  if (only == null) writeJson(join(dataDir, ...RESCALED_PENDING_PATH), { v: RESCALE_VERSION, at: Math.floor(now), houses: done });
  const changed = Object.keys(queue).length > 0;
  log.push(changed ? "rescale: changed the filled hours" : "rescale: nothing to change");
  return { changed, log };
}

if (process.argv[1]?.endsWith("rescale-filled.ts")) {
  const dataDir = process.argv[2]!;
  if (process.argv.includes("--record-from-shape")) {
    // Copies of the published data only: never on the collector, whose record is the private one.
    const record = filledFromShape(dataDir);
    writeJson(join(dataDir, ...FILLED_PATH), record);
    console.log(`filled hours from the row shape: ${Object.entries(record).map(([h, s]) => `${h} ${s.shape!.length}`).join(", ") || "none"}`);
  } else {
    const i = process.argv.indexOf("--house");
    const { log } = rescaleAll(dataDir, Date.now() / 1000, i > 0 ? Number(process.argv[i + 1]) : null);
    for (const line of log) console.log(line);
  }
}
