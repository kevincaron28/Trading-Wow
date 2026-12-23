/**
 * Publish the price files to Cloudflare R2 (the app reads them from there; the `data` branch on GitHub stays a copy
 * until R2 is confirmed). Run by collector/publish.sh after each collection when R2 is configured; the first time with
 * --full (docs/R2_DATA.md):
 *
 *   node collector/r2-publish.ts <dataDir> [--full] [--dry-run] [--prefix eu/] [--history-every 3]
 *
 * --prefix: another region's data (collector/publish-region.sh) goes under its folder on R2 (`eu/latest/113.json`).
 * --history-every N: the item histories (h64/) are uploaded at most once every N hours; the other files every run.
 * Another region's history files would otherwise use up R2's free writes (12 houses x 64 files an hour each).
 *
 * What goes to R2 (gzip, Content-Encoding: gzip, with Cache-Control):
 * - meta.json, items.json, latest/, new/, variants/, index/ (with index/legacy/, the series before method 4), weekly/, tip/, recap/, early/:
 *   as on the data branch;
 * - early-h/ (hourly prices before our own collection): compacted, hours older than COMPACT_AFTER_DAYS are dropped
 *   (the daily values in early/ keep those days); our own hourly prices are already kept 14 days, then daily;
 * - h64/{house}/{itemId % 64}.json: the item histories in 64 files per house instead of 256 (h2/), to keep uploads
 *   inside R2's free 1 million writes a month (all history files change every hour). Since 16 Dec 2026 they are joined
 *   as text (no parse and stringify of the 700 MB of histories) and gzipped at HISTORY_GZIP_LEVEL: with 14 full days of
 *   hourly rows, parsing, re-serialising and gzip level 7 took 38 s of CPU a run on a desktop, several minutes on the
 *   collector VM (the price step reached 20 of the run's 30 minutes on 16 Dec 2026).
 * Not uploaded: history/ (the old duplicate layout), the raw sources (tsm/, ext/, seed/, audit/) and state/.
 * Only changed files are uploaded (sha-256 per file in state/r2-manifest.json); files that disappeared are deleted.
 * A file whose sources have the size and modification time they had at the last run is not even read again: its hash
 * comes from state/r2-stat.json (since 3 Dec 2026; reading and hashing all 6,000 files took minutes on the VM).
 * meta.json goes last, so the app never sees a new snapshot time before the files behind it.
 */
import { existsSync, mkdirSync, readdirSync, readFileSync, statSync, writeFileSync } from "node:fs";
import { createHash } from "node:crypto";
import { join } from "node:path";
import { gzipSync } from "node:zlib";
import { deleteObject, putObject, r2ConfigFromEnv } from "./r2.ts";

export const R2_SHARDS = 64;
/** gzip level of the files that change every run (h64/, 768 files, about 700 MB of JSON): 4 is about 3x faster than 7
 * for about 13% more bytes (measured on 16 Dec 2026 data). Other files keep GZIP_LEVEL (small, rarely changed). */
export const HISTORY_GZIP_LEVEL = 4;
export const GZIP_LEVEL = 7;
/** Early hourly prices are kept this many days, then only their daily value (early/) remains. */
export const COMPACT_AFTER_DAYS = 30;
const SHORT_CACHE = "public, max-age=300";
const LONG_CACHE = "public, max-age=86400";
const HOUR = 3_600;

export interface R2File {
  key: string;
  /** JSON text (uncompressed), or null when the file has nothing left to publish (deleted from R2). Read lazily. */
  text: () => string | null;
  cache: string;
  /** The files the text is made from (their size and modification time say whether it can have changed). */
  sources: string[];
  /** gzip level for the upload (default GZIP_LEVEL). */
  gzipLevel?: number;
  /**
   * Only for texts that also depend on the time (early-h/, compacted): after text(), the hour up to which the same
   * sources give the same text (the first hour the compaction will drop next).
   */
  until?: number;
}

/** The hour from which compactEarlyHourly keeps rows. */
export const compactFromHour = (now: number, days: number = COMPACT_AFTER_DAYS) => Math.floor((now - days * 86_400) / HOUR);

/** Early hourly rows [hour, market, min, quantity] newer than `days` before `now` (unix seconds). */
export function compactEarlyHourly(rows: number[][], now: number, days: number = COMPACT_AFTER_DAYS): number[][] {
  const minHour = compactFromHour(now, days);
  return rows.filter((r) => r[0]! >= minHour);
}

/** One h64 file from the h2 shards whose number is congruent to it modulo 64. */
export function mergeShards(shards: { items: Record<string, unknown> }[]): { v: 1; items: Record<string, unknown> } {
  const items: Record<string, unknown> = {};
  for (const s of shards) Object.assign(items, s.items);
  return { v: 1, items };
}

/** How collector/collect.ts writes an h2 shard: JSON.stringify({ v: 1, items }). */
const SHARD_HEAD = '{"v":1,"items":{';
const SHARD_TAIL = "}}";

/**
 * mergeShards on the shards' JSON texts, without parsing them: the items of each shard are joined as text (an item id
 * is in exactly one h2 shard, so no key repeats). The same JSON value as mergeShards (keys in shard order instead of
 * numeric order, which JSON does not care about). A shard written any other way is parsed and merged as before.
 */
export function mergeShardTexts(texts: readonly string[]): string {
  const bodies: string[] = [];
  for (const t of texts) {
    if (!t.startsWith(SHARD_HEAD) || !t.endsWith(SHARD_TAIL)) {
      return JSON.stringify(mergeShards(texts.map((x) => JSON.parse(x) as { items: Record<string, unknown> })));
    }
    const body = t.slice(SHARD_HEAD.length, t.length - SHARD_TAIL.length);
    if (body) bodies.push(body);
  }
  return `${SHARD_HEAD}${bodies.join(",")}${SHARD_TAIL}`;
}

const readText = (path: string) => readFileSync(path, "utf8");
const jsonFiles = (dir: string) => (existsSync(dir) ? readdirSync(dir).filter((f) => f.endsWith(".json")).sort() : []);

/** Every file R2 should hold, from a data branch checkout. */
export function listFiles(dataDir: string, now: number = Date.now() / 1000): R2File[] {
  const out: R2File[] = [];
  const asIs = (rel: string, cache: string) => out.push({ key: rel, text: () => readText(join(dataDir, rel)), cache, sources: [join(dataDir, rel)] });
  if (existsSync(join(dataDir, "items.json"))) asIs("items.json", SHORT_CACHE);
  for (const dir of ["latest", "new", "variants", "index", "index/legacy", "weekly", "tip"]) for (const f of jsonFiles(join(dataDir, dir))) asIs(`${dir}/${f}`, SHORT_CACHE);
  // Daily, weekly and monthly recaps (collector/recaps.ts): recap/<house>/list.json and one file per period.
  for (const house of readdirSafe(join(dataDir, "recap"))) for (const f of jsonFiles(join(dataDir, "recap", house))) asIs(`recap/${house}/${f}`, SHORT_CACHE);
  for (const house of readdirSafe(join(dataDir, "early"))) {
    for (const f of jsonFiles(join(dataDir, "early", house))) asIs(`early/${house}/${f}`, LONG_CACHE);
  }
  for (const house of readdirSafe(join(dataDir, "early-h"))) {
    for (const f of jsonFiles(join(dataDir, "early-h", house))) {
      const path = join(dataDir, "early-h", house, f);
      const entry: R2File = {
        key: `early-h/${house}/${f}`,
        text: () => {
          const file = JSON.parse(readText(path)) as { items: Record<string, number[][]> };
          const items: Record<string, number[][]> = {};
          let next = Infinity;
          for (const [id, rows] of Object.entries(file.items)) {
            const kept = compactEarlyHourly(rows, now);
            if (kept.length) items[id] = kept;
            for (const r of kept) next = Math.min(next, r[0]!);
          }
          // The text stays the same until the compaction reaches the oldest hour kept now.
          entry.until = next;
          return Object.keys(items).length ? JSON.stringify({ ...file, items }) : null;
        },
        cache: LONG_CACHE,
        sources: [path],
      };
      out.push(entry);
    }
  }
  for (const house of readdirSafe(join(dataDir, "h2"))) {
    const shards = jsonFiles(join(dataDir, "h2", house)).map((f) => Number(f.replace(".json", ""))).filter(Number.isInteger);
    for (let k = 0; k < R2_SHARDS; k++) {
      const parts = shards.filter((s) => s % R2_SHARDS === k);
      if (!parts.length) continue;
      out.push({
        key: `h64/${house}/${k}.json`,
        text: () => mergeShardTexts(parts.map((s) => readText(join(dataDir, "h2", house, `${s}.json`)))),
        cache: SHORT_CACHE,
        sources: parts.map((s) => join(dataDir, "h2", house, `${s}.json`)),
        gzipLevel: HISTORY_GZIP_LEVEL,
      });
    }
  }
  // Last: the app reads meta.json to learn that a new snapshot is out.
  if (existsSync(join(dataDir, "meta.json"))) asIs("meta.json", SHORT_CACHE);
  return out;
}

/** Whether the history files go up this run: always without --history-every, else once that many hours have passed. */
export function historyDueNow(lastAt: number, now: number, everyHours: number): boolean {
  if (!(everyHours > 1)) return true;
  // A few minutes of slack, so a run at :30 is not skipped because the last one finished at :31.
  return now - lastAt >= everyHours * HOUR - 15 * 60;
}

/** Size and modification time of a file's sources: unchanged means the same text (null when one is missing). */
export function sourceStamp(sources: readonly string[]): string | null {
  try {
    return sources.map((p) => {
      const st = statSync(p);
      return `${st.size}:${st.mtimeMs}`;
    }).join("|");
  } catch {
    return null;
  }
}

/** state/r2-stat.json: per key, the sources' stamp, the text's hash (null: nothing to publish) and its `until` hour. */
export type StatCache = Record<string, [string, string | null, number | null]>;

/** The hash of a file's text from the cache, without reading it, when its sources and the compaction hour allow. */
export function cachedHash(cache: StatCache, f: R2File, stamp: string | null, fromHour: number): string | null | undefined {
  const c = cache[f.key];
  if (!c || stamp == null || c[0] !== stamp) return undefined;
  if (c[2] != null && fromHour > c[2]) return undefined;
  return c[1];
}

function readdirSafe(dir: string): string[] {
  return existsSync(dir) ? readdirSync(dir, { withFileTypes: true }).filter((d) => d.isDirectory()).map((d) => d.name).sort() : [];
}

async function pool<T>(items: readonly T[], size: number, fn: (item: T) => Promise<void>): Promise<void> {
  let next = 0;
  await Promise.all(Array.from({ length: Math.min(size, items.length) }, async () => {
    while (next < items.length) await fn(items[next++]!);
  }));
}

async function main(): Promise<void> {
  const dataDir = process.argv[2];
  if (!dataDir) throw new Error("usage: node collector/r2-publish.ts <dataDir> [--full] [--dry-run]");
  const full = process.argv.includes("--full");
  const dry = process.argv.includes("--dry-run");
  const arg = (name: string) => {
    const i = process.argv.indexOf(name);
    return i > 0 ? process.argv[i + 1] : undefined;
  };
  const prefix = arg("--prefix") ?? "";
  if (prefix && !/^[a-z]{2}\/$/.test(prefix)) throw new Error(`--prefix must look like "eu/" (got "${prefix}")`);
  const historyEvery = Number(arg("--history-every") ?? 0);
  const cfg = r2ConfigFromEnv();
  if (!cfg && !dry) throw new Error("R2 is not configured (R2_ACCOUNT_ID, R2_ACCESS_KEY_ID, R2_SECRET_ACCESS_KEY, R2_BUCKET)");
  const started = Date.now();
  const manifestPath = join(dataDir, "state", "r2-manifest.json");
  const old: Record<string, string> = full || !existsSync(manifestPath) ? {} : (JSON.parse(readText(manifestPath)) as Record<string, string>);
  const next: Record<string, string> = {};
  const now = Date.now() / 1000;
  const historyAtPath = join(dataDir, "state", "r2-history-at.json");
  const historyAt = existsSync(historyAtPath) ? Number(JSON.parse(readText(historyAtPath))) || 0 : 0;
  const historyDue = full || historyDueNow(historyAt, now, historyEvery);
  const files = listFiles(dataDir, now).filter((f) => historyDue || !f.key.startsWith("h64/"));
  const fromHour = compactFromHour(now);
  const statPath = join(dataDir, "state", "r2-stat.json");
  let statCache: StatCache = {};
  try {
    statCache = full || !existsSync(statPath) ? {} : (JSON.parse(readText(statPath)) as StatCache);
  } catch {
    statCache = {};
  }
  const nextStat: StatCache = {};
  let fromCache = 0;
  const meta = files.find((f) => f.key === "meta.json");
  let uploaded = 0;
  let bytes = 0;
  // Where the time goes (summed over the parallel uploads) and which folders changed, for the collector's journal.
  const ms = { read: 0, gzip: 0, put: 0 };
  const byFolder = new Map<string, number>();
  const upload = async (f: R2File) => {
    let t = Date.now();
    const stamp = sourceStamp(f.sources);
    const known = cachedHash(statCache, f, stamp, fromHour);
    // Sources unchanged since the last run, and published then: nothing to read.
    if (known === null || (known !== undefined && old[f.key] === known)) {
      if (stamp != null) nextStat[f.key] = statCache[f.key]!;
      if (known != null) next[f.key] = known;
      fromCache++;
      ms.read += Date.now() - t;
      return;
    }
    const text = f.text();
    if (stamp != null) nextStat[f.key] = [stamp, null, f.until ?? null];
    if (text == null) {
      ms.read += Date.now() - t;
      return;
    }
    // The hash is of the JSON text, before gzip: an unchanged file is never sent again, whatever gzip would produce.
    const hash = createHash("sha256").update(text).digest("hex");
    if (stamp != null) nextStat[f.key]![1] = hash;
    ms.read += Date.now() - t;
    if (old[f.key] === hash) {
      next[f.key] = hash;
      return;
    }
    t = Date.now();
    const body = gzipSync(text, { level: f.gzipLevel ?? GZIP_LEVEL });
    ms.gzip += Date.now() - t;
    t = Date.now();
    if (!dry) await putObject(cfg!, prefix + f.key, body, { "content-type": "application/json; charset=utf-8", "content-encoding": "gzip", "cache-control": f.cache });
    ms.put += Date.now() - t;
    next[f.key] = hash;
    uploaded++;
    bytes += body.length;
    const folder = f.key.includes("/") ? f.key.slice(0, f.key.indexOf("/")) : f.key;
    byFolder.set(folder, (byFolder.get(folder) ?? 0) + 1);
  };
  let failed = 0;
  const tryUpload = async (f: R2File) => {
    try {
      await upload(f);
    } catch (error) {
      if (++failed <= 5) console.error(error instanceof Error ? error.message : error);
    }
  };
  await pool(files.filter((f) => f !== meta), 4, tryUpload);
  // meta.json only when everything behind it is in place; otherwise the next run retries the rest first.
  if (meta && !failed) await tryUpload(meta);
  // History files not due this run stay as they are on R2 (and in the manifest).
  if (!historyDue) for (const [key, hash] of Object.entries(old)) if (key.startsWith("h64/")) next[key] = hash;
  if (!historyDue) for (const [key, entry] of Object.entries(statCache)) if (key.startsWith("h64/")) nextStat[key] = entry;
  // Files that are no longer published (for example compacted early hours): delete them from R2.
  const gone = failed ? [] : Object.keys(old).filter((key) => !(key in next));
  if (!dry) await pool(gone, 8, (key) => deleteObject(cfg!, prefix + key));
  // Keep what was uploaded even after a failure, so the next run only sends the rest.
  const keep = failed ? { ...old, ...next } : next;
  if (!dry) {
    mkdirSync(join(dataDir, "state"), { recursive: true });
    writeFileSync(manifestPath, JSON.stringify(keep));
    // Only hashes of published (or unchanged) files: a failed upload is read and sent again next run.
    for (const key of Object.keys(nextStat)) if (nextStat[key]![1] != null && keep[key] !== nextStat[key]![1]) delete nextStat[key];
    writeFileSync(statPath, JSON.stringify(nextStat));
    if (historyDue && !failed) writeFileSync(historyAtPath, JSON.stringify(Math.floor(now)));
  }
  console.log(`r2${prefix ? ` ${prefix}` : ""}${dry ? " (dry run)" : ""}${historyDue ? "" : " (histories not due)"}: ${Object.keys(next).length} files, ${uploaded} uploaded (${Math.round(bytes / 1024)} KB gzip), ${Object.keys(next).length - uploaded} unchanged, ${gone.length} deleted in ${Math.round((Date.now() - started) / 1000)} s`);
  // h64/ changes every run by design: each of a house's 64 history files gets the new hour (12 houses: 768 files).
  console.log(`r2: ${fromCache} files unchanged by size and time (not read); changed ${[...byFolder].map(([k, n]) => `${k} ${n}`).join(", ") || "nothing"}; read+hash ${Math.round(ms.read / 1000)} s, gzip ${Math.round(ms.gzip / 1000)} s, upload ${Math.round(ms.put / 1000)} s (summed over 4 parallel uploads)`);
  if (failed) {
    console.error(`r2: ${failed} file(s) failed; they are sent again next run`);
    process.exit(1);
  }
}

if (process.argv[1]?.endsWith("r2-publish.ts")) main().catch((error) => {
  console.error(error instanceof Error ? error.message : error);
  process.exit(1);
});
