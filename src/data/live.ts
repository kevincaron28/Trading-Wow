/**
 * Reads the price files the collector publishes (docs/DATA.md): first from Cloudflare R2 (docs/R2_DATA.md), else from
 * the repo's `data` branch on GitHub, which stays a copy until R2 is confirmed.
 * No credentials: the files are public and served with Access-Control-Allow-Origin: *.
 */
import type { Candle, PricePoint } from "../lib/candles";
import { toQuote, type LatestRow, type Quote } from "../lib/quotes";
import type { Lang, Localized } from "../lib/i18n";
import type { RecapFile, RecapKind, RecapList, WeeklyRecap } from "../lib/weekly";
import { OfflineFiles, indexedDbBackend, migrateLegacy } from "../lib/offlineFiles";
import { parseShows, type ShowsFile } from "../lib/shows";

/**
 * WoW Forever regions (collector/regions.ts). Every region uses the same auction house IDs (110–125), so in the app a
 * house outside the US is its ID plus the region's base: EU 113 is 1113. US houses keep their own ID, so saved
 * alerts, links and deal watches stay as they were. Another region's files are on R2 only, under its folder
 * (`eu/latest/113.json`); the GitHub copy holds the US alone.
 */
export type Region = "us" | "eu" | "kr" | "tw";
export const REGIONS: readonly Region[] = ["us", "eu", "kr", "tw"];
export const REGION_BASE: Readonly<Record<Region, number>> = { us: 0, eu: 1000, kr: 2000, tw: 3000 };
/** The region of an app house key (113 → us, 1113 → eu). */
export function regionOfHouse(house: number): Region {
  return REGIONS.find((r) => REGION_BASE[r] === Math.floor(house / 1000) * 1000) ?? "us";
}
/** The app's key for a region's house ID (eu, 113 → 1113). */
export const houseKey = (region: Region, id: number): number => REGION_BASE[region] + id;

/**
 * Where a data path lives for its region: `latest/1113.json` is `eu/latest/113.json`, R2 only. Null for a US path
 * (unchanged). Every per-house folder of docs/DATA.md is covered.
 */
export function regionPath(path: string): string | null {
  const m = /^(latest|variants|h2|history|weekly|recap|index|early|early-h)\/(\d+)(.*)$/.exec(path);
  if (!m) return null;
  const house = Number(m[2]);
  const region = regionOfHouse(house);
  return region === "us" ? null : `${region}/${m[1]}/${house - REGION_BASE[region]}${m[3]}`;
}

/** The `data` branch on GitHub: the fallback (and a copy of everything). */
export const DATA_BASE = (import.meta.env.VITE_DATA_BASE as string | undefined) ?? "https://raw.githubusercontent.com/kevincaron28/Trading-Wow/data/";
/** Cloudflare R2 behind a custom domain (collector/r2-publish.ts). Tried first; an empty VITE_DATA_R2 turns it off. */
export const R2_BASE = (import.meta.env.VITE_DATA_R2 as string | undefined) ?? "https://data.kcaron.top/";
/** R2 is used only while its meta.json is at most this old: a stalled R2 copy never hides newer prices on GitHub. */
const R2_MAX_STALE_S = 3 * 3_600;
/** R2 keeps histories in 64 files per house (h64/) instead of 256 (h2/); 64 divides 256, so shard s is in s % 64. */
const R2_SHARDS = 64;
const SHARDS = 32;
const SHARDS_V2 = 256;
const HOUR = 3_600;
const DAY = 86_400;

export interface HouseInfo {
  id: number;
  realm: string;
  faction: "alliance" | "horde" | "blackwater";
  snapshot: number;
  lastModified: string | null;
  items: number;
  /** Set by loadMeta for houses outside the US. */
  region?: Region;
}

/** When Blizzard last refreshed a house (falls back to the snapshot hour). */
export function houseUpdated(h: HouseInfo | undefined): number | null {
  if (!h) return null;
  const parsed = h.lastModified ? Date.parse(h.lastModified) / 1000 : NaN;
  return Number.isFinite(parsed) ? parsed : h.snapshot;
}

export interface Meta {
  updated: number;
  iconBase: string;
  houses: HouseInfo[];
  /** Regions that have prices (loadMeta; the US always). */
  regions?: Region[];
}

/** Catalog row: [English name, French name, quality, item class, item subclass, icon file id]. */
export type CatalogRow = [string, string, number, number, number, string];

export interface CatalogItem {
  id: number;
  name: Record<Lang, string>;
  quality: number;
  itemClass: number;
  subclass: number;
  icon: string;
}

export interface ItemHistory {
  hourly: PricePoint[];
  daily: Candle[];
  /** Days before Goldline's own collection covered the item (one merged value per day; see collector/merge-history.ts). */
  early?: EarlyPoint[];
  /** Hourly prices before our own collection (time = hour start), when known. */
  earlyHourly?: EarlyPoint[];
}

export interface EarlyPoint { time: number; market: number; min: number; quantity: number }

const cache = new Map<string, Promise<unknown>>();
/** Files change about hourly; refetch after this long. */
const MAX_AGE_MS = 10 * 60_000;
const fetchedAt = new Map<string, number>();

/**
 * Files kept on the device so the app still shows the last prices offline: in IndexedDB with a size cap
 * (src/lib/offlineFiles.ts), never in localStorage, which stays for the settings, watchlists and alerts.
 */
const offlineWorthy = (path: string) => path === "meta.json" || path === "items.json" || /^(eu|kr|tw)\/(meta|items)\.json$/.test(path) || path.startsWith("latest/") || path.startsWith("h2/") || path.startsWith("early/") || path.startsWith("early-h/") || path.startsWith("weekly/") || path.startsWith("recap/") || path.startsWith("tip/");
let offlineFiles: OfflineFiles | null = null;
function files(): OfflineFiles {
  if (!offlineFiles) {
    offlineFiles = new OfflineFiles(indexedDbBackend().catch(() => null));
    let legacy: Storage | null = null;
    try {
      legacy = typeof localStorage === "undefined" ? null : localStorage;
    } catch {
      legacy = null;
    }
    void migrateLegacy(legacy, offlineFiles);
  }
  return offlineFiles;
}
let offline = false;
const offlineListeners = new Set<(offline: boolean) => void>();
export function isOffline(): boolean {
  return offline;
}
export function onOfflineChange(fn: (offline: boolean) => void): () => void {
  offlineListeners.add(fn);
  return () => offlineListeners.delete(fn);
}
function setOffline(value: boolean): void {
  if (value === offline) return;
  offline = value;
  offlineListeners.forEach((fn) => fn(value));
}
/**
 * The offline copy's key: the file actually fetched. R2 serves four h2/ shards from one h64/ file, kept once under its
 * R2 path; GitHub's h2/ file under its own path.
 */
export function offlineKey(path: string, fromR2: boolean): string {
  return fromR2 ? (r2Path(path) ?? path) : path;
}

/** Where a data branch path lives on R2, or null when R2 does not hold it (the old history/ layout). */
export function r2Path(path: string): string | null {
  const regional = regionPath(path);
  if (regional) {
    const h2r = /^([a-z]{2})\/h2\/(\d+)\/(\d+)\.json$/.exec(regional);
    if (h2r) return `${h2r[1]}/h64/${h2r[2]}/${Number(h2r[3]) % R2_SHARDS}.json`;
    return regional.includes("/history/") ? null : regional;
  }
  const h2 = /^h2\/(\d+)\/(\d+)\.json$/.exec(path);
  if (h2) return `h64/${h2[1]}/${Number(h2[2]) % R2_SHARDS}.json`;
  return path.startsWith("history/") ? null : path;
}

let r2Usable: Promise<boolean> | null = null;
/** Decided once per refresh (clearCache): R2 answers and its prices are recent. */
function useR2(): Promise<boolean> {
  if (!R2_BASE) return Promise.resolve(false);
  r2Usable ??= fetch(`${R2_BASE}meta.json?t=${Math.floor(Date.now() / 60_000)}`, { signal: AbortSignal.timeout(8_000) })
    .then(async (res) => res.ok && ((await res.json()) as { updated?: number }).updated! > Date.now() / 1000 - R2_MAX_STALE_S)
    .catch(() => false);
  return r2Usable;
}

/** One file's text and where it came from: from R2 when it is usable, else (or when that file fails there) from GitHub. */
async function fetchFrom(path: string, fresh = false): Promise<{ text: string; fromR2: boolean }> {
  // Shared time buckets keep the CDN cache useful: a minute for fresh checks, 10 minutes otherwise.
  const t = fresh ? Math.floor(Date.now() / 60_000) : Math.floor(Date.now() / MAX_AGE_MS);
  const onR2 = r2Path(path);
  if (onR2 && (await useR2())) {
    try {
      const res = await fetch(`${R2_BASE}${onR2}?t=${t}`);
      if (res.ok) return { text: await res.text(), fromR2: true };
    } catch {
      // Fall through to GitHub.
    }
  }
  // Other regions are on R2 only (and their own meta.json and items.json are already R2 paths).
  if (regionPath(path) || /^(eu|kr|tw)\//.test(path)) {
    if (!R2_BASE) throw new Error(`${path}: R2 is off`);
    const res = await fetch(`${R2_BASE}${onR2 ?? path}?t=${t}`);
    if (!res.ok) throw new Error(`${path}: HTTP ${res.status}`);
    return { text: await res.text(), fromR2: true };
  }
  const res = await fetch(`${DATA_BASE}${path}?t=${t}`);
  if (!res.ok) throw new Error(`${path}: HTTP ${res.status}`);
  return { text: await res.text(), fromR2: false };
}

/** One file's text: from R2 when it is usable, else (or when that file fails there) from GitHub. */
export async function fetchText(path: string, fresh = false): Promise<string> {
  return (await fetchFrom(path, fresh)).text;
}

async function getJson<T>(path: string, fresh = false): Promise<T> {
  const age = Date.now() - (fetchedAt.get(path) ?? 0);
  if (!fresh && cache.has(path) && age < MAX_AGE_MS) return cache.get(path) as Promise<T>;
  const promise = fetchFrom(path, fresh)
    .then(async ({ text, fromR2 }) => {
      if (offlineWorthy(path)) void files().save(offlineKey(path, fromR2), text);
      setOffline(false);
      return JSON.parse(text) as T;
    })
    .catch(async (error: unknown) => {
      const saved = offlineWorthy(path) ? await files().read(offlineKey(path, true), path) : null;
      if (saved == null) throw error;
      setOffline(true);
      return JSON.parse(saved) as T;
    });
  cache.set(path, promise);
  fetchedAt.set(path, Date.now());
  promise.catch(() => cache.delete(path));
  return promise;
}

export function clearCache(): void {
  cache.clear();
  fetchedAt.clear();
  r2Usable = null;
}

/**
 * Every region's houses in one list: the US meta.json, plus each other region's `<region>/meta.json` whose files exist,
 * with their houses under the app's keys (EU 113 is 1113). `regions` lists the regions that have prices.
 */
export async function loadMeta(fresh = false): Promise<Meta> {
  const [us, ...others] = await Promise.all([
    getJson<Meta>("meta.json", fresh),
    ...REGIONS.filter((r) => r !== "us").map((r) => getJson<Meta>(`${r}/meta.json`, fresh).then((m): [Region, Meta] => [r, m], () => null)),
  ]);
  return mergeMetas(us, others.filter((x): x is [Region, Meta] => x != null && x[1].houses?.length > 0));
}

export function mergeMetas(us: Meta, others: readonly (readonly [Region, Meta])[]): Meta {
  return {
    ...us,
    regions: ["us", ...others.map(([r]) => r)],
    houses: [...us.houses, ...others.flatMap(([r, m]) => m.houses.map((h) => ({ ...h, id: houseKey(r, h.id), region: r })))],
  };
}

/** The region whose item names are merged into the catalog (items sold only there): set by the app's region setting. */
let catalogRegion: Region = "us";
export function setCatalogRegion(region: Region): void {
  if (region === catalogRegion) return;
  catalogRegion = region;
  catalogPromise = null;
}

let catalogPromise: Promise<Map<number, CatalogItem>> | null = null;
export function loadCatalog(): Promise<Map<number, CatalogItem>> {
  const region = catalogRegion;
  catalogPromise ??= Promise.all([
    getJson<Record<string, CatalogRow>>("items.json"),
    region === "us" ? Promise.resolve({}) : getJson<Record<string, CatalogRow>>(`${region}/items.json`).catch(() => ({})),
  ]).then(([us, extra]) => parseCatalog({ ...extra, ...us }));
  catalogPromise.catch(() => (catalogPromise = null));
  return catalogPromise;
}

/** An item's name in every app language: Blizzard's French for French, English for the others (17 Dec 2026). */
function itemNames(en: string, fr: string): Record<Lang, string> {
  return { en, fr, de: en, es: en, pt: en, it: en, ru: en, ko: en, zh: en };
}

export function parseCatalog(rows: Record<string, CatalogRow>): Map<number, CatalogItem> {
  const map = new Map<number, CatalogItem>();
  for (const [key, r] of Object.entries(rows)) {
    const id = Number(key);
    map.set(id, { id, name: itemNames(r[0], r[1] || r[0]), quality: r[2], itemClass: r[3], subclass: r[4], icon: r[5] });
  }
  return map;
}

export async function loadQuotes(house: number, fresh = false): Promise<Map<number, Quote>> {
  const file = await getJson<{ t: number; items: Record<string, LatestRow> }>(`latest/${house}.json`, fresh);
  return parseLatest(file.items);
}

export function parseLatest(items: Record<string, LatestRow>): Map<number, Quote> {
  const map = new Map<number, Quote>();
  for (const [key, row] of Object.entries(items)) map.set(Number(key), toQuote(Number(key), row));
  return map;
}

/** One variant of random-suffix gear: [key, lowest buyout of one, quantity listed, auctions] (collector store.ts summarizeVariants). */
export type VariantRow = [string, number, number, number];

/** Gear variants of a house: items listed with two or more suffixes. Empty when the house has none (no file). */
/** Tooltip line: [left text, colour, right text] (collector/tooltips.ts). */
export type TipLine = [string, ("" | "g" | "y" | "r" | "d" | "b" | "q")?, string?];
/** What an item is and does, as its in-game tooltip shows it, plus its vendor prices (copper, 0 = none). */
export interface ItemTip {
  lines: TipLine[];
  vendorSell: number;
  vendorBuy: number;
  itemLevel: number | null;
  requiredLevel: number | null;
}
type TipFile = { v: number; items: Record<string, { s?: number; b?: number; il?: number; rl?: number; en: TipLine[]; fr: TipLine[] }> };

/** One item's tooltip from `tip/{id % 64}.json` (US data, the same text everywhere); null when not published yet. */
export async function loadTip(itemId: number, lang: Lang): Promise<ItemTip | null> {
  try {
    const file = await getJson<TipFile>(`tip/${itemId % 64}.json`);
    const e = file.items?.[String(itemId)];
    if (!e) return null;
    return { lines: (lang === "fr" ? e.fr : e.en) ?? [], vendorSell: e.s ?? 0, vendorBuy: e.b ?? 0, itemLevel: e.il ?? null, requiredLevel: e.rl ?? null };
  } catch {
    return null;
  }
}

export async function loadVariants(house: number): Promise<{ t: number; items: Map<number, VariantRow[]> }> {
  try {
    const file = await getJson<{ t: number; items: Record<string, VariantRow[]> }>(`variants/${house}.json`);
    return { t: file.t, items: new Map(Object.entries(file.items ?? {}).map(([id, rows]) => [Number(id), rows])) };
  } catch {
    return { t: 0, items: new Map() };
  }
}

type HourRow = [number, number, number, number, number, (number | null)?, number?];
type DayRow = [number, number, number, number, number, number, number];

export async function loadHistory(house: number, itemId: number): Promise<ItemHistory> {
  type ShardFile = { items: Record<string, { h: HourRow[]; d: DayRow[] }> };
  // v2 layout (256 small files per house); older data only has the v1 layout (32 files).
  const none = () => ({ items: {} as Record<string, number[][]> });
  const [shard, early, earlyH] = await Promise.all([
    getJson<ShardFile>(`h2/${house}/${itemId % SHARDS_V2}.json`).catch(() => getJson<ShardFile>(`history/${house}/${itemId % SHARDS}.json`)),
    getJson<{ items: Record<string, number[][]> }>(`early/${house}/${itemId % SHARDS_V2}.json`).catch(none),
    getJson<{ items: Record<string, number[][]> }>(`early-h/${house}/${itemId % SHARDS_V2}.json`).catch(none),
  ]);
  return { ...parseHistory(shard.items[itemId]), early: parseEarly(early.items[itemId]), earlyHourly: parseEarlyHourly(earlyH.items[itemId]) };
}

/** Early hourly rows [hour, market, min, quantity]. */
export function parseEarlyHourly(rows: number[][] | undefined): EarlyPoint[] {
  return (rows ?? []).filter((r) => r[1]! > 0).map((r) => ({ time: r[0]! * HOUR, market: r[1]!, min: r[2]! || r[1]!, quantity: r[3] ?? 0 }));
}

/** Early rows [day, market, min, quantity, sources]: the source mask is internal and dropped here. */
export function parseEarly(rows: number[][] | undefined): EarlyPoint[] {
  return (rows ?? []).filter((r) => r[1]! > 0).map((r) => ({ time: r[0]! * DAY, market: r[1]!, min: r[2]! || r[1]!, quantity: r[3] ?? 0 }));
}

export function parseHistory(raw: { h: HourRow[]; d: DayRow[] } | undefined): ItemHistory {
  if (!raw) return { hourly: [], daily: [] };
  return {
    hourly: raw.h.map((r) => ({
      time: r[0] * HOUR,
      minBuyout: r[1],
      market: r[2],
      listed: r[3],
      auctions: r[4],
      ...(r[5] != null ? { sold: r[5] } : {}),
      ...(r[6] != null ? { high: r[6] } : {}),
    })),
    daily: raw.d.map((r) => ({ time: r[0] * DAY, open: r[1], high: r[2], low: r[3], close: r[4], volume: r[5] })),
  };
}

export function iconUrl(meta: Meta | null, icon: string): string {
  if (!icon) return "";
  const base = meta?.iconBase || "https://render.worldofwarcraft.com/forever-us/icons/56/";
  return `${base}${icon}.jpg`;
}

export interface IndexDefMeta { id: string; name: Localized; about: Localized; size: number; cap: number }
/** index/meta.json: definitions and the rebalance calendar (next, last; since 26 Nov 2026). */
export interface IndexMeta { baseEnd: number; indexes: IndexDefMeta[]; next?: number; nextQuarterly?: boolean; last?: number | null }
/** One rebalance: items added and removed with their weights (index/<house>.json `changes`). `launch`: a weekly review of the launch weeks. */
export interface BasketChange { at: number; kind: "monthly" | "quarterly"; launch?: boolean; added: [number, number][]; removed: [number, number][]; kept: number; level: number }
export interface IndexPeriod { start: number; level: number; provisional?: boolean; basket: [number, number, number][] }
export interface IndexSeries { id: string; periods: IndexPeriod[]; hourly: [number, number][]; link?: number; earlyUntil?: number; method?: number; changes?: BasketChange[] }

/** Weekly recap of one house (weekly/<house>.json, collector/weekly.ts); null before the collector first writes it. */
export async function loadWeekly(house: number): Promise<WeeklyRecap | null> {
  return getJson<WeeklyRecap>(`weekly/${house}.json`).catch(() => null);
}

/** The list of a house's daily, weekly and monthly recaps (recap/<house>/list.json); null before the first one. */
export async function loadRecapList(house: number): Promise<RecapList | null> {
  return getJson<RecapList>(`recap/${house}/list.json`).catch(() => null);
}
/** One recap of a house. */
export function loadRecap(house: number, kind: RecapKind, key: string): Promise<RecapFile> {
  return getJson<RecapFile>(`recap/${house}/${kind}-${key}.json`);
}

/** Goldline indexes: definitions (index/meta.json) and one house's series (index/<house>.json). */
export function loadIndexMeta(): Promise<IndexMeta> {
  return getJson("index/meta.json");
}
export async function loadIndexes(house: number): Promise<Record<string, IndexSeries>> {
  return (await getJson<{ indexes: Record<string, IndexSeries> }>(`index/${house}.json`)).indexes;
}

/**
 * The Shows tab's episode list (src/lib/shows.ts, media/shows_feed.py): R2 first, then the repository's `shows` branch
 * on GitHub (both public, Access-Control-Allow-Origin: *). The last list read is kept for offline use.
 * VITE_SHOWS_URL replaces both (the PR screenshots serve their own file).
 */
const SHOWS_OVERRIDE = import.meta.env.VITE_SHOWS_URL as string | undefined;
export const SHOWS_URLS: readonly string[] = SHOWS_OVERRIDE
  ? [SHOWS_OVERRIDE]
  : [...(R2_BASE ? [`${R2_BASE}shows.json`] : []), "https://raw.githubusercontent.com/kevincaron28/Trading-Wow/shows/shows.json"];

export async function loadShows(): Promise<{ file: ShowsFile; offline: boolean }> {
  const t = Math.floor(Date.now() / MAX_AGE_MS);
  for (const url of SHOWS_URLS) {
    try {
      const res = await fetch(`${url}?t=${t}`, { signal: AbortSignal.timeout(10_000) });
      if (!res.ok) continue;
      const text = await res.text();
      const file = parseShows(JSON.parse(text));
      void files().save("shows.json", text);
      return { file, offline: false };
    } catch {
      // Next address, then the saved copy.
    }
  }
  const saved = await files().read("shows.json");
  if (saved == null) throw new Error("shows.json: unavailable");
  return { file: parseShows(JSON.parse(saved)), offline: true };
}
