/**
 * Goldline collector: fetch every WoW Forever auction house from Blizzard's Game Data API, summarize
 * each item and update the published price files in DATA_DIR (the checked-out `data` branch).
 *
 *   node --env-file=.env collector/collect.ts [dataDir]
 *
 * Needs BNET_CLIENT_ID and BNET_CLIENT_SECRET. Never writes them anywhere. Formats: docs/DATA.md.
 */
import { mkdirSync, readFileSync, renameSync, writeFileSync, existsSync, rmSync } from "node:fs";
import { join } from "node:path";
import {
  SHARDS,
  SHARDS_V2,
  addPoint,
  auctionCountPlausible,
  auctionState,
  bothListsOk,
  estimateSold,
  goneItems,
  latestFor,
  newRow,
  shardOfV2,
  type AuctionState,
  type ItemHistory,
  emptyShard,
  snapshotHour,
  summarizeHouse,
  summarizeVariants,
  variantFields,
  type LatestRow,
  type VariantRow,
  type RawAuction,
  type Shard,
  soldOutPoint,
} from "./store.ts";
import type { PricePoint } from "../src/lib/candles.ts";
import { TIP_SHARDS, TIP_VERSION, tipEntry, tipShard, type TipShard } from "./tooltips.ts";
import { REGION_HOUSES, REGION_UNUSED, discover, hardcoreHouses, parseRegion, type Discovery, type HouseDef, type Region, type RulesetHouses } from "./regions.ts";

/** GOLDLINE_REGION (default us): which Forever region this run collects (collector/regions.ts). */
const REGION: Region = parseRegion(process.env.GOLDLINE_REGION);
const API = `https://${REGION}.api.blizzard.com`;
const DYNAMIC = `dynamic-forever-${REGION}`;
const STATIC = `static-forever-${REGION}`;
const FALLBACK_STATIC = `static-classic1x-${REGION}`;
/** The region's houses (the US: the realm groups found by the 17 Nov 2026 probe, docs/PLAN.md). Empty houses are skipped. */
export const HOUSES: readonly HouseDef[] = REGION_HOUSES[REGION];
/** New catalog entries fetched per run (two API calls each), so a first run stays well under the hourly quota. */
const CATALOG_PER_RUN = Number(process.env.GOLDLINE_CATALOG_PER_RUN ?? 6000);
/**
 * Item tooltips (collector/tooltips.ts) fetched per run for items catalogued before tooltips existed, and the time
 * they may take: about 7,400 items fill in over a dozen runs without slowing the prices.
 */
const TIPS_PER_RUN = Number(process.env.GOLDLINE_TIPS_PER_RUN ?? 700);
const TIPS_MAX_MS = Number(process.env.GOLDLINE_TIPS_MAX_S ?? 90) * 1_000;
/** Tooltips built from the game tables (Blizzard had none) asked of Blizzard again per run. */
const TABLE_TIPS_PER_RUN = Number(process.env.GOLDLINE_TABLE_TIPS_PER_RUN ?? 60);

type CatalogRow = [string, string, number, number, number, string];
interface Meta {
  v: 1;
  updated: number;
  iconBase: string;
  houses: { id: number; realm: string; faction: string; snapshot: number; lastModified: string | null; items: number }[];
  /** The region these files are for (since 7 Dec 2026; absent: us). */
  region?: Region;
  /** What Blizzard lists that is not collected yet: a new ruleset (Hardcore) or new houses (collector/regions.ts). */
  discovery?: Discovery;
}

const dataDir = process.argv[2] ?? "data-out";
const log = (...args: unknown[]) => console.log(new Date().toISOString().slice(11, 19), ...args);

/**
 * A missing file is `fallback`. A file that does not parse stops the run (audit W6/M2): it used to read as empty and be
 * overwritten with only this hour, losing that file's whole history in every published copy. Restore it from the
 * daily backup (docs/COLLECTOR_VM.md). `lenient`: the private sales state, rebuilt by the next snapshot anyway.
 */
function readJson<T>(path: string, fallback: T, lenient = false): T {
  if (!existsSync(path)) return fallback;
  try {
    return JSON.parse(readFileSync(path, "utf8")) as T;
  } catch (error) {
    if (lenient) return fallback;
    throw new Error(`${path} is not valid JSON (${error instanceof Error ? error.message : error}): run stopped, nothing overwritten`);
  }
}

/** Written to a temporary file and moved into place, so a run killed mid-write never leaves a half file. */
function writeJson(path: string, value: unknown): void {
  mkdirSync(join(path, ".."), { recursive: true });
  writeFileSync(`${path}.tmp`, JSON.stringify(value));
  renameSync(`${path}.tmp`, path);
}

async function token(): Promise<string> {
  const id = process.env.BNET_CLIENT_ID;
  const secret = process.env.BNET_CLIENT_SECRET;
  if (!id || !secret) throw new Error("BNET_CLIENT_ID and BNET_CLIENT_SECRET are required");
  const res = await fetch("https://oauth.battle.net/token", {
    method: "POST",
    headers: {
      Authorization: `Basic ${Buffer.from(`${id}:${secret}`).toString("base64")}`,
      "Content-Type": "application/x-www-form-urlencoded",
    },
    body: "grant_type=client_credentials",
    signal: AbortSignal.timeout(30_000),
  });
  if (!res.ok) throw new Error(`token: HTTP ${res.status}`);
  return ((await res.json()) as { access_token: string }).access_token;
}

/**
 * One Blizzard API call, retried on 429, 5xx and network errors. Each attempt has a hard time limit (`timeoutMs`, body
 * included), so a stalled connection costs at most that before the next try, never the whole run.
 */
async function api<T>(bearer: string, path: string, namespace: string, tries = 4, timeoutMs = 30_000): Promise<{ status: number; body: T | null; lastModified: string | null }> {
  for (let attempt = 1; ; attempt++) {
    try {
      const sep = path.includes("?") ? "&" : "?";
      const res = await fetch(`${API}${path}${sep}namespace=${namespace}`, { headers: { Authorization: `Bearer ${bearer}` }, signal: AbortSignal.timeout(timeoutMs) });
      if ((res.status === 429 || res.status >= 500) && attempt < tries) {
        await new Promise((r) => setTimeout(r, 1_000 * attempt * attempt));
        continue;
      }
      const body = res.ok ? ((await res.json()) as T) : null;
      return { status: res.status, body, lastModified: res.headers.get("last-modified") };
    } catch (error) {
      if (attempt >= tries) throw error;
      await new Promise((r) => setTimeout(r, 1_000 * attempt * attempt));
    }
  }
}

async function pool<T>(items: readonly T[], size: number, fn: (item: T) => Promise<void>): Promise<void> {
  let next = 0;
  await Promise.all(
    Array.from({ length: Math.min(size, items.length) }, async () => {
      while (next < items.length) await fn(items[next++]!);
    }),
  );
}

/** One house's snapshot, summarized: what the history needs, without Blizzard's auction list (about 250,000 objects). */
interface Snapshot {
  time: number;
  lastModified: string | null;
  points: ReturnType<typeof summarizeHouse>;
  /** Already published: nothing else is set. */
  stored: boolean;
  sold?: Map<number, number> | null;
  state?: AuctionState;
  /** Listed at the previous snapshot, not now (with sales counted): stored as sold out (store.ts soldOutPoint). */
  soldOut?: number[];
  /** Gear variants: per item with two or more suffixes listed, each one's price (store.ts summarizeVariants). */
  variants?: Record<string, VariantRow[]>;
}

async function fetchHouse(bearer: string, id: number, meta: Meta): Promise<Snapshot | null> {
  const base = `/data/wow/ruleset/1/auctions/${id}`;
  const [items, commodities] = await Promise.all([
    // The auction lists are tens of MB: a longer limit per attempt.
    api<{ auctions?: RawAuction[] }>(bearer, base, DYNAMIC, 4, 180_000),
    api<{ auctions?: RawAuction[] }>(bearer, `${base}/commodities`, DYNAMIC, 4, 180_000),
  ]);
  // Both lists or nothing (audit W4): with one missing, every auction on it would count as sold. The house is tried
  // again at the next run (the timer runs twice an hour).
  if (!bothListsOk(items.status, commodities.status)) {
    log(`house ${id}: HTTP ${items.status}/${commodities.status}, skipped`);
    return null;
  }
  const auctions = [...(items.body?.auctions ?? []), ...(commodities.body?.auctions ?? [])];
  // An empty answer (a house a region does not use, or a glitch) is never stored: it would mark every item sold out.
  if (!auctions.length) {
    log(`house ${id}: no auctions, skipped`);
    return null;
  }
  const lastModified = items.lastModified ?? commodities.lastModified;
  const time = snapshotHour(lastModified, Date.now() / 1_000);
  const points = summarizeHouse(time, auctions);
  if (meta.houses.find((h) => h.id === id)?.snapshot === time) return { time, lastModified, points, stored: true };
  // Estimated sales since the previous snapshot (state kept next to the data, never published).
  const prevState = readJson<{ t: number; a: AuctionState } | null>(join(dataDir, "state", `${id}.json`), null, true);
  // A list that shrank by half or more since the previous snapshot is a partial answer: prices are kept, sales unknown.
  const plausible = auctionCountPlausible(prevState?.a ?? null, auctions.length);
  const reposts = new Map<number, number>();
  const sold = plausible ? estimateSold(prevState?.a ?? null, prevState?.t ?? 0, auctions, time, reposts) : null;
  if (sold) log(`house ${id}: ${[...reposts.values()].reduce((a, b) => a + b, 0)} units cancelled and reposted, not counted as sold`);
  const fields = variantFields(auctions);
  const variants = summarizeVariants(auctions);
  log(`house ${id}: variant fields rand ${fields.rand}, bonus_lists ${fields.bonus}, modifiers ${fields.modifiers}, seed ${fields.seed}; ${Object.keys(variants).length} items with variants`);
  log(`house ${id}: ${auctions.length} auctions${plausible ? "" : `, under half of the previous ${Object.keys(prevState!.a).length}: sales not estimated`}`);
  // Sold out (audit W9): only when sales are counted, so a partial or too-late list never marks items as gone.
  const soldOut = sold ? goneItems(prevState!.a, new Set(auctions.map((a) => a.item?.id))) : [];
  return { time, lastModified, points, stored: false, sold, state: auctionState(auctions), soldOut, variants };
}

/** Add a snapshot to the house's history (h2/, 256 files) and write its latest prices. */
function storeHouse(house: (typeof HOUSES)[number], snap: Snapshot, meta: Meta): void {
  const { time, points, sold } = snap;
  const v2Dir = join(dataDir, "h2", String(house.id));
  const latest: Record<string, LatestRow> = {};
  // Items first seen on this house in the last week (new/{house}.json; media/ROADMAP.md F5).
  const fresh: Record<string, [number, number]> = {};
  const keepLatest = (id: string, history: ItemHistory) => {
    // Items not listed this hour keep their history; their latest row shows the last time they were seen.
    const row = latestFor(history, time);
    if (row) latest[id] = row;
    const first = newRow(history, time);
    if (first) fresh[id] = first;
  };
  if (existsSync(join(v2Dir, "0.json"))) {
    // One shard at a time (since 3 Dec 2026): a house's whole history as parsed JSON outgrew the VM's small heap.
    const bySh = new Map<number, [number, PricePoint][]>();
    for (const [id, point] of points) {
      const s = shardOfV2(id);
      if (!bySh.has(s)) bySh.set(s, []);
      bySh.get(s)!.push([id, point]);
    }
    const goneBySh = new Map<number, number[]>();
    for (const id of snap.soldOut ?? []) {
      const s = shardOfV2(id);
      if (!goneBySh.has(s)) goneBySh.set(s, []);
      goneBySh.get(s)!.push(id);
    }
    for (let s = 0; s < SHARDS_V2; s++) {
      const path = join(v2Dir, `${s}.json`);
      const shard = readJson<Shard>(path, emptyShard());
      for (const [id, point] of bySh.get(s) ?? []) {
        const key = String(id);
        shard.items[key] = addPoint(shard.items[key] ?? { h: [], d: [] }, point, time, sold ? (sold.get(id) ?? 0) : undefined);
      }
      for (const id of goneBySh.get(s) ?? []) {
        const history = shard.items[String(id)];
        if (history) shard.items[String(id)] = withSoldOut(history, id, time, sold);
      }
      for (const [id, history] of Object.entries(shard.items)) keepLatest(id, history);
      writeJson(path, shard);
    }
    finishHouse(house, snap, meta, latest, fresh);
    return;
  }

  const histories = new Map<string, ItemHistory>();
  // The v2 layout (256 files); a house without it is migrated from the v1 layout (32 files), read once.
  const shardFiles = existsSync(join(v2Dir, "0.json"))
    ? Array.from({ length: SHARDS_V2 }, (_, s) => join(v2Dir, `${s}.json`))
    : Array.from({ length: SHARDS }, (_, s) => join(dataDir, "history", String(house.id), `${s}.json`));
  for (const path of shardFiles) for (const [id, h] of Object.entries(readJson<Shard>(path, emptyShard()).items)) histories.set(id, h);

  for (const [id, point] of points) {
    const key = String(id);
    histories.set(key, addPoint(histories.get(key) ?? { h: [], d: [] }, point, time, sold ? (sold.get(id) ?? 0) : undefined));
  }
  for (const id of snap.soldOut ?? []) {
    const history = histories.get(String(id));
    if (history) histories.set(String(id), withSoldOut(history, id, time, sold));
  }

  // Since 2 Dec 2026 only the v2 layout is written: every app since 0.3.0 (18 Nov) reads it, and writing the v1 copy
  // too doubled each run's writes and push (about 440 MB) on the collector VM. history/ keeps its last version.
  const v2: Shard[] = Array.from({ length: SHARDS_V2 }, emptyShard);
  for (const [id, history] of histories) {
    v2[shardOfV2(Number(id))]!.items[id] = history;
    keepLatest(id, history);
  }
  histories.clear();
  v2.forEach((shard, s) => writeJson(join(v2Dir, `${s}.json`), shard));
  finishHouse(house, snap, meta, latest, fresh);
}

/** The history with one sold-out row (store.ts soldOutPoint) and the item's counted sales, or unchanged. */
function withSoldOut(history: ItemHistory, id: number, time: number, sold: Map<number, number> | null | undefined): ItemHistory {
  const point = soldOutPoint(history, time);
  return point ? addPoint(history, point, time, sold ? (sold.get(id) ?? 0) : undefined) : history;
}

function finishHouse(house: (typeof HOUSES)[number], snap: Snapshot, meta: Meta, latest: Record<string, LatestRow>, fresh: Record<string, [number, number]> = {}): void {
  const { time, points, sold } = snap;
  writeJson(join(dataDir, "latest", `${house.id}.json`), { t: time, items: latest });
  // New on the auction house: { t, items: { [itemId]: [first hour index, market price then] } }, rewritten every snapshot.
  writeJson(join(dataDir, "new", `${house.id}.json`), { t: time, items: fresh });
  // Gear variants: rewritten every snapshot (only what is listed now); no file while no item shows two variants.
  if (snap.variants) {
    const path = join(dataDir, "variants", `${house.id}.json`);
    if (Object.keys(snap.variants).length) writeJson(path, { t: time, items: snap.variants });
    else if (existsSync(path)) rmSync(path);
  }
  const entry = { id: house.id, realm: house.realm, faction: house.faction, snapshot: time, lastModified: snap.lastModified, items: points.size };
  meta.houses = [...meta.houses.filter((h) => h.id !== house.id), entry].sort((a, b) => a.id - b.id);
  // The new auction state (what the next snapshot's sales are counted against) waits in state/pending/ until the prices
  // are published: collector/publish.sh moves it to state/ after a successful publish (audit W3). A retry, or the next
  // run after a run that died, counts this snapshot's sales again from the old state instead of finding none. Off the
  // collector (memory test) there is no state.
  if (snap.state) writeJson(join(dataDir, "state", "pending", `${house.id}.json`), { t: time, a: snap.state });
  log(`house ${house.id}: ${points.size} items, sold ${sold ? [...sold.values()].reduce((a, b) => a + b, 0) : "n/a"} @ ${new Date(time * 1000).toISOString()}`);
}

async function main(): Promise<void> {
  const started = Date.now();
  const bearer = await token();
  const meta = readJson<Meta>(join(dataDir, "meta.json"), { v: 1, updated: 0, iconBase: "", houses: [] });
  const catalog = readJson<Record<string, CatalogRow>>(join(dataDir, "items.json"), {});
  const seen = new Set<number>();
  meta.region = REGION;
  const found = await discoverHouses(bearer);
  meta.discovery = found?.discovery ?? meta.discovery;
  // Hardcore houses (collector/regions.ts hardcoreHouses): the ones found now, and the ones already being collected
  // (realm "hc" in meta.json), so an hour whose discovery fails still collects them.
  const extra = [...(found?.hardcore ?? []), ...meta.houses.filter((h) => h.realm === "hc" && (h.faction === "alliance" || h.faction === "horde" || h.faction === "blackwater")).map((h) => ({ id: h.id, realm: "hc", faction: h.faction as HouseDef["faction"] }))];
  const houses: HouseDef[] = [...HOUSES];
  for (const h of extra) if (!houses.some((x) => x.id === h.id)) houses.push(h);
  if (houses.length > HOUSES.length) log(`Hardcore houses collected: ${houses.slice(HOUSES.length).map((h) => `${h.id} ${h.faction}`).join(", ")}`);

  let stored = 0;
  let fetchMs = 0;
  let storeMs = 0;
  for (const house of houses) {
    const t0 = Date.now();
    const snap = await fetchHouse(bearer, house.id, meta);
    fetchMs += Date.now() - t0;
    if (!snap) continue;
    for (const id of snap.points.keys()) seen.add(id);
    if (snap.stored) {
      log(`house ${house.id}: snapshot ${new Date(snap.time * 1000).toISOString()} already stored`);
      continue;
    }
    // The auction list is gone by now (fetchHouse keeps only its summary): the history is loaded on a smaller heap.
    const t1 = Date.now();
    storeHouse(house, snap, meta);
    storeMs += Date.now() - t1;
    log(`house ${house.id}: fetched in ${Math.round((t1 - t0) / 1000)} s, stored in ${Math.round((Date.now() - t1) / 1000)} s`);
    stored++;
  }
  const catalogStarted = Date.now();

  // Catalog: names (en/fr), quality, class, subclass and icon for items not seen before. Every recipe reagent and
  // crafted item is named too (0.13.1), even before it is first listed, so the Crafting card and search show names.
  const recipeFile = new URL("../src/data/recipes.json", import.meta.url);
  if (existsSync(recipeFile)) {
    const book = JSON.parse(readFileSync(recipeFile, "utf8")) as { recipes: [number, number, number, number, number, [number, number][]][] };
    for (const r of book.recipes) {
      seen.add(r[2]);
      for (const [id] of r[5]) seen.add(id);
    }
  }
  const missing = [...seen].filter((id) => !catalog[id]).slice(0, CATALOG_PER_RUN);
  // Tooltips are the same in every region: only the US run keeps them.
  const tips = REGION === "us" ? loadTips() : null;
  const tipsChanged = new Set<number>();
  const keepTip = (id: number, body: unknown) => {
    if (!tips) return;
    tips[tipShard(id)]!.items[id] = tipEntry(body);
    tipsChanged.add(tipShard(id));
  };
  let iconBase = meta.iconBase;
  let fetched = 0;
  let failed = 0;
  await pool(missing, 6, async (id) => {
    type ItemBody = { name?: Record<string, string>; quality?: { type?: string }; item_class?: { id: number }; item_subclass?: { id: number }; preview_item?: unknown };
    type MediaBody = { assets?: { key: string; value: string }[] };
    // Some vanilla items are only in the Classic Era static data, not Forever's: fall back on 404.
    let ns = STATIC;
    let item = await api<ItemBody>(bearer, `/data/wow/item/${id}`, ns, 6);
    if (item.status === 404) item = await api<ItemBody>(bearer, `/data/wow/item/${id}`, (ns = FALLBACK_STATIC), 6);
    const media = item.body ? await api<MediaBody>(bearer, `/data/wow/media/item/${id}`, ns, 6) : null;
    if (!item.body?.name) {
      failed++;
      return;
    }
    const iconUrl = media?.body?.assets?.find((a) => a.key === "icon")?.value ?? "";
    const slash = iconUrl.lastIndexOf("/");
    if (!iconBase && slash > 0) iconBase = iconUrl.slice(0, slash + 1);
    const icon = slash > 0 ? iconUrl.slice(slash + 1).replace(/\.jpg$/, "") : "";
    catalog[id] = [
      item.body.name.en_US ?? "",
      item.body.name.fr_FR ?? item.body.name.en_US ?? "",
      QUALITY[item.body.quality?.type ?? ""] ?? 1,
      item.body.item_class?.id ?? -1,
      item.body.item_subclass?.id ?? -1,
      icon,
    ];
    keepTip(id, item.body);
    fetched++;
  });
  writeJson(join(dataDir, "items.json"), catalog);
  // Tooltips for items catalogued before 1.6 (one call each), within a time budget.
  if (tips) {
    const tipStarted = Date.now();
    const noTip = Object.keys(catalog).map(Number).filter((id) => !tips[tipShard(id)]!.items[id]).slice(0, TIPS_PER_RUN);
    // Tooltips built from the game's own tables (collector/game-apply.ts) because Blizzard had none: asked again a
    // few at a time, and replaced only once Blizzard has a real tooltip (it adds durability, sets and sockets).
    const fromTables = new Set(
      Object.keys(catalog).map(Number).filter((id) => tips[tipShard(id)]!.items[id]?.g).sort(() => Math.random() - 0.5).slice(0, TABLE_TIPS_PER_RUN),
    );
    noTip.push(...fromTables);
    let tipFailed = 0;
    let tipFetched = 0;
    await pool(noTip, 6, async (id) => {
      if (Date.now() - tipStarted > TIPS_MAX_MS) return;
      try {
        let res = await api<unknown>(bearer, `/data/wow/item/${id}`, STATIC, 3);
        if (res.status === 404) res = await api<unknown>(bearer, `/data/wow/item/${id}`, FALLBACK_STATIC, 3);
        if (fromTables.has(id)) {
          if ((res.body as { preview_item?: unknown } | null)?.preview_item) {
            keepTip(id, res.body);
            tipFetched++;
          }
        } else if (res.body) {
          keepTip(id, res.body);
          tipFetched++;
        } else if (res.status === 404) keepTip(id, {});
        else tipFailed++;
      } catch {
        tipFailed++;
      }
    });
    for (const k of tipsChanged) writeJson(join(dataDir, "tip", `${k}.json`), tips[k]);
    const have = tips.reduce((n, s) => n + Object.keys(s.items).length, 0);
    log(`tooltips +${tipFetched + fetched}, ${tipFailed} failed (${have} of ${Object.keys(catalog).length} items) in ${Math.round((Date.now() - tipStarted) / 1000)} s`);
  }
  meta.updated = Math.floor(Date.now() / 1_000);
  meta.iconBase = iconBase;
  writeJson(join(dataDir, "meta.json"), meta);
  // For collector/publish.sh: how many houses got a new snapshot (0: Blizzard has not refreshed, nothing to publish).
  writeJson(join(dataDir, "state", "last-collect.json"), { stored, at: meta.updated });
  log(`catalog +${fetched}, ${failed} failed (total ${Object.keys(catalog).length}, ${Math.max(0, seen.size - Object.keys(catalog).length)} still missing) in ${Math.round((Date.now() - catalogStarted) / 1000)} s`);
  // "done in" is the whole collect step: fetching the 12 houses, storing the new snapshots and the catalog.
  log(`collect done in ${Math.round((Date.now() - started) / 1000)} s (fetch ${Math.round(fetchMs / 1000)} s, store ${Math.round(storeMs / 1000)} s, catalog ${Math.round((Date.now() - catalogStarted) / 1000)} s)`);
}

/**
 * The ruleset and auction house indexes (two small calls): a ruleset or house that appears after launch, such as
 * Hardcore, is logged and kept in meta.json `discovery`, so it can be added to collector/regions.ts. Null on failure.
 */
async function discoverHouses(bearer: string): Promise<{ discovery: Discovery; hardcore: HouseDef[] } | null> {
  try {
    const rulesets = await api<{ rulesets?: { id: number; name?: unknown }[] }>(bearer, "/data/wow/ruleset/index", DYNAMIC, 2);
    const list = rulesets.body?.rulesets ?? [];
    if (!list.length) return null;
    const houses: number[] = [];
    const indexes: RulesetHouses[] = [];
    // Every ruleset lists the same houses today; a new ruleset may bring its own, so each one is read.
    for (const r of list) {
      const index = await api<{ auctions?: { id: number; name?: unknown }[] }>(bearer, `/data/wow/ruleset/${r.id}/auctions/index`, DYNAMIC, 2);
      const auctions = (index.body?.auctions ?? []).filter((h) => Number.isInteger(h?.id));
      for (const h of auctions) houses.push(h.id);
      indexes.push({ ruleset: r, auctions });
    }
    const found = discover(list, houses, HOUSES, Math.floor(Date.now() / 1_000), REGION_UNUSED[REGION]);
    if (found.newRulesets.length) log(`new ruleset(s) in ${REGION}: ${found.newRulesets.map((r) => `${r.id} ${r.name}`).join(", ")}`);
    if (found.newHouses.length) log(`house(s) listed in ${REGION} but not collected: ${found.newHouses.join(", ")}`);
    const hardcore = process.env.GOLDLINE_HARDCORE === "off" ? [] : hardcoreHouses(indexes, HOUSES);
    return { discovery: found, hardcore };
  } catch (error) {
    log(`discovery failed: ${error instanceof Error ? error.message : error}`);
    return null;
  }
}

/** The 64 tooltip shards; a shard written by an older TIP_VERSION starts empty, so its items are read again. */
function loadTips(): TipShard[] {
  return Array.from({ length: TIP_SHARDS }, (_, k) => {
    const shard = readJson<TipShard>(join(dataDir, "tip", `${k}.json`), { v: TIP_VERSION, items: {} }, true);
    return shard.v === TIP_VERSION ? shard : { v: TIP_VERSION, items: {} };
  });
}

const QUALITY: Record<string, number> = { POOR: 0, COMMON: 1, UNCOMMON: 2, RARE: 3, EPIC: 4, LEGENDARY: 5, ARTIFACT: 6 };

/**
 * `--memory-test --house <id>` (collector/memory-check.sh, on a copy of the data only): stores one made-up snapshot,
 * the house's latest prices an hour after its last snapshot, without asking Blizzard, to measure the store step's
 * memory on the full history.
 */
function memoryTest(houseId: number): void {
  const meta = readJson<Meta>(join(dataDir, "meta.json"), { v: 1, updated: 0, iconBase: "", houses: [] });
  const house = HOUSES.find((h) => h.id === houseId);
  const last = meta.houses.find((h) => h.id === houseId)?.snapshot;
  if (!house || !last) throw new Error(`house ${houseId} has no snapshot`);
  const time = last + 3_600;
  const rows = readJson<{ items: Record<string, LatestRow> }>(join(dataDir, "latest", `${houseId}.json`), { items: {} }).items;
  const points = new Map<number, PricePoint>();
  for (const [id, r] of Object.entries(rows)) points.set(Number(id), { time, minBuyout: r[0], market: r[1], listed: r[2], auctions: r[3] });
  storeHouse(house, { time, lastModified: null, points, stored: false, sold: null }, meta);
}

if (process.argv.includes("--memory-test")) {
  const i = process.argv.indexOf("--house");
  memoryTest(Number(process.argv[i + 1]));
} else {
  main().catch((error) => {
    console.error(error instanceof Error ? error.message : error);
    process.exit(1);
  });
}
