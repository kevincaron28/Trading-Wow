/**
 * The week for the two weekly shows, closed early on Tuesday (Kevin, 24 Dec 2026: "make weekly finish earlier on Tuesdays
 * instead? in best world we get them during patch server downtime").
 *
 *   node collector/weekly-early.ts <dataDir> <key> <outFile> [--now <ISO time>]
 *
 * The weekly recap of the app, Discord, the podcasts and the economy page runs from one US weekly reset to the next
 * (Tuesday 15:00 UTC, collector/recaps.ts) and is written after the servers are back. A show takes one and a half to three
 * hours to render, so one made from it is always late for the maintenance (Tuesday 10 to 11 AM Toronto). This builds the
 * same recap, with the same rules (buildRecap), over the 7 days up to Tuesday EARLY_HOUR (6 AM in Toronto, summer and
 * winter), on the show's own runner from the public data branch. Always 168 hours, so weeks compare with each other. The
 * collector VM, the published recaps and the other regions are untouched, and nothing is uploaded to the app's data.
 *
 * <key> is the reset day (2026-12-29), as for the published recap; the file carries `early: true`. Exit codes: 0 written,
 * 3 not ready yet (the snapshot of the closing hour isn't in the data), anything else an error.
 */
import { writeFileSync } from "node:fs";
import { join } from "node:path";
import { buildRecap, loadContext, loadHouse, readJson, WEEK_HOURS, weeklyLog } from "./weekly.ts";
import { finishRecap, type RecapFile } from "./recaps.ts";

const HOUR = 3_600;
export const HOUSE = 113;
/** The early week ends at this hour in Toronto on the reset day (media/release.py WEEKLY_END_HOUR). */
export const EARLY_HOUR = 6;
const TORONTO = new Intl.DateTimeFormat("en-US", { timeZone: "America/Toronto", hour: "numeric", hourCycle: "h23" });
/** When Blizzard's refresh is late, the newest prices are used from this long after the end, if not older than LATE_MAX_H. */
export const LATE_AFTER_H = 1;
/** buildRecap leaves out an index whose last value is more than 3 hours before the end, so nothing older is accepted. */
export const LATE_MAX_H = 3;

export interface EarlyRecap extends RecapFile {
  early: true;
}

/** End of the early week keyed `key`, unix seconds. */
export function earlyEnd(key: string): number {
  if (!/^\d{4}-\d{2}-\d{2}$/.test(key)) throw new Error(`bad key ${key}`);
  const t = Date.parse(`${key}T00:00:00Z`) / 1000;
  if (!Number.isFinite(t) || new Date(t * 1000).getUTCDay() !== 2) throw new Error(`${key} is not a reset day (Tuesday)`);
  // Toronto is 5 hours behind UTC in winter, 4 in summer.
  for (const behind of [5, 4]) {
    const end = t + (EARLY_HOUR + behind) * HOUR;
    if (Number(TORONTO.format(end * 1000)) === EARLY_HOUR) return end;
  }
  throw new Error(`no ${EARLY_HOUR}:00 in Toronto on ${key}`);
}

/** Whether the week can be built: "" or why not yet. Hours are hour indexes (unix hours). */
export function notReady(endH: number, snapshotH: number, indexH: number, nowH: number): string {
  const have = Math.min(snapshotH, indexH);
  if (have >= endH) return "";
  if (nowH >= endH + LATE_AFTER_H && have >= endH - LATE_MAX_H) return "";
  return `the newest prices are ${endH - have} h before the week's end`;
}

function main(): void {
  const [dataDir, key, out] = process.argv.slice(2);
  if (!dataDir || !key || !out) throw new Error("usage: weekly-early.ts <dataDir> <key> <outFile>");
  const at = process.argv.indexOf("--now");
  const now = at > 0 ? Date.parse(process.argv[at + 1]!) / 1000 : Date.now() / 1000;
  const endH = earlyEnd(key) / HOUR;
  const ctx = loadContext(dataDir);
  const house = readJson<{ houses: { id: number; faction: string; snapshot: number }[] }>(join(dataDir, "meta.json")).houses.find((h) => h.id === HOUSE);
  if (!house) throw new Error(`house ${HOUSE} is not in meta.json`);
  const input = loadHouse(dataDir, ctx, HOUSE, house.faction);
  const indexH = input.indexes.gl100?.hourly.at(-1)?.[0] ?? 0;
  const why = notReady(endH, Math.floor(house.snapshot / HOUR), indexH, now / HOUR);
  if (why) {
    console.log(`weekly ${key} not ready: ${why}`);
    process.exitCode = 3;
    return;
  }
  const file = buildRecap(input, endH - WEEK_HOURS, endH);
  if (!file) throw new Error("no prices for the week");
  const recap: EarlyRecap = { ...finishRecap(file, "weekly", key), early: true };
  writeFileSync(out, JSON.stringify(recap));
  console.log(`weekly ${key} (early): ${weeklyLog(file)}`);
}

if (process.argv[1]?.endsWith("weekly-early.ts")) main();
