/**
 * GoldCandle's shows (Kevin, Dec 21; a home screen card and an episode list, no new tab): the YouTube episodes, newest first, played in YouTube's own player inside
 * the app so every play still counts as a YouTube view. The list comes from shows.json, which
 * media/shows_feed.py builds from the channel's free public feed (no API key) and publishes to R2 and to the
 * repository's `shows` branch.
 */

export type ShowKind = "daily" | "weekly" | "raid" | "alert" | "news" | "gap" | "other";
const KINDS: readonly ShowKind[] = ["daily", "weekly", "raid", "alert", "news", "gap", "other"];

export interface Episode {
  /** YouTube video ID (11 characters). */
  id: string;
  title: string;
  kind: ShowKind;
  /** The show's name ("Gold News"), empty for kind "other". */
  show: string;
  /** Unix seconds. */
  published: number;
}

export interface ShowsFile {
  updated: number;
  channel: string;
  episodes: Episode[];
}

export const CHANNEL_URL = "https://www.youtube.com/@GrixGoldCandle";
const VIDEO_ID = /^[A-Za-z0-9_-]{11}$/;
const DAY = 86_400;

/** A shows.json body, checked: unknown or broken entries are dropped, so a bad file never breaks the tab. */
export function parseShows(raw: unknown): ShowsFile {
  const r = (raw && typeof raw === "object" ? raw : {}) as Record<string, unknown>;
  const list = Array.isArray(r.episodes) ? r.episodes : [];
  const episodes: Episode[] = [];
  const seen = new Set<string>();
  for (const e of list) {
    if (!e || typeof e !== "object") continue;
    const x = e as Record<string, unknown>;
    const id = typeof x.id === "string" ? x.id : "";
    const title = typeof x.title === "string" ? x.title.trim() : "";
    const published = typeof x.published === "number" && Number.isFinite(x.published) ? x.published : NaN;
    if (!VIDEO_ID.test(id) || !title || !Number.isFinite(published) || seen.has(id)) continue;
    seen.add(id);
    const kind = KINDS.includes(x.kind as ShowKind) ? (x.kind as ShowKind) : "other";
    episodes.push({ id, title, kind, show: typeof x.show === "string" ? x.show : "", published });
  }
  episodes.sort((a, b) => b.published - a.published);
  const channel = typeof r.channel === "string" && r.channel.startsWith("https://www.youtube.com/") ? r.channel : CHANNEL_URL;
  return { updated: typeof r.updated === "number" ? r.updated : 0, channel, episodes };
}

/** The newest daily show (Gold News), or the newest episode of any show when there is no daily yet. */
export function latestDaily(episodes: readonly Episode[]): Episode | null {
  return episodes.find((e) => e.kind === "daily") ?? episodes[0] ?? null;
}

/** True when the episode came out in the last 24 hours: the home card then says "Today's show". */
export function isFresh(e: Episode, nowSeconds: number): boolean {
  return nowSeconds - e.published < DAY;
}

/**
 * The title without the parts the screen already shows: the show's name ("Gold News | Death Lotus plunges"), an older
 * title's tail ("Truesilver jumps 99% | WoW Forever Gold News, Dec 20", "WoW Forever: Death Lotus −41% | GoldCandle
 * Daily 2026-12-19") and its "WoW Forever:" opening. Falls back to the whole title.
 */
export function headline(e: Episode): string {
  const show = e.show.toLowerCase();
  const parts = e.title.split(/\s+\|\s+/).filter((p) => {
    const low = p.toLowerCase();
    if (/^wow forever(, [a-z]{3} \d{1,2})?$/i.test(p)) return false; // "| WoW Forever, Dec 21": the card shows the date
    return !(show && (low === show || (low.startsWith("wow forever") && low.includes(show)))) && !/^goldcandle (daily|weekly|raid|alert|news|gap)\b/i.test(p);
  });
  const text = parts.join(" | ").replace(/^WoW Forever:\s*/i, "").trim();
  return text || e.title;
}

/**
 * YouTube's embedded player for one episode. `origin` is the page's own origin (https://localhost in the Android
 * app), which YouTube's player needs to talk to the page; playsinline keeps it inside the app on phones.
 */
export function embedUrl(id: string, origin: string): string {
  const q = new URLSearchParams({ autoplay: "1", playsinline: "1", rel: "0", modestbranding: "1" });
  if (/^https?:\/\/[^/]+$/.test(origin)) q.set("origin", origin);
  return `https://www.youtube.com/embed/${id}?${q}`;
}

export const watchUrl = (id: string): string => `https://www.youtube.com/watch?v=${id}`;
export const thumbUrl = (id: string): string => `https://i.ytimg.com/vi/${id}/hqdefault.jpg`;
