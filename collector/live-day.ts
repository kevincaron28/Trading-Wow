/**
 * The last 24 hours for the daily and raid prep shows, up to the newest snapshot (Kevin, 24 Dec 2026: "move all three but
 * make sure information doesnt start stalle to long").
 *
 *   node collector/live-day.ts <dataDir> <key> <outFile> [--now <ISO time>]
 *
 * The published daily recap ends at 12:00 UTC (7 AM in Toronto). A show made in the afternoon or evening would air prices ten
 * hours old, so it reads this instead: the same recap, with the same rules (buildRecap), over the 24 hours that end at the
 * newest snapshot, built on the show's own runner from the public data branch when the show starts. The collector VM and the
 * published recaps (app, Discord, podcasts) are untouched, and nothing is uploaded to the app's data.
 *
 * <key> is the show's day in Toronto (2026-12-25); the file carries `live: true`. Exit codes: 0 written, 3 not ready (the
 * newest prices are too old), anything else an error.
 */
import { writeFileSync } from "node:fs";
import { join } from "node:path";
import { buildRecap, loadContext, loadHouse, readJson, weeklyLog } from "./weekly.ts";
import { finishRecap, type RecapFile } from "./recaps.ts";

const HOUR = 3_600;
export const HOUSE = 113;
export const DAY_HOURS = 24;
/** Prices older than this never start a show (media/live_day.py MAX_AGE_H). */
export const MAX_AGE_H = 3;

export interface LiveRecap extends RecapFile {
  live: true;
}

/** The hour the day ends at: the newest one both the prices and the indexes have, or null when that is too old. */
export function liveEnd(snapshotH: number, indexH: number, nowH: number): number | null {
  const end = Math.min(snapshotH, indexH);
  return end > 0 && end <= nowH && nowH - end <= MAX_AGE_H ? end : null;
}

function main(): void {
  const [dataDir, key, out] = process.argv.slice(2);
  if (!dataDir || !out || !/^\d{4}-\d{2}-\d{2}$/.test(key ?? "")) throw new Error("usage: live-day.ts <dataDir> <key> <outFile>");
  const at = process.argv.indexOf("--now");
  const now = at > 0 ? Date.parse(process.argv[at + 1]!) / 1000 : Date.now() / 1000;
  const ctx = loadContext(dataDir);
  const house = readJson<{ houses: { id: number; faction: string; snapshot: number }[] }>(join(dataDir, "meta.json")).houses.find((h) => h.id === HOUSE);
  if (!house) throw new Error(`house ${HOUSE} is not in meta.json`);
  const input = loadHouse(dataDir, ctx, HOUSE, house.faction);
  const snapshotH = Math.floor(house.snapshot / HOUR);
  const endH = liveEnd(snapshotH, input.indexes.gl100?.hourly.at(-1)?.[0] ?? 0, now / HOUR);
  if (endH === null) {
    console.log(`live day ${key} not ready: the newest prices are from ${new Date(house.snapshot * 1000).toISOString()}`);
    process.exitCode = 3;
    return;
  }
  const file = buildRecap(input, endH - DAY_HOURS, endH);
  if (!file) throw new Error("no prices for the day");
  const recap: LiveRecap = { ...finishRecap(file, "daily", key!), live: true };
  writeFileSync(out, JSON.stringify(recap));
  console.log(`live day ${key}, to ${new Date(endH * HOUR * 1000).toISOString()}: ${weeklyLog(file)}`);
}

if (process.argv[1]?.endsWith("live-day.ts")) main();
