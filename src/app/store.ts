import { OPENING_RANGE } from "../lib/ranges";
import { useEffect, useState } from "preact/hooks";
import { BUILT_IN_WATCHLISTS, LISTS_VERSION, addNewListItems, type WatchlistDef } from "../data/watchlists";
import type { PriceAlert } from "../lib/alerts";
import type { DealWatch } from "../lib/dealAlerts";
import { LANGS, detectLang, detectRegion, type Lang } from "../lib/i18n";
import { CHANGE_WINDOWS, type ChangeWindow } from "../lib/quotes";
import { readJson, writeJson } from "../lib/storage";
import { DEVICE_TZ, setActiveZone } from "../lib/time";
import { REGIONS, REGION_BASE, houseKey, regionOfHouse, setCatalogRegion, type Region } from "../data/live";

export type Faction = "alliance" | "horde" | "blackwater";
export type Tab = "overview" | "watchlist" | "chart" | "explore" | "shows" | "alerts" | "menu";
export type Timeframe = "1h" | "4h" | "1d" | "1w";
export type ChartType = "candles" | "bars" | "line" | "area" | "heikin";
export type IndicatorKey = "volume" | "sma20" | "ema50" | "bb" | "rsi" | "macd";
export type PriceField = "market" | "min";

/** Realm groups and their auction house IDs (probe of 17 Nov 2026, docs/PLAN.md); realm types matched 18 Nov (docs/DATA.md). */
export const REALM_GROUPS: readonly { id: string; label: Record<Lang, string>; houses: Record<Faction, number> }[] = [
  { id: "pvp", label: { en: "PvP", fr: "JcJ", de: "PvP", es: "PvP", pt: "PvP", it: "PvP", ru: "PvP", ko: "PvP", zh: "PvP" }, houses: { alliance: 110, horde: 113, blackwater: 116 } },
  { id: "b", label: { en: "Normal", fr: "Normal", de: "Normal", es: "Normal", pt: "Normal", it: "Normale", ru: "Обычный", ko: "일반", zh: "一般" }, houses: { alliance: 111, horde: 114, blackwater: 117 } },
  { id: "c", label: { en: "RP", fr: "JdR", de: "RP", es: "RP", pt: "RP", it: "GdR", ru: "RP", ko: "RP", zh: "RP" }, houses: { alliance: 119, horde: 120, blackwater: 121 } },
  { id: "d", label: { en: "RP-PvP", fr: "JdR-JcJ", de: "RP-PvP", es: "RP-PvP", pt: "RP-PvP", it: "GdR-PvP", ru: "RP-PvP", ko: "RP-PvP", zh: "RP-PvP" }, houses: { alliance: 123, horde: 124, blackwater: 125 } },
];

/** Regions and their names in the pickers. KR and TW have only the PvP and Normal rulesets. */
export const REGION_LABELS: Readonly<Record<Region, Record<Lang, string>>> = {
  us: { en: "Americas (US)", fr: "Amériques (US)", de: "Amerika (US)", es: "América (US)", pt: "Américas (US)", it: "Americhe (US)", ru: "Америка (US)", ko: "미주 (US)", zh: "美洲 (US)" },
  eu: { en: "Europe (EU)", fr: "Europe (EU)", de: "Europa (EU)", es: "Europa (EU)", pt: "Europa (EU)", it: "Europa (EU)", ru: "Европа (EU)", ko: "유럽 (EU)", zh: "歐洲 (EU)" },
  kr: { en: "Korea (KR)", fr: "Corée (KR)", de: "Korea (KR)", es: "Corea (KR)", pt: "Coreia (KR)", it: "Corea (KR)", ru: "Корея (KR)", ko: "한국 (KR)", zh: "韓國 (KR)" },
  tw: { en: "Taiwan (TW)", fr: "Taïwan (TW)", de: "Taiwan (TW)", es: "Taiwán (TW)", pt: "Taiwan (TW)", it: "Taiwan (TW)", ru: "Тайвань (TW)", ko: "대만 (TW)", zh: "台灣 (TW)" },
};
/** The realm groups a region has. */
export function realmGroupsOf(region: Region): typeof REALM_GROUPS {
  return region === "kr" || region === "tw" ? REALM_GROUPS.filter((g) => g.id === "pvp" || g.id === "b") : REALM_GROUPS;
}

export interface State {
  lang: Lang;
  /** WoW Forever region (7 Dec 2026). Only regions whose prices are published are offered (meta.json `regions`). */
  region: Region;
  realm: string;
  faction: Faction;
  theme: "dark" | "light" | "system";
  tab: Tab;
  chartItem: number;
  compareItem: number | null;
  timeframe: Timeframe;
  chartType: ChartType;
  indicators: IndicatorKey[];
  priceField: PriceField;
  changeMode: "pct" | "abs";
  /** Price change window: the last hour, the last 24 hours (default) or the last 7 days. */
  changeWindow: ChangeWindow;
  /** Time zone for every time and day boundary: "device" (default) or an IANA zone picked in Settings. */
  timeZone: string;
  watchlists: WatchlistDef[];
  activeList: string;
  alerts: PriceAlert[];
  /** Watchlists watched for deals. */
  dealWatches: DealWatch[];
  recent: number[];
  /** Horizontal price lines drawn on charts, per item ID (copper). */
  drawings: Record<string, number[]>;
  /** Chart range: how much history is shown ("all" = everything loaded). Not saved: every start opens on the timeframe's own range (OPENING_RANGE). */
  range: "1d" | "3d" | "1w" | "1m" | "3m" | "1y" | "all";
  logScale: boolean;
  /** First-run setup finished. */
  onboarded: boolean;
  /** Items the user added to watchlists so far (ready-made list contents do not count). */
  itemsAdded: number;
  /** Google Play was already asked for its rating window. */
  reviewAsked: boolean;
  /** Version of the built-in list contents already merged into the saved lists. */
  listsVersion: number;
  /** Draw the material cost line on charts of craftable items (0.13). */
  showMaterials: boolean;
  /** "My trading": the private key of the player's Guilded Market ledger (Discord /craft market ledger), or null. */
  ledgerKey: string | null;
  /** Open the "My trading" page (a ?ledger= link). Not saved. */
  ledgerOpen: boolean;
  /** The episode playing on the episode list (a YouTube video ID), or null. Not saved. */
  showVideo: string | null;
}

const KEY = "goldline:v2";
const PERSISTED: (keyof State)[] = [
  "lang", "region", "realm", "faction", "theme", "chartItem", "timeframe", "chartType", "indicators", "priceField", "changeMode", "changeWindow", "timeZone", "watchlists", "activeList", "alerts", "dealWatches", "recent", "drawings", "logScale", "onboarded", "itemsAdded", "reviewAsked", "listsVersion", "showMaterials", "ledgerKey",
];

function initial(): State {
  const nav = typeof navigator === "undefined" ? [] : (navigator.languages ?? [navigator.language]);
  const saved = readJson<Partial<State>>(KEY, {});
  const base: State = {
    lang: detectLang(nav),
    // A first run starts in the region the phone's language points to (Korean → KR, de-DE → EU); earlier users keep the US.
    region: Object.keys(saved).length > 0 ? "us" : detectRegion(nav),
    realm: "pvp",
    faction: "horde",
    theme: "dark",
    tab: "overview",
    chartItem: 13468,
    compareItem: null,
    timeframe: "1h",
    chartType: "candles",
    indicators: ["volume", "sma20"],
    priceField: "market",
    changeMode: "pct",
    changeWindow: "1d",
    timeZone: DEVICE_TZ,
    watchlists: BUILT_IN_WATCHLISTS.map((w) => ({ ...w, items: [...w.items] })),
    activeList: "flipping",
    alerts: [],
    dealWatches: [],
    recent: [],
    drawings: {},
    range: "all",
    logScale: false,
    onboarded: false,
    itemsAdded: 0,
    reviewAsked: false,
    listsVersion: LISTS_VERSION,
    showMaterials: true,
    ledgerKey: null,
    ledgerOpen: false,
    showVideo: null,
  };
  const merged = { ...base, ...pick(saved) };
  merged.range = OPENING_RANGE[merged.timeframe] ?? "all";
  if (!LANGS.includes(merged.lang)) merged.lang = base.lang;
  if (!REGIONS.includes(merged.region)) merged.region = base.region;
  if (!realmGroupsOf(merged.region).some((r) => r.id === merged.realm)) merged.realm = base.realm;
  setCatalogRegion(merged.region);
  if (!["alliance", "horde", "blackwater"].includes(merged.faction)) merged.faction = base.faction;
  // New built-in lists added in later versions appear for existing users too.
  for (const list of BUILT_IN_WATCHLISTS) if (!merged.watchlists.some((w) => w.id === list.id)) merged.watchlists.push({ ...list, items: [...list.items] });
  // Items added to built-in lists since the user's copy was saved are appended once (removing them later sticks).
  if (saved.watchlists && (saved.listsVersion ?? 1) < LISTS_VERSION) {
    merged.watchlists = addNewListItems(merged.watchlists, saved.listsVersion ?? 1);
  }
  merged.listsVersion = LISTS_VERSION;
  if (!Array.isArray(merged.dealWatches)) merged.dealWatches = [];
  if (!merged.watchlists.some((w) => w.id === merged.activeList)) merged.activeList = merged.watchlists[0]!.id;
  if (!CHANGE_WINDOWS.includes(merged.changeWindow)) merged.changeWindow = "1d";
  setActiveZone(merged.timeZone);
  return merged;
}

function pick(saved: Partial<State>): Partial<State> {
  const out: Partial<State> = {};
  for (const key of PERSISTED) if (saved[key] !== undefined) (out as Record<string, unknown>)[key] = saved[key];
  return out;
}

let state: State = initial();
const listeners = new Set<() => void>();

export function getState(): State {
  return state;
}

export function setState(patch: Partial<State> | ((s: State) => Partial<State>)): void {
  const next = typeof patch === "function" ? patch(state) : patch;
  state = { ...state, ...next };
  if (next.timeZone !== undefined) setActiveZone(next.timeZone);
  if (next.region !== undefined) setCatalogRegion(next.region);
  writeJson(KEY, pick(state));
  listeners.forEach((fn) => fn());
}

/** Called after every change, for code outside the components (the ad banner). */
export function subscribe(fn: () => void): () => void {
  listeners.add(fn);
  return () => listeners.delete(fn);
}

export function useStore(): State {
  const [, force] = useState(0);
  useEffect(() => {
    const fn = () => force((n) => n + 1);
    listeners.add(fn);
    return () => listeners.delete(fn);
  }, []);
  return state;
}

/** The app's key of the selected auction house: the house ID, plus the region's base outside the US (EU 113: 1113). */
export function houseId(s: Pick<State, "realm" | "faction"> & { region?: Region }, faction: Faction = s.faction): number {
  const group = REALM_GROUPS.find((r) => r.id === s.realm) ?? REALM_GROUPS[0]!;
  return houseKey(s.region ?? "us", group.houses[faction]);
}

/** Realm group and faction of an app house key (1113: eu, pvp, horde), or null. */
export function houseSetting(key: number): { region: Region; realm: string; faction: Faction } | null {
  const region = regionOfHouse(key);
  const id = key - REGION_BASE[region];
  for (const g of realmGroupsOf(region)) for (const [f, h] of Object.entries(g.houses)) if (h === id) return { region, realm: g.id, faction: f as Faction };
  return null;
}

/** Open the episode list (src/ui/ShowsScreen.tsx), with one episode playing when given (the home screen's show card). */
export function openShow(videoId: string | null = null): void {
  setState({ tab: "shows", showVideo: videoId });
}

export function openChart(itemId: number): void {
  setState((s) => ({ tab: "chart", chartItem: itemId, compareItem: null, recent: [itemId, ...s.recent.filter((id) => id !== itemId)].slice(0, 12) }));
}

/**
 * Links into the web app (the Discord recap links every item): ?house=113&item=22457 opens that item's chart on that
 * auction house, ?house=113&tab=overview the Market tab. A link names the house, so it also skips the first-run picker.
 */
export function linkState(search: string): Partial<State> | null {
  const q = new URLSearchParams(search);
  const house = Number(q.get("house"));
  const item = Number(q.get("item"));
  const tab = q.get("tab");
  const out: Partial<State> = {};
  // ?ledger=KEY (Discord /craft market ledger): the player's own trading page.
  const ledger = q.get("ledger");
  if (ledger && /^[A-Za-z0-9_-]{24}$/.test(ledger)) Object.assign(out, { ledgerKey: ledger, ledgerOpen: true, tab: "menu", onboarded: true });
  const where = Number.isInteger(house) && house > 0 ? houseSetting(house) : null;
  if (where) Object.assign(out, { ...where, onboarded: true });
  if (Number.isInteger(item) && item > 0) Object.assign(out, { tab: "chart", chartItem: item, compareItem: null });
  else if (tab === "overview" || tab === "explore" || tab === "watchlist") out.tab = tab;
  return Object.keys(out).length ? out : null;
}

export function activeWatchlist(s: State): WatchlistDef {
  return s.watchlists.find((w) => w.id === s.activeList) ?? s.watchlists[0]!;
}

export function toggleInList(listId: string, itemId: number): void {
  setState((s) => {
    const adding = s.watchlists.some((w) => w.id === listId && !w.items.includes(itemId));
    return {
      itemsAdded: s.itemsAdded + (adding ? 1 : 0),
      watchlists: s.watchlists.map((w) =>
        w.id !== listId ? w : { ...w, items: w.items.includes(itemId) ? w.items.filter((id) => id !== itemId) : [...w.items, itemId] },
      ),
    };
  });
}

/** Move one item inside a watchlist (indices into its items array). */
export function reorderInList(listId: string, from: number, to: number): void {
  setState((s) => ({
    watchlists: s.watchlists.map((w) => {
      if (w.id !== listId || from === to || from < 0 || from >= w.items.length) return w;
      const items = [...w.items];
      const [moved] = items.splice(from, 1);
      items.splice(Math.max(0, Math.min(items.length, to)), 0, moved!);
      return { ...w, items };
    }),
  }));
}

/** Copy an item to another list (appended when missing); with `move`, also remove it from the source list. */
export function copyToList(fromListId: string, toListId: string, itemId: number, move = false): void {
  setState((s) => ({
    itemsAdded: s.itemsAdded + (!move && s.watchlists.some((w) => w.id === toListId && !w.items.includes(itemId)) ? 1 : 0),
    watchlists: s.watchlists.map((w) => {
      if (w.id === toListId && !w.items.includes(itemId)) return { ...w, items: [...w.items, itemId] };
      if (move && w.id === fromListId && w.id !== toListId) return { ...w, items: w.items.filter((id) => id !== itemId) };
      return w;
    }),
  }));
}
