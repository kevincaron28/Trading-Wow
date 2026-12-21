/**
 * Daily, weekly and monthly market recaps of every house, and the rolling weekly recap of the Market tab.
 *
 *   node collector/recaps.ts <dataDir>        writes weekly/<house>.json and recap/<house>/ (after collector/indexes.ts)
 *
 * Fixed periods (posted to Discord as soon as they are written, collector/discord-recap.ts):
 * - daily: the 24 hours up to 12:00 UTC (13:00 UTC until 21 Dec 2026, dayEnd);
 * - weekly: from one weekly reset of the region to the next (collector/regions.ts WEEKLY_RESET; the US: Tuesday
 *   15:00 UTC). Until December 2026 the weeks ran to Monday 13:00 UTC; those recaps stay as they were (keyed by their
 *   Monday), and the first reset-to-reset week is the first one that starts after the last of them (legacyWeeklyEnd);
 * - monthly: from the 1st of the month 12:00 UTC to the 1st of the next month 12:00 UTC (13:00 UTC until December 2026).
 * A period is written once, by the first run whose latest snapshot reaches its end, and never rewritten: about
 * 12:30 UTC for the daily, and for the weekly the run after the first snapshot taken after the reset (the US: about
 * 15:30 UTC, later when Blizzard's next refresh is late). Hour h counts the snapshot taken between h:00 and h:59, as
 * everywhere in the collector, so a period (start, end] opens and closes on the median of the 7 hourly prices up to
 * its start and end hours, the same rule as the daily's 12:00 UTC. A missing period is backfilled when the history
 * still covers it, at most one per kind and house a run (newest first), so a first run does not hold up the hourly
 * collection. Every number comes from buildRecap
 * (collector/weekly.ts): stored prices only, nothing guessed.
 *
 * recap/<house>/list.json: { v: 1, daily: [key, start, end][], weekly: [...], monthly: [...] }, newest first.
 * recap/<house>/<kind>-<key>.json: one recap (RecapFile). Kept: 60 daily, 52 weekly, 36 monthly.
 */
import { existsSync, mkdirSync, readdirSync, rmSync, writeFileSync } from "node:fs";
import { join } from "node:path";
import { buildRecap, buildWeekly, loadContext, loadHouse, readJson, weeklyLog, type WeeklyFile } from "./weekly.ts";
import { houseArg, lastRebalance, nextRebalance } from "./indexes.ts";
import { REBUILD_RECAPS_PATH, dequeue, queued } from "./queue.ts";
import { REGION_SINCE, isWeeklyReset, lastWeeklyReset, parseRegion, type Region } from "./regions.ts";

const HOUR = 3_600;
export type RecapKind = "daily" | "weekly" | "monthly";
export const KINDS: readonly RecapKind[] = ["daily", "weekly", "monthly"];
/** Until 21 Dec 2026 the daily and monthly periods ended at this UTC hour (the weekly ones at the region's weekly reset). */
export const POST_HOUR_UTC = 13;
/**
 * From the day of DAY_HOUR_FROM on, a day and a month end at this UTC hour: 7 AM in Toronto in winter, so the daily
 * recap and the GoldCandle daily show come out an hour sooner (Kevin, 21 Dec 2026). Recaps already written stay as they
 * were; the first day under the new hour (22 Dec) runs from 21 Dec 13:00 to 22 Dec 12:00 UTC, 23 hours, and the
 * December month from 1 Dec 13:00 to 1 Jan 12:00 UTC.
 */
export const DAY_HOUR_UTC = 12;
export const DAY_HOUR_FROM = "2026-12-22";
/** When the day (or month) that ends on `day` (YYYY-MM-DD) ends: DAY_HOUR_UTC from DAY_HOUR_FROM on, POST_HOUR_UTC before. */
export function dayEnd(day: string): number {
  return Date.UTC(Number(day.slice(0, 4)), Number(day.slice(5, 7)) - 1, Number(day.slice(8, 10)), day >= DAY_HOUR_FROM ? DAY_HOUR_UTC : POST_HOUR_UTC) / 1000;
}
export const KEEP: Record<RecapKind, number> = { daily: 60, weekly: 52, monthly: 36 };
/** How many past periods a run may look back for a missing one (hourly rows are kept 14 days). */
export const LOOKBACK: Record<RecapKind, number> = { daily: 7, weekly: 2, monthly: 1 };
/** No recap ends before WoW Forever's first full week of prices (the first monthly one is November 2026). */
const FIRST_END = Date.UTC(2026, 10, 12) / 1000;

/**
 * Whether a period gets a recap: it ends after FIRST_END and starts no earlier than `since`, when the data directory's
 * region began collecting (collector/regions.ts REGION_SINCE; 0 for the US). Without it, another region's first weeks
 * and months would stay "missing" (no prices to build them from) and the house would be rebuilt every run.
 */
export const recapCovered = (startH: number, endH: number, since = 0): boolean => endH * HOUR > FIRST_END && startH * HOUR >= since;

/** The data directory's region (meta.json `region`; a meta.json without it, or none: the US). */
export function regionOf(dataDir: string): Region {
  try {
    return parseRegion(readJson<{ region?: string }>(join(dataDir, "meta.json")).region);
  } catch {
    return "us";
  }
}

/** The data directory's region start (meta.json `region`; the US, or a meta.json without it: 0). */
export function regionSince(dataDir: string): number {
  return REGION_SINCE[regionOf(dataDir)];
}

/**
 * The end (unix seconds) of the newest weekly recap in the list that does not end at a weekly reset of the region: a
 * week to Monday 13:00 UTC, from before the weeks ran reset to reset. A reset-to-reset week is built only when it starts
 * at or after it, so the two kinds of weeks never overlap (the hours between them are in no weekly recap). 0: none.
 */
export function legacyWeeklyEnd(list: Pick<RecapList, "weekly"> | null | undefined, region: Region = "us"): number {
  let out = 0;
  for (const [, , end] of list?.weekly ?? []) if (!isWeeklyReset(end, region)) out = Math.max(out, end);
  return out;
}

/** The earliest start (unix seconds) a period of this kind may have: `since` (the region's start), and for a week legacyWeeklyEnd. */
export const sinceFor = (kind: RecapKind, since: number, legacyEnd: number): number => (kind === "weekly" ? Math.max(since, legacyEnd) : since);

/** Hours between rolling weekly rebuilds: ROLLING_EVERY_HOURS, or RECAPS_ROLLING_EVERY_H (the other regions use 12, collector/publish-region.sh). */
export function rollingEveryHours(env: NodeJS.ProcessEnv = process.env): number {
  const n = Number(env.RECAPS_ROLLING_EVERY_H);
  return Number.isInteger(n) && n > 0 ? n : ROLLING_EVERY_HOURS;
}

export interface RecapFile extends WeeklyFile {
  kind: RecapKind;
  /** Day the period ends (daily, weekly: "2026-11-30") or month it covers (monthly: "2026-11"). */
  key: string;
  /** Index rebalancing around the period: the last one up to its end and the next one after it. */
  rebalance?: { last: number | null; next: number; quarterly: boolean };
}

export interface RecapList {
  v: 1;
  daily: [string, number, number][];
  weekly: [string, number, number][];
  monthly: [string, number, number][];
}

/**
 * Run one sub-step and log it at once (the collector VM's journal): wall time, CPU time, major page faults (memory read
 * back from swap or disk) and disk reads. CPU time well under the wall time means the step waited (swap, disk, a
 * throttled or shared CPU), not computed.
 */
export function timed<T>(label: string, fn: () => T): T {
  const wall = Date.now();
  const cpu = process.cpuUsage();
  const ru = process.resourceUsage();
  const out = fn();
  const c = process.cpuUsage(cpu);
  const ru2 = process.resourceUsage();
  const rss = Math.round(process.memoryUsage.rss() / 1048576);
  console.log(`${new Date().toISOString().slice(11, 19)} ${label}: ${((Date.now() - wall) / 1000).toFixed(1)} s, cpu ${((c.user + c.system) / 1e6).toFixed(1)} s, major faults ${ru2.majorPageFault - ru.majorPageFault}, disk reads ${ru2.fsRead - ru.fsRead}, rss ${rss} MB`);
  return out;
}

const isoDay = (t: number) => new Date(t * 1000).toISOString().slice(0, 10);

/**
 * The `count` latest periods of a kind that end at or before `untilH` (hour index), newest first:
 * [start hour, end hour, key]. A week runs from one weekly reset of the region to the next and is keyed by the day of
 * the reset that ends it (UTC): the US 2026-12-22 is 15 Dec 15:00 UTC to 22 Dec 15:00 UTC.
 */
export function periods(kind: RecapKind, untilH: number, count: number, region: Region = "us"): [number, number, string][] {
  const out: [number, number, string][] = [];
  const t = untilH * HOUR;
  const d = new Date(t * 1000);
  if (kind === "monthly") {
    const y = d.getUTCFullYear();
    let m = d.getUTCMonth();
    const first = (mm: number) => dayEnd(isoDay(Date.UTC(y, mm, 1) / 1000));
    if (first(m) > t) m--;
    for (let i = 0; i < count; i++, m--) {
      const start = first(m - 1);
      out.push([start / HOUR, first(m) / HOUR, new Date(start * 1000).toISOString().slice(0, 7)]);
    }
    return out;
  }
  if (kind === "daily") {
    let day = isoDay(t);
    if (dayEnd(day) > t) day = isoDay(t - 86_400);
    for (let i = 0; i < count; i++) {
      const before = isoDay(dayEnd(day) - 86_400);
      out.push([dayEnd(before) / HOUR, dayEnd(day) / HOUR, day]);
      day = before;
    }
    return out;
  }
  const len = 7 * 86_400;
  let end = lastWeeklyReset(t, region);
  for (let i = 0; i < count; i++, end -= len) out.push([(end - len) / HOUR, end / HOUR, isoDay(end)]);
  return out;
}

/** The period's recap with its kind, key and index rebalancing dates. */
export function finishRecap(file: WeeklyFile, kind: RecapKind, key: string): RecapFile {
  const next = nextRebalance(file.end);
  return { ...file, kind, key, rebalance: { last: lastRebalance(file.end), next: next.at, quarterly: next.quarterly } };
}

/** Add a period to the list (newest first, no duplicates) and return the keys dropped beyond KEEP. */
export function addToList(list: RecapList, kind: RecapKind, entry: [string, number, number]): string[] {
  const rows = list[kind].filter(([k]) => k !== entry[0]);
  rows.push(entry);
  rows.sort((a, b) => b[2] - a[2]);
  list[kind] = rows.slice(0, KEEP[kind]);
  return rows.slice(KEEP[kind]).map(([k]) => k);
}

/** A house queued for a rebuild (collector/queue.ts) builds more recaps until this many seconds have passed. */
export const REBUILD_SECONDS = Number(process.env.RECAPS_REBUILD_SECONDS ?? 120);

/** The Market tab's rolling weekly recap is refreshed at least this often (hours). */
export const ROLLING_EVERY_HOURS = 6;

/**
 * Since when a house's recaps are due (unix seconds), or null when nothing is: a fixed period (daily, weekly, monthly)
 * that ended without a recap is due since its end, the rolling weekly since it fell ROLLING_EVERY_HOURS behind the
 * latest snapshot. Cheap: reads three small files (meta.json, weekly/<house>.json, list.json), no history.
 */
export function recapsDueSince(dataDir: string, house: number, snapshotH: number, since = 0, rollingH = rollingEveryHours(), region: Region = regionOf(dataDir)): number | null {
  const due: number[] = [];
  const weeklyPath = join(dataDir, "weekly", `${house}.json`);
  if (!existsSync(weeklyPath)) due.push(snapshotH * HOUR);
  else {
    const end = readJson<{ end?: number }>(weeklyPath).end ?? 0;
    if (snapshotH * HOUR - end >= rollingH * HOUR) due.push(end + rollingH * HOUR);
  }
  const dir = join(dataDir, "recap", String(house));
  const listPath = join(dir, "list.json");
  const legacyEnd = existsSync(listPath) ? legacyWeeklyEnd(readJson<RecapList>(listPath), region) : 0;
  for (const kind of KINDS) {
    const from = sinceFor(kind, since, legacyEnd);
    for (const [startH, endH, key] of periods(kind, snapshotH, LOOKBACK[kind], region)) if (recapCovered(startH, endH, from) && !existsSync(join(dir, `${kind}-${key}.json`))) due.push(endH * HOUR);
  }
  return due.length ? Math.min(...due) : null;
}

/** Whether a house needs its recaps now (recapsDueSince). */
export function recapsDue(dataDir: string, house: number, snapshotH: number, since = 0, region: Region = regionOf(dataDir)): boolean {
  return recapsDueSince(dataDir, house, snapshotH, since, rollingEveryHours(), region) != null;
}

/**
 * The recaps backlog over all houses (`--pending`, collector/publish.sh, for status.json): how many houses have recaps
 * due (or are queued for a rebuild, collector/queue.ts), and since when the oldest is due.
 */
export function recapsBacklog(dataDir: string): { pending: number; oldestDue: number | null } {
  const houses = readJson<{ houses: { id: number; snapshot: number }[] }>(join(dataDir, "meta.json")).houses;
  const rebuild = queued(dataDir, REBUILD_RECAPS_PATH);
  let pending = 0;
  let oldestDue: number | null = null;
  const region = regionOf(dataDir);
  const start = REGION_SINCE[region];
  for (const { id, snapshot } of houses) {
    let since = recapsDueSince(dataDir, id, Math.floor(snapshot / HOUR), start, rollingEveryHours(), region);
    if (since == null && rebuild.has(id)) since = snapshot;
    if (since == null) continue;
    pending++;
    oldestDue = Math.min(oldestDue ?? since, since);
  }
  return { pending, oldestDue };
}

function main(): void {
  const dataDir = process.argv[2]!;
  if (process.argv.includes("--pending")) {
    console.log(JSON.stringify(recapsBacklog(dataDir)));
    return;
  }
  // --if-due (collector/publish.sh): only the houses whose recaps are due; the collector VM has little memory, and
  // rebuilding a house's recaps holds about twice its history.
  const ifDue = process.argv.includes("--if-due");
  const ctx = loadContext(dataDir);
  const snapshots = new Map(readJson<{ houses: { id: number; snapshot: number }[] }>(join(dataDir, "meta.json")).houses.map((h) => [h.id, h.snapshot]));
  mkdirSync(join(dataDir, "weekly"), { recursive: true });
  const only = houseArg(process.argv);
  const region = regionOf(dataDir);
  const since = REGION_SINCE[region];
  // --max-new N (collector/publish.sh: 1): at most N missing periods built per house a run, newest daily first, so a
  // catch-up spreads over several runs on the slow collector VM instead of outgrowing the run's time.
  const maxArg = process.argv.indexOf("--max-new");
  const maxNew = maxArg > 0 ? Number(process.argv[maxArg + 1]) : Infinity;
  // Houses whose prices were corrected (collector/rescale-filled.ts): due now, and past --max-new they keep rebuilding
  // the recaps it deleted while REBUILD_SECONDS last, so the recap list points at a missing file for as few runs as
  // the run's time allows.
  const rebuild = queued(dataDir, REBUILD_RECAPS_PATH);
  for (const { id: house, faction } of ctx.houses) {
    if (only != null && house !== only) continue;
    const all = rebuild.has(house);
    if (ifDue && !all && !recapsDue(dataDir, house, Math.floor((snapshots.get(house) ?? 0) / HOUR), since, region)) {
      console.log(`recaps ${house}: nothing due`);
      continue;
    }
    const started = Date.now();
    const dir = join(dataDir, "recap", String(house));
    mkdirSync(dir, { recursive: true });
    const listPath = join(dir, "list.json");
    const list: RecapList = existsSync(listPath) ? readJson<RecapList>(listPath) : { v: 1, daily: [], weekly: [], monthly: [] };
    // The latest snapshot of the house (meta.json), as buildWeekly's end: the hour the periods are counted to.
    const snapshotH = Math.floor((snapshots.get(house) ?? 0) / HOUR);
    const legacyEnd = legacyWeeklyEnd(list, region);
    const missing = KINDS.flatMap((kind) => {
      const p = periods(kind, snapshotH, LOOKBACK[kind], region).find(([startH, endH, key]) => recapCovered(startH, endH, sinceFor(kind, since, legacyEnd)) && !existsSync(join(dir, `${kind}-${key}.json`)));
      return p ? [{ kind, p }] : [];
    });
    // With --max-new (the VM), a run builds at most that many missing periods and nothing else: the rolling weekly
    // waits for a run with no period missing. Loading a house and each build take minutes on the VM.
    const todo = missing.slice(0, maxNew);
    const rolling = !Number.isFinite(maxNew) || todo.length < maxNew;
    console.log(`recaps ${house}: ${missing.length ? `missing ${missing.map(({ kind, p }) => `${kind} ${p[2]}`).join(", ")}` : "no period missing"}; building ${[...todo.map(({ kind, p }) => `${kind} ${p[2]}`), ...(rolling ? ["rolling weekly"] : [])].join(", ") || "nothing"}`);
    const input = timed(`recaps ${house}: load`, () => loadHouse(dataDir, ctx, house, faction));
    let weekly: WeeklyFile | null = null;
    if (rolling) {
      weekly = timed(`recaps ${house}: rolling weekly`, () => buildWeekly(input));
      if (weekly) writeFileSync(join(dataDir, "weekly", `${house}.json`), JSON.stringify(weekly));
    }
    const made: string[] = [];
    // A house queued by collector/rescale-filled.ts also rebuilds the other recaps it deleted, past --max-new, while
    // REBUILD_SECONDS last (collector/publish.sh gives 0 when the run is short of time); the rest waits for the next run
    // (the house stays queued), so the run's time limit never kills a rebuild halfway.
    const extra = all ? KINDS.flatMap((kind) => periods(kind, snapshotH, LOOKBACK[kind], region).filter(([startH, endH, key]) => recapCovered(startH, endH, sinceFor(kind, since, legacyEnd)) && !existsSync(join(dir, `${kind}-${key}.json`))).map((p) => ({ kind, p }))).filter((m) => !todo.some((t) => t.kind === m.kind && t.p[2] === m.p[2])) : [];
    let left = 0;
    for (const [i, { kind, p }] of [...todo, ...extra].entries()) {
      if (i >= todo.length && Date.now() - started > REBUILD_SECONDS * 1000) {
        left = todo.length + extra.length - i;
        break;
      }
      const [startH, endH, key] = p;
      const file = timed(`recaps ${house}: ${kind} ${key}`, () => buildRecap(input, startH, endH));
      if (!file) continue;
      writeFileSync(join(dir, `${kind}-${key}.json`), JSON.stringify(finishRecap(file, kind, key)));
      for (const old of addToList(list, kind, [key, startH * HOUR, endH * HOUR])) rmSync(join(dir, `${kind}-${old}.json`), { force: true });
      made.push(`${kind} ${key}`);
    }
    // Files no longer in the list (pruned) are removed, so R2 deletes them too.
    const listed = new Set(KINDS.flatMap((k) => list[k].map(([key]) => `${k}-${key}.json`)));
    for (const f of readdirSync(dir)) if (f !== "list.json" && f.endsWith(".json") && !listed.has(f)) rmSync(join(dir, f), { force: true });
    writeFileSync(listPath, JSON.stringify(list));
    if (all && !left) dequeue(dataDir, REBUILD_RECAPS_PATH, house);
    console.log(`recaps ${house}: weekly ${weekly ? weeklyLog(weekly) : "not rebuilt"}; new ${made.length ? made.join(", ") : "none"}${left ? `; ${left} left for the next run` : ""} (${Date.now() - started} ms)`);
  }
}

if (process.argv[1]?.endsWith("recaps.ts")) main();
