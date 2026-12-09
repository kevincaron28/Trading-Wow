/**
 * status.json at the root of the published data: whether the extras (indexes, recaps) keep up with the prices.
 *
 *   node collector/extras-status.ts <dataDir> prices                                  (collector/publish.sh, with the prices)
 *   node collector/extras-status.ts <dataDir> <indexesOk 1|0> <recapsProgress 1|0> '<backlog JSON>'   (with the extras)
 *   node collector/extras-status.ts <dataDir> heartbeat                               (a run with nothing new to publish)
 *
 * Written with the prices too (only `prices` changes then): a run that dies before its extras are published still
 * shows the indexes and recaps falling behind the prices.
 *
 * { v, prices, indexes: { ok, failedRuns }, recaps: { ok, failedRuns, pending, oldestDue, ran } }: `prices` is
 * meta.json's `updated`, `ok` the last run in which the step was complete (every house done; for recaps, nothing left
 * pending). Indexes: `failedRuns` counts the runs in a row with a house failing. Recaps (since 3 Dec 2026) work through
 * a backlog a few houses a run on the collector VM (collector/publish.sh): a run that builds some of it is "behind", not
 * failed; `failedRuns` counts the runs in a row that had recaps pending and built none, `pending` how many houses still
 * have recaps due, `oldestDue` since when the oldest is due (collector/recaps.ts recapsBacklog), `ran` the last run that
 * reached the recaps. The previous values come from the published status.json (the data checkout is reset to it at the
 * start of each run). The Collector watchdog (.github/workflows/collector-watchdog.yml) reads it: see `extrasProblem`.
 *
 * The collector's heartbeat (since 5 Dec 2026, audit S4): every mode also writes `run`, when a collector run last
 * finished collecting (unix seconds), and `snapshot`, the newest auction house snapshot it holds (meta.json houses).
 * A run that finds nothing new from Blizzard publishes status.json alone (collector/publish.sh), so `run` moves every
 * hour while the collector is alive, even on nights Blizzard does not refresh. The outside uptime check (Guilded repo,
 * scripts/external-uptime.mjs) and the Collector watchdog read it: see `heartbeatProblem`.
 */
import { existsSync, readFileSync, statfsSync, writeFileSync } from "node:fs";
import { join } from "node:path";

export interface StepStatus { ok: number; failedRuns: number }
export interface RecapsStatus extends StepStatus { pending?: number; oldestDue?: number | null; ran?: number }
/**
 * The collector VM's health (since 9 Dec 2026): disk use of the data's filesystem, the data checkout's .git size and how
 * long the last price step took. On 8 Dec 2026 a 34 GB .git filled the disk to 95%, the VM swapped, the prices took 26
 * of the run's 30 minutes and the indexes and recaps ran out of time: `vmProblem` warns well before that.
 */
export interface VmStatus { diskUsedPct?: number; diskFreeMb?: number; gitMb?: number; pricesS?: number }
export interface ExtrasStatus { v: 1; prices: number; indexes: StepStatus; recaps: RecapsStatus; run?: number; snapshot?: number; vm?: VmStatus }
/** What a run did with the recaps: built at least one due house (`progress`), and the backlog it left. */
export interface RecapsRun { progress: boolean; pending: number; oldestDue: number | null }

/** Alert when indexes failed (or recaps made no progress) this many runs in a row, or are this far behind the prices. */
export const MAX_FAILED_RUNS = 2;
export const MAX_BEHIND_SECONDS = 2 * 3600;
/** Alert when a recap has been due this long (a backlog that never clears). */
export const MAX_BACKLOG_SECONDS = 48 * 3600;
/** Alert when no collector run has finished for this long: the timer starts one an hour, a run takes up to 40 minutes. */
export const MAX_RUN_AGE_SECONDS = 3 * 3600;
/** Alert when the newest snapshot is this old: Blizzard skips some nights, but never half a day (12 h, like the outside check). */
export const MAX_SNAPSHOT_AGE_SECONDS = 12 * 3600;
/** Warn when the disk is this full or has less free space, the data .git is this big, or the prices take this long. */
export const MAX_DISK_USED_PCT = 85;
export const MIN_DISK_FREE_MB = 4096;
export const MAX_GIT_MB = 4096;
export const MAX_PRICES_SECONDS = 20 * 60;

/** What is wrong with the collector VM, or null (a status.json without `vm` is not judged). */
export function vmProblem(s: Pick<ExtrasStatus, "vm">): string | null {
  const vm = s.vm;
  if (!vm) return null;
  const problems: string[] = [];
  const gb = (mb: number) => (mb / 1024).toFixed(1);
  if ((vm.diskUsedPct != null && vm.diskUsedPct >= MAX_DISK_USED_PCT) || (vm.diskFreeMb != null && vm.diskFreeMb < MIN_DISK_FREE_MB)) {
    problems.push(`collector disk ${vm.diskUsedPct ?? "?"}% full (${vm.diskFreeMb != null ? gb(vm.diskFreeMb) : "?"} GB free)`);
  }
  if (vm.gitMb != null && vm.gitMb > MAX_GIT_MB) problems.push(`the data .git is ${gb(vm.gitMb)} GB (should be under 1 GB)`);
  if (vm.pricesS != null && vm.pricesS > MAX_PRICES_SECONDS) {
    problems.push(`the prices took ${Math.round(vm.pricesS / 60)} minutes of the 30-minute run (indexes and recaps may run out of time)`);
  }
  return problems.length ? problems.join("; ") : null;
}

/** This run's VM measures: disk from the filesystem, .git size and price time from collector/publish.sh's environment. */
export function measureVm(dataDir: string, prev: VmStatus | undefined, env: NodeJS.ProcessEnv): VmStatus {
  const vm: VmStatus = { ...prev };
  try {
    const fs = statfsSync(dataDir);
    const total = fs.blocks * fs.bsize;
    const free = fs.bavail * fs.bsize;
    if (total > 0) {
      vm.diskFreeMb = Math.round(free / 2 ** 20);
      vm.diskUsedPct = Math.round((1 - free / total) * 100);
    }
  } catch {
    // statfs unavailable: keep the previous values.
  }
  const num = (v: string | undefined) => (v && /^\d+$/.test(v) ? Number(v) : undefined);
  const git = num(env.GOBLIN_GIT_MB);
  const prices = num(env.GOBLIN_PRICES_S);
  if (git != null) vm.gitMb = git;
  if (prices != null) vm.pricesS = prices;
  return vm;
}

export function nextStatus(prev: ExtrasStatus | null, prices: number, now: number, indexesOk: boolean, recaps: RecapsRun): ExtrasStatus {
  const old = prev?.indexes;
  const indexes = indexesOk ? { ok: now, failedRuns: 0 } : { ok: old?.ok ?? 0, failedRuns: (old?.failedRuns ?? 0) + 1 };
  const r = prev?.recaps;
  const rest = { pending: recaps.pending, oldestDue: recaps.oldestDue, ran: now };
  const next: RecapsStatus =
    recaps.pending === 0
      ? { ok: now, failedRuns: 0, ...rest }
      : { ok: r?.ok ?? 0, failedRuns: recaps.progress ? 0 : (r?.failedRuns ?? 0) + 1, ...rest };
  return { v: 1, prices, indexes, recaps: next };
}

/** What is wrong with the extras, or null. */
export function extrasProblem(s: ExtrasStatus): string | null {
  const problems: string[] = [];
  const hours = (t: number) => Math.round((s.prices - t) / 3600);
  const ix = s.indexes;
  if (ix.failedRuns >= MAX_FAILED_RUNS) problems.push(`indexes failed ${ix.failedRuns} runs in a row`);
  else if (s.prices - ix.ok > MAX_BEHIND_SECONDS) problems.push(`indexes are ${hours(ix.ok)} hours behind the prices`);
  const r = s.recaps;
  if (r.ran == null) {
    // status.json from before 3 Dec 2026 (no backlog fields): the old rule.
    if (r.failedRuns >= MAX_FAILED_RUNS) problems.push(`recaps failed ${r.failedRuns} runs in a row`);
    else if (s.prices - r.ok > MAX_BEHIND_SECONDS) problems.push(`recaps are ${hours(r.ok)} hours behind the prices`);
  } else if (r.failedRuns >= MAX_FAILED_RUNS) problems.push(`recaps made no progress ${r.failedRuns} runs in a row (${r.pending ?? "?"} houses pending)`);
  else if (r.pending && r.oldestDue != null && s.prices - r.oldestDue > MAX_BACKLOG_SECONDS) problems.push(`recaps backlog: ${r.pending} houses pending, the oldest due ${hours(r.oldestDue)} hours ago`);
  else if (s.prices - r.ran > MAX_BEHIND_SECONDS) problems.push(`recaps have not run for ${hours(r.ran)} hours`);
  return problems.length ? problems.join("; ") : null;
}

/**
 * What is wrong with the collector's heartbeat, or null: no run finished for MAX_RUN_AGE_SECONDS (the collector is dead
 * or failing every run), or the newest snapshot is older than MAX_SNAPSHOT_AGE_SECONDS (runs finish but store nothing,
 * for example every house refused). A status.json from before the heartbeat (no `run`) is not judged.
 */
export function heartbeatProblem(s: Pick<ExtrasStatus, "run" | "snapshot">, now: number): string | null {
  if (s.run == null) return null;
  const hours = (t: number) => Math.round((now - t) / 3600);
  if (now - s.run > MAX_RUN_AGE_SECONDS) return `no collector run has finished for ${hours(s.run)} hours`;
  if (s.snapshot != null && now - s.snapshot > MAX_SNAPSHOT_AGE_SECONDS) return `the newest auction snapshot is ${hours(s.snapshot)} hours old`;
  return null;
}

/** The heartbeat fields: this run, and the newest house snapshot in meta.json. */
export function withHeartbeat(s: ExtrasStatus, now: number, houses: { snapshot?: number }[]): ExtrasStatus {
  const snapshot = Math.max(0, ...houses.map((h) => h.snapshot ?? 0));
  return { ...s, run: now, ...(snapshot ? { snapshot } : {}) };
}

/** The status with new prices only: the extras' last successes and failed runs are kept. */
export function withPrices(prev: ExtrasStatus | null, prices: number): ExtrasStatus {
  return { ...prev, v: 1, prices, indexes: prev?.indexes ?? { ok: 0, failedRuns: 0 }, recaps: prev?.recaps ?? { ok: 0, failedRuns: 0 } };
}

function main(): void {
  const [dataDir, indexesOk, recapsProgress, backlog] = process.argv.slice(2);
  const path = join(dataDir!, "status.json");
  const prev = existsSync(path) ? (JSON.parse(readFileSync(path, "utf8")) as ExtrasStatus) : null;
  const meta = JSON.parse(readFileSync(join(dataDir!, "meta.json"), "utf8")) as { updated: number; houses?: { snapshot?: number }[] };
  const prices = meta.updated;
  const now = Math.floor(Date.now() / 1000);
  const vm = measureVm(dataDir!, prev?.vm, process.env);
  const write = (s: ExtrasStatus) => writeFileSync(path, JSON.stringify({ ...withHeartbeat(s, now, meta.houses ?? []), vm }));
  // Before the first success, the extras count from now (a fresh status.json is not "behind" from 1970).
  const first = () => nextStatus(null, prices, prices, true, { progress: true, pending: 0, oldestDue: null });
  if (indexesOk === "heartbeat") {
    // Nothing new to publish: the published prices stay as they are, only the heartbeat moves.
    write(prev ?? first());
    return;
  }
  if (indexesOk === "prices") {
    write(withPrices(prev ?? first(), prices));
    return;
  }
  // Without a readable backlog, a run that built nothing counts as no progress with something pending.
  let left: { pending?: number; oldestDue?: number | null } = {};
  try {
    left = JSON.parse(backlog ?? "{}") as typeof left;
  } catch {
    left = {};
  }
  const run: RecapsRun = { progress: recapsProgress === "1", pending: left.pending ?? 1, oldestDue: left.oldestDue ?? null };
  const next = nextStatus(prev, prices, now, indexesOk === "1", run);
  write(next);
  const problem = extrasProblem(next);
  const recaps = run.pending === 0 ? "ok" : run.progress ? `behind (${run.pending} pending)` : `FAILED (no progress, ${run.pending} pending)`;
  console.log(`status: indexes ${indexesOk === "1" ? "ok" : "FAILED"}, recaps ${recaps}${problem ? ` (${problem})` : ""}`);
}

if (process.argv[1]?.endsWith("extras-status.ts")) main();
