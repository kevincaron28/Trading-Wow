/**
 * Hourly coverage of Goblin Ledger's own Blizzard snapshots: for every house, which hours since collection began
 * (18 Nov 2026, 02:00 UTC) have a snapshot, how many items each has, and which are missing or partial.
 *
 *   node collector/coverage-hours.ts <dataDir> [--json out.json]
 *
 * Source: our own hourly rows (h2/), kept 14 days, so the report covers the last 14 days (older hours keep only a daily
 * candle; the index series cannot tell, it has a point every hour). A snapshot is "partial" when it has under
 * PARTIAL_SHARE of the house's median item count. Hours filled from another source (collector/merge-gaps.ts; known only
 * from the collector's private record, state/provenance/filled.json) are counted apart: they fill a missing hour, they
 * are not one of our snapshots. A missing hour is only a gap between two snapshots: whether Blizzard
 * refreshed in that hour cannot be told from the data (Blizzard serves the current snapshot only).
 */
import { existsSync, readdirSync, readFileSync, writeFileSync } from "node:fs";
import { join } from "node:path";
import { filledHours } from "./store.ts";

export const COLLECTION_START_H = Date.UTC(2026, 10, 18, 2) / 3_600_000;
const PARTIAL_SHARE = 0.8;
const HOURLY_KEEP_HOURS = 14 * 24;

export interface HouseCoverage {
  house: number;
  first: number;
  last: number;
  /** Hours with a snapshot, and the item count of each (null: known only from the index series). */
  hours: Map<number, number | null>;
  median: number;
  missing: number[];
  partial: [number, number][];
}

/** Coverage from the hours that have a snapshot: missing = every hour between first and last without one. */
export function coverageFrom(house: number, hours: Map<number, number | null>, until?: number): HouseCoverage | null {
  const list = [...hours.keys()].sort((a, b) => a - b);
  if (!list.length) return null;
  const first = list[0]!;
  const last = Math.max(list.at(-1)!, until ?? 0);
  const counts = [...hours.values()].filter((n): n is number => n != null).sort((a, b) => a - b);
  const median = counts.length ? counts[Math.floor(counts.length / 2)]! : 0;
  const missing: number[] = [];
  for (let h = first; h <= last; h++) if (!hours.has(h)) missing.push(h);
  const partial = [...hours].filter((e): e is [number, number] => e[1] != null && e[1] < median * PARTIAL_SHARE).sort((a, b) => a[0] - b[0]);
  return { house, first, last, hours, median, missing, partial };
}

/** Runs of consecutive hours: [[from, to], ...]. */
export function runs(hours: readonly number[]): [number, number][] {
  const out: [number, number][] = [];
  for (const h of hours) {
    const lastRun = out.at(-1);
    if (lastRun && h === lastRun[1] + 1) lastRun[1] = h;
    else out.push([h, h]);
  }
  return out;
}

/** Our own snapshot hours (item count each) and, separately, the hours filled from another source (private record). */
function houseHours(dataDir: string, house: number, recovered: Map<number, number> = new Map()): Map<number, number | null> {
  const filled = filledHours(dataDir, house);
  const hours = new Map<number, number | null>();
  const dir = join(dataDir, "h2", String(house));
  if (existsSync(dir)) {
    for (const f of readdirSync(dir)) {
      if (!f.endsWith(".json")) continue;
      const shard = JSON.parse(readFileSync(join(dir, f), "utf8")) as { items: Record<string, { h: number[][] }> };
      for (const it of Object.values(shard.items)) {
        for (const r of it.h) {
          if (filled.has(r[0]!)) recovered.set(r[0]!, (recovered.get(r[0]!) ?? 0) + 1);
          else hours.set(r[0]!, (hours.get(r[0]!) ?? 0) + 1);
        }
      }
    }
  }
  return hours;
}

const iso = (h: number) => new Date(h * 3_600_000).toISOString().slice(5, 13).replace("T", " ");

function main(): void {
  const dataDir = process.argv[2]!;
  const out = process.argv.includes("--json") ? process.argv[process.argv.indexOf("--json") + 1] : undefined;
  const meta = JSON.parse(readFileSync(join(dataDir, "meta.json"), "utf8")) as { houses: { id: number; realm: string; faction: string; snapshot: number }[] };
  const until = Math.max(...meta.houses.map((h) => h.snapshot / 3600));
  // Hourly rows older than 14 days are dropped item by item, so the oldest hours look partial: start a day later.
  const from = Math.max(COLLECTION_START_H, until - HOURLY_KEEP_HOURS + 24);
  const report: Record<string, unknown> = {};
  for (const h of meta.houses) {
    const recovered = new Map<number, number>();
    const all = houseHours(dataDir, h.id, recovered);
    for (const x of [...all.keys()]) if (x < from) all.delete(x);
    const c = coverageFrom(h.id, all, until);
    if (!c) continue;
    const span = c.last - c.first + 1;
    const stillMissing = c.missing.filter((x) => !recovered.has(x));
    console.log(`house ${h.id} (${h.realm} ${h.faction}): ${c.hours.size}/${span} own hours, ${c.missing.length} missing in ${runs(c.missing).length} gaps (${c.missing.length - stillMissing.length} recovered, ${stillMissing.length} still missing), ${c.partial.length} partial (median ${c.median} items)`);
    report[h.id] = {
      realm: h.realm,
      faction: h.faction,
      first: c.first,
      last: c.last,
      hours: c.hours.size,
      span,
      median: c.median,
      missing: runs(c.missing),
      partial: c.partial,
      missingText: runs(c.missing).map(([a, b]) => (a === b ? iso(a) : `${iso(a)}..${iso(b)}`)),
      recovered: [...recovered].filter(([x]) => c.missing.includes(x)).sort((a, b) => a[0] - b[0]),
      stillMissing: runs(stillMissing).map(([a, b]) => (a === b ? iso(a) : `${iso(a)}..${iso(b)}`)),
    };
  }
  if (out) writeFileSync(out, JSON.stringify(report, null, 1));
}

if (process.argv[1]?.endsWith("coverage-hours.ts")) main();
