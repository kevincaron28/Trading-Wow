/**
 * "No ads for 24 hours": an opt-in rewarded video (owner, 16 December 2026). Only Settings offers it, as a plain button
 * beside Remove ads: nothing pops up, nothing counts down, and the banner stays the same whether or not someone watches.
 * A watched video hides the banner on this phone for 24 hours; then it comes back by itself.
 *
 * The button shows only once the ads SDK is ready and this build has a rewarded ad unit (src/app/adsNative.ts sets the
 * watcher), so the website, a build without one and someone who bought Remove ads never see it.
 */
export const AD_BREAK_MS = 24 * 60 * 60 * 1000;
const SAVED = "goldline.adbreak";

export interface AdBreakState {
  /** When the break ends (ms since 1970), or 0 for none. */
  until: number;
  /** A video can be asked for in this build right now. */
  available: boolean;
  busy: boolean;
  /** After a try: closed before the end, or no video could be shown. */
  note: "none" | "skipped" | "unavailable";
}

function readSaved(): number {
  try {
    const n = Number(typeof localStorage === "undefined" ? 0 : localStorage.getItem(SAVED));
    return Number.isFinite(n) && n > 0 ? n : 0;
  } catch {
    return 0;
  }
}

/** A break is on from now until `until`; a saved end more than 24 hours away (a clock set back) counts as none. */
export function breakOn(until: number, now: number): boolean {
  return until > now && until - now <= AD_BREAK_MS;
}

let state: AdBreakState = { until: readSaved(), available: false, busy: false, note: "none" };
let watcher: (() => Promise<boolean>) | null = null;
let timer: ReturnType<typeof setTimeout> | null = null;
const listeners = new Set<() => void>();

function update(patch: Partial<AdBreakState>): void {
  state = { ...state, ...patch };
  listeners.forEach((fn) => fn());
}

/** Tell listeners when the break ends, so the banner comes back without a restart. */
function armTimer(now: number): void {
  if (timer) clearTimeout(timer);
  timer = null;
  if (breakOn(state.until, now)) timer = setTimeout(() => update({}), state.until - now + 500);
}
armTimer(Date.now());

export function adBreakState(): AdBreakState {
  return state;
}

export function adBreakActive(now = Date.now()): boolean {
  return breakOn(state.until, now);
}

export function onAdBreak(fn: () => void): () => void {
  listeners.add(fn);
  return () => listeners.delete(fn);
}

/** Start a 24-hour break from `now` and remember it on the phone. */
export function startAdBreak(now = Date.now()): void {
  const until = now + AD_BREAK_MS;
  try {
    if (typeof localStorage !== "undefined") localStorage.setItem(SAVED, String(until));
  } catch {
    // Kept until the app closes.
  }
  update({ until, note: "none" });
  armTimer(now);
}

/** Set by the ads code: shows one rewarded video and answers whether it was watched to the end (true) or closed
 * early (false); it throws when no video can be shown. Null hides the button. */
export function setAdBreakWatcher(fn: (() => Promise<boolean>) | null): void {
  watcher = fn;
  update({ available: fn !== null });
}

/** The Settings button. The break starts only when Google says the video was watched. */
export async function watchForAdBreak(): Promise<void> {
  if (!watcher || state.busy) return;
  update({ busy: true, note: "none" });
  try {
    if (await watcher()) startAdBreak();
    else update({ note: "skipped" });
  } catch {
    update({ note: "unavailable" });
  } finally {
    update({ busy: false });
  }
}

/** For tests. */
export function resetAdBreak(): void {
  watcher = null;
  if (timer) clearTimeout(timer);
  timer = null;
  state = { until: readSaved(), available: false, busy: false, note: "none" };
}
