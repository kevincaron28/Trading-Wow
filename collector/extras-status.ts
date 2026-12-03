/**
 * status.json at the root of the published data: whether the extras (indexes, recaps) keep up with the prices.
 *
 *   node collector/extras-status.ts <dataDir> prices                              (collector/publish.sh, with the prices)
 *   node collector/extras-status.ts <dataDir> <indexesOk 1|0> <recapsOk 1|0>     (collector/publish.sh, with the extras)
 *
 * Written with the prices too (only `prices` changes then): a run that dies before its extras are published still
 * shows the indexes and recaps falling behind the prices.
 *
 * { v, prices, indexes: { ok, failedRuns }, recaps: { ok, failedRuns } }: `prices` is meta.json's `updated`, `ok` the
 * last run in which every house succeeded (unix seconds), `failedRuns` how many runs in a row had a house fail. The
 * previous values come from the published status.json (the data checkout is reset to it at the start of each run).
 * The Collector watchdog (.github/workflows/collector-watchdog.yml) reads it: see `extrasProblem`.
 */
import { existsSync, readFileSync, writeFileSync } from "node:fs";
import { join } from "node:path";

export interface StepStatus { ok: number; failedRuns: number }
export interface ExtrasStatus { v: 1; prices: number; indexes: StepStatus; recaps: StepStatus }

/** Alert when a step failed this many runs in a row, or is this far behind the prices. */
export const MAX_FAILED_RUNS = 2;
export const MAX_BEHIND_SECONDS = 2 * 3600;

export function nextStatus(prev: ExtrasStatus | null, prices: number, now: number, indexesOk: boolean, recapsOk: boolean): ExtrasStatus {
  const step = (old: StepStatus | undefined, ok: boolean): StepStatus => (ok ? { ok: now, failedRuns: 0 } : { ok: old?.ok ?? 0, failedRuns: (old?.failedRuns ?? 0) + 1 });
  return { v: 1, prices, indexes: step(prev?.indexes, indexesOk), recaps: step(prev?.recaps, recapsOk) };
}

/** What is wrong with the extras, or null. */
export function extrasProblem(s: ExtrasStatus): string | null {
  const problems: string[] = [];
  for (const name of ["indexes", "recaps"] as const) {
    const st = s[name];
    if (st.failedRuns >= MAX_FAILED_RUNS) problems.push(`${name} failed ${st.failedRuns} runs in a row`);
    else if (s.prices - st.ok > MAX_BEHIND_SECONDS) problems.push(`${name} are ${Math.round((s.prices - st.ok) / 3600)} hours behind the prices`);
  }
  return problems.length ? problems.join("; ") : null;
}

/** The status with new prices only: the extras' last successes and failed runs are kept. */
export function withPrices(prev: ExtrasStatus | null, prices: number): ExtrasStatus {
  return { v: 1, prices, indexes: prev?.indexes ?? { ok: 0, failedRuns: 0 }, recaps: prev?.recaps ?? { ok: 0, failedRuns: 0 } };
}

function main(): void {
  const [dataDir, indexesOk, recapsOk] = process.argv.slice(2);
  const path = join(dataDir!, "status.json");
  const prev = existsSync(path) ? (JSON.parse(readFileSync(path, "utf8")) as ExtrasStatus) : null;
  const prices = (JSON.parse(readFileSync(join(dataDir!, "meta.json"), "utf8")) as { updated: number }).updated;
  if (indexesOk === "prices") {
    // Before the first success, the extras count from now (a fresh status.json is not "behind" from 1970).
    const next = withPrices(prev ?? nextStatus(null, prices, prices, true, true), prices);
    writeFileSync(path, JSON.stringify(next));
    return;
  }
  const next = nextStatus(prev, prices, Math.floor(Date.now() / 1000), indexesOk === "1", recapsOk === "1");
  writeFileSync(path, JSON.stringify(next));
  const problem = extrasProblem(next);
  console.log(`status: indexes ${indexesOk === "1" ? "ok" : "FAILED"}, recaps ${recapsOk === "1" ? "ok" : "FAILED"}${problem ? ` (${problem})` : ""}`);
}

if (process.argv[1]?.endsWith("extras-status.ts")) main();
