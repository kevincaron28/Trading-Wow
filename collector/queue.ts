/**
 * Houses queued for a one-time rebuild after their prices were corrected (collector/rescale-filled.ts), kept in the
 * collector's private state/ (never published, survives the reset to the published data at each run). A house leaves
 * its queue only once its rebuild succeeded, so a failed or skipped run retries it.
 *   state/reprice-indexes.json  read by collector/indexes.ts
 *   state/rebuild-recaps.json   read by collector/recaps.ts
 * Format: { houses: { "<house id>": [corrected hour indexes] } }.
 */
import { existsSync, mkdirSync, readFileSync, renameSync, writeFileSync } from "node:fs";
import { join } from "node:path";

export const REPRICE_INDEXES_PATH = ["state", "reprice-indexes.json"] as const;
export const REBUILD_RECAPS_PATH = ["state", "rebuild-recaps.json"] as const;

type Queue = { houses: Record<string, number[]> };
const read = (file: string): Queue => (existsSync(file) ? (JSON.parse(readFileSync(file, "utf8")) as Queue) : { houses: {} });
function write(file: string, q: Queue): void {
  mkdirSync(join(file, ".."), { recursive: true });
  writeFileSync(`${file}.tmp`, JSON.stringify(q));
  renameSync(`${file}.tmp`, file);
}

/** Add houses to a queue file ({ houses: { id: filled hours } }) read by indexes.ts or recaps.ts. */
export function queueHouses(path: string, add: Record<string, number[]>): void {
  const q = read(path);
  for (const [house, hours] of Object.entries(add)) q.houses[house] = [...new Set([...(q.houses[house] ?? []), ...hours])].sort((a, b) => a - b);
  write(path, q);
}

/** The queued houses of a queue file (empty without one). */
export function queued(dataDir: string, path: readonly string[]): Map<number, Set<number>> {
  const q = read(join(dataDir, ...path));
  return new Map(Object.entries(q.houses).map(([h, hours]) => [Number(h), new Set(hours)]));
}

/** Remove a house from a queue file once its rebuild succeeded. */
export function dequeue(dataDir: string, path: readonly string[], house: number): void {
  const file = join(dataDir, ...path);
  if (!existsSync(file)) return;
  const q = read(file);
  if (!(String(house) in q.houses)) return;
  delete q.houses[String(house)];
  write(file, q);
}

