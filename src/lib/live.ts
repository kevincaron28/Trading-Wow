/**
 * When the next prices should land. Blizzard refreshes each auction house about hourly (the snapshot's Last-Modified
 * time, read from meta.json), and Goldline publishes shortly after: the expected delay is the one observed for the
 * current snapshot (our publish time minus Blizzard's), bounded to 1-45 minutes, else 15 minutes. All in unix seconds.
 */
export function nextUpdate(snapshot: number | null, published: number | null, now: number): { at: number; due: boolean } | null {
  if (snapshot == null || !Number.isFinite(snapshot)) return null;
  const observed = published != null && Number.isFinite(published) ? published - snapshot : NaN;
  const lag = observed >= 60 && observed <= 2_700 ? observed : 900;
  let at = snapshot + 3_600 + lag;
  // If several hours were missed, aim at the next hourly slot after now rather than one long gone.
  while (at + 3_600 < now) at += 3_600;
  return { at, due: now >= at };
}

/**
 * Prices older than this (Blizzard's snapshot time, unix seconds) are stale: the app says how old they are, and price and
 * deal alerts wait for newer ones (audit S6, 3 Dec 2026). Blizzard refreshes about hourly, sometimes after 3 hours.
 */
export const STALE_AFTER_SECONDS = 3 * 3_600;

/** Whole hours since the snapshot when the prices are stale, else null. */
export function staleHours(snapshot: number | null, now: number): number | null {
  if (snapshot == null || !Number.isFinite(snapshot) || now - snapshot <= STALE_AFTER_SECONDS) return null;
  return Math.floor((now - snapshot) / 3_600);
}

/** "mm:ss" for a countdown (never negative). */
export function countdown(seconds: number): string {
  const s = Math.max(0, Math.round(seconds));
  return `${Math.floor(s / 60)}:${String(s % 60).padStart(2, "0")}`;
}
