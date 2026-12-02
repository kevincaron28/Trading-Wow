/**
 * Recover the hours Goblin Ledger missed (collector outages, late November to 2 December 2026) from AHledger's hourly
 * history, used with AHledger's permission (owner, 19 Nov 2026; confirmed for an app with ads, 2 Dec 2026; docs/DATA.md).
 *
 *   node collector/backfill-gaps.ts fetch <dataDir> <stateDir> [--minutes N]    resumable; reads the gaps from h2/
 *   node collector/backfill-gaps.ts write <dataDir> <stateDir>                  writes fill/ into the data checkout
 *
 * AHledger's `range=7d` answers one point per hour for the last 7 days (median, min, quantity, auctions of players' addon
 * scans): a missed hour can be recovered only while it is inside those 7 days. Only hours with no Blizzard snapshot of
 * ours are kept; nothing is interpolated. Blackwater (neutral) houses have no AHledger market.
 *
 * Politeness: official API only, a generic user agent with no personal data, one request every 215 ms (about 280 a
 * minute, under AHledger's 300 a minute per address), at most twenty in flight (answers take 3 to 5 s), honours 429/503 Retry-After, never asks
 * twice for the same (market, item).
 * Output: fill/{house}/{itemId % 256}.json = { items: { [itemId]: [[hourIndex, median, min, quantity, auctions]] } }
 * and fill/meta.json ({ version, source: FILL_SOURCE, houses }). Nothing in them names the source: every recorded price
 * is published as a Goblin Ledger price (owner, 2 Dec 2026). collector/merge-gaps.ts adds them to h2/, then moves
 * fill/ into the collector's private state/provenance/; stateDir keeps the raw answers privately too.
 */
import { existsSync, mkdirSync, readFileSync, readdirSync, writeFileSync } from "node:fs";
import { join } from "node:path";

const API = "https://api.ahledger.com/v1";
const UA = "Mozilla/5.0 (compatible; price-history-backfill/1.0)";
/** Source code of the filled hours in the private provenance record (state/provenance/filled.json): 1 = AHledger. */
export const FILL_SOURCE = 1;
/** Goblin Ledger house -> AHledger market (US). */
export const MARKETS: readonly { market: string; house: number }[] = [
  { market: "forever.pvp.alliance.us", house: 110 },
  { market: "forever.pvp.horde.us", house: 113 },
  { market: "forever.normal.alliance.us", house: 111 },
  { market: "forever.normal.horde.us", house: 114 },
  { market: "forever.rp.alliance.us", house: 119 },
  { market: "forever.rp.horde.us", house: 120 },
  { market: "forever.rppvp.alliance.us", house: 123 },
  { market: "forever.rppvp.horde.us", house: 124 },
];
/** Recovered row: [hour index, median, min, quantity, auctions]. */
export type GapRow = [number, number, number, number, number];

/** The hours of a house with no snapshot of ours, between its first and last hourly row (h2/). */
export function missingHours(dataDir: string, house: number): Set<number> {
  const dir = join(dataDir, "h2", String(house));
  const hours = new Set<number>();
  for (const f of readdirSync(dir)) {
    if (!f.endsWith(".json")) continue;
    const shard = JSON.parse(readFileSync(join(dir, f), "utf8")) as { items: Record<string, { h: number[][] }> };
    for (const it of Object.values(shard.items)) for (const r of it.h) hours.add(r[0]!);
  }
  const sorted = [...hours].sort((a, b) => a - b);
  const out = new Set<number>();
  // A day after the oldest kept hour: hourly rows older than 14 days are dropped item by item.
  for (let h = sorted[0]! + 24; h < sorted.at(-1)!; h++) if (!hours.has(h)) out.add(h);
  return out;
}

/** AHledger hourly points in the missing hours: rows sorted by hour, only points with a median and a min. */
export function gapRows(series: { t: string; min: number | null; median: number | null; quantity?: number | null; auctions?: number | null }[], missing: ReadonlySet<number>): GapRow[] {
  const out: GapRow[] = [];
  for (const p of series) {
    const h = Date.parse(p.t) / 3_600_000;
    if (!Number.isInteger(h) || !missing.has(h) || !(p.median! > 0) || !(p.min! > 0)) continue;
    out.push([h, Math.round(p.median!), Math.round(p.min!), Math.max(0, Math.round(p.quantity ?? 0)), Math.max(0, Math.round(p.auctions ?? 0))]);
  }
  return out.sort((a, b) => a[0] - b[0]);
}

/** Item ids of an AHledger price table (header line, then "id:median:min:quantity:..."), busiest first. */
export function pricetableIds(text: string): number[] {
  return text
    .split("\n")
    .slice(1)
    .map((l) => l.split(":"))
    .filter((f) => [f[1], f[2]].some((x) => x != null && x !== "" && Number(x) > 0))
    .sort((a, b) => (Number(b[3]) || 0) - (Number(a[3]) || 0))
    .map((f) => Number(f[0]))
    .filter((n) => Number.isInteger(n) && n > 0);
}

const readJson = <T>(path: string, fallback: T): T => (existsSync(path) ? (JSON.parse(readFileSync(path, "utf8")) as T) : fallback);
const sleep = (ms: number) => new Promise((r) => setTimeout(r, ms));

let nextSlot = 0;
async function get(url: string): Promise<Response | null> {
  for (let attempt = 1; attempt <= 5; attempt++) {
    const wait = Math.max(0, nextSlot - Date.now());
    nextSlot = Math.max(nextSlot, Date.now()) + 215;
    await sleep(wait);
    try {
      const res = await fetch(url, { headers: { "User-Agent": UA, Accept: "application/json" }, signal: AbortSignal.timeout(30_000) });
      if (res.status === 429 || res.status === 503) {
        const after = Number(res.headers.get("retry-after")) || 30;
        nextSlot = Date.now() + after * 1000;
        continue;
      }
      return res;
    } catch {
      await sleep(2_000 * attempt);
    }
  }
  return null;
}

async function fetchAll(dataDir: string, stateDir: string, minutes: number): Promise<void> {
  mkdirSync(stateDir, { recursive: true });
  const deadline = Date.now() + minutes * 60_000;
  for (const { market, house } of MARKETS) {
    const missing = missingHours(dataDir, house);
    const cachePath = join(stateDir, `${market}.json`);
    const cache = readJson<Record<string, GapRow[]>>(cachePath, {});
    const tablePath = join(stateDir, `${market}.ids.json`);
    let ids = readJson<number[] | null>(tablePath, null);
    if (!ids) {
      const res = await get(`${API}/pricetable/${market}`);
      if (!res?.ok) throw new Error(`${market}: price table HTTP ${res?.status ?? "error"}`);
      ids = pricetableIds(await res.text());
      writeFileSync(tablePath, JSON.stringify(ids));
    }
    const todo = ids.filter((id) => !(id in cache));
    console.log(`${market} (house ${house}): ${missing.size} missing hours, ${ids.length} items, ${todo.length} to ask`);
    let done = 0;
    let found = 0;
    const save = () => writeFileSync(cachePath, JSON.stringify(cache));
    const worker = async () => {
      while (todo.length && Date.now() < deadline) {
        const id = todo.shift()!;
        const res = await get(`${API}/prices/${market}/${id}?range=7d`);
        if (!res) continue; // asked again next run
        if (res.status === 404) cache[id] = [];
        else if (res.ok) {
          const body = (await res.json()) as { series?: Parameters<typeof gapRows>[0] };
          cache[id] = gapRows(body.series ?? [], missing);
          if (cache[id]!.length) found++;
        } else continue;
        if (++done % 500 === 0) {
          save();
          console.log(`  ${market}: ${done} asked, ${found} with recovered hours`);
        }
      }
    };
    await Promise.all(Array.from({ length: 20 }, worker));
    save();
    console.log(`  ${market}: ${done} asked this run, ${found} with recovered hours; ${todo.length} left`);
    if (Date.now() >= deadline) return;
  }
}

function write(dataDir: string, stateDir: string): void {
  const meta: Record<string, unknown> = { version: Math.floor(Date.now() / 1000), source: FILL_SOURCE, houses: {} };
  for (const { market, house } of MARKETS) {
    const cache = readJson<Record<string, GapRow[]>>(join(stateDir, `${market}.json`), {});
    const shards = new Map<number, Record<string, GapRow[]>>();
    const hours = new Set<number>();
    let items = 0;
    for (const [id, rows] of Object.entries(cache)) {
      if (!rows.length) continue;
      items++;
      for (const r of rows) hours.add(r[0]);
      const s = Number(id) % 256;
      if (!shards.has(s)) shards.set(s, {});
      shards.get(s)![id] = rows;
    }
    const dir = join(dataDir, "fill", String(house));
    mkdirSync(dir, { recursive: true });
    for (const [s, itemsOf] of shards) writeFileSync(join(dir, `${s}.json`), JSON.stringify({ items: itemsOf }));
    (meta.houses as Record<string, unknown>)[house] = { items, hours: hours.size };
    console.log(`house ${house}: ${items} items, ${hours.size} hours recovered`);
  }
  writeFileSync(join(dataDir, "fill", "meta.json"), JSON.stringify(meta));
}

const [mode, dataDir, stateDir] = process.argv.slice(2);
if (process.argv[1]?.endsWith("backfill-gaps.ts")) {
  const minutes = process.argv.includes("--minutes") ? Number(process.argv[process.argv.indexOf("--minutes") + 1]) : 600;
  if (mode === "fetch" && dataDir && stateDir) await fetchAll(dataDir, stateDir, minutes);
  else if (mode === "write" && dataDir && stateDir) write(dataDir, stateDir);
  else throw new Error("usage: node collector/backfill-gaps.ts fetch|write <dataDir> <stateDir> [--minutes N]");
}
