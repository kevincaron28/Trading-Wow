/**
 * Collector looks list (26 Dec 2026, ROADMAP F12): gear that costs far more than gear just as good, so its price is most
 * likely for how it looks (WoW Forever has a transmogrifier), found from the game's own item texts and our own prices.
 *
 * Reference: for each bind-on-equip piece, the median 7-day price of the other pieces of the same slot and armor or weapon
 * type that are at least as good (stats, armor and damage per second within 5%) and can be worn at about the same level
 * (from 12 levels below to 5 above). A piece is listed when it sells MIN_SOLD_DAY time or more a day over the week, costs at
 * least MIN_PRICE and MIN_RATIO times that median, and at least MIN_PEERS such pieces are on sale to compare with. Pieces
 * with a special effect or a weapon-skill bonus are left out: those can be the reason for the price. Items sold with random suffixes ("of the Bear") are left out on both sides: they share one
 * item id, so their prices are mixed. A high price can have another reason (a set, a rare use), so the list never says why.
 *
 * Run from the repo root with a copy of the data branch's items.json, tip/, latest/ and variants/ folders:
 *   node collector/build-transmog.ts <data dir>      (writes src/data/transmog.ts)
 */
import { readdirSync, readFileSync, writeFileSync } from "node:fs";
import { join } from "node:path";

type TipLine = [string, string?, string?];
type Tips = Record<string, { en?: TipLine[] }>;
/** items.json row: [en, fr, quality, class, subclass, icon]. */
type CatalogRow = [string, string, number, number, number, string];
/** latest/ row: [min, market, listed, auctions, market 24 h ago, 7-day average, sold in 24 h, market at the last snapshot, sold a day over 7 days (-1 unknown)]. */
type PriceRow = number[];

/** US PvP Horde, the busiest house. */
export const HOUSE = 113;
export const MIN_RATIO = 4;
export const MIN_PRICE = 10_000;
export const MIN_PEERS = 3;
export const MIN_SOLD_DAY = 1;
const AS_GOOD = 0.95;
const LEVELS_BELOW = 12;
const LEVELS_ABOVE = 5;

export interface Gear {
  boe: boolean;
  /** Slot and armor or weapon type ("Head/Leather"); empty when the tooltip has none. */
  kind: string;
  level: number;
  stats: number;
  armor: number;
  dps: number;
  effects: number;
}

const SLOTS = new Set(["Head", "Shoulder", "Chest", "Waist", "Legs", "Feet", "Wrist", "Hands", "Back", "Main Hand", "Off Hand", "One-Hand", "Two-Hand", "Held In Off-hand", "Ranged"]);
/** Spell and attack power come in bigger numbers than the main stats: weighed down so a piece's total stays comparable. */
const WEIGHT: Record<string, number> = { "Spell Power": 0.6, "Attack Power": 0.5, "Spell Damage": 0.6, "Spell Healing": 0.4 };
const SKILLS = /^(Axes?|Swords?|Daggers?|Maces?|Bows?|Guns?|Crossbows?|Fishing|Mining|Herbalism|Skinning|Two-Handed .+)$/;
const num = (s: string): number => Number(s.replace(/,/g, ""));

/** What a gear tooltip says, as numbers. */
export function readGear(lines: readonly TipLine[]): Gear {
  const g: Gear = { boe: false, kind: "", level: 0, stats: 0, armor: 0, dps: 0, effects: 0 };
  for (const [left, , right] of lines) {
    let m: RegExpExecArray | null;
    if (left === "Binds when equipped") g.boe = true;
    else if (SLOTS.has(left)) g.kind ||= `${left}/${right ?? ""}`;
    else if ((m = /^Requires Level (\d+)$/.exec(left))) g.level = Number(m[1]);
    else if ((m = /^([\d,]+) Armor$/.exec(left))) g.armor = num(m[1]!);
    else if ((m = /^\(([\d.]+) damage per second\)$/.exec(left))) g.dps = Number(m[1]);
    else if ((m = /^\+(\d+) (.+)$/.exec(left)) && SKILLS.test(m[2]!)) g.effects++;
    else if (m) g.stats += Number(m[1]) * (WEIGHT[m[2]!] ?? 1);
    else if (/^(Equip|Use|Chance on hit):/.test(left)) g.effects++;
  }
  return g;
}

/** At least as good as `a`, and wearable at about the same level. */
export function asGood(a: Gear, b: Gear): boolean {
  return b.kind === a.kind && b.level >= a.level - LEVELS_BELOW && b.level <= a.level + LEVELS_ABOVE && b.stats >= a.stats * AS_GOOD
    && b.armor >= a.armor * AS_GOOD && b.dps >= a.dps * AS_GOOD;
}

export function median(xs: readonly number[]): number {
  const s = [...xs].sort((a, b) => a - b), mid = s.length >> 1;
  return s.length % 2 ? s[mid]! : (s[mid - 1]! + s[mid]!) / 2;
}

/** The 7-day average, else the market price now; 0 when none is on sale. */
const price = (r: PriceRow | undefined): number => (r && r[2]! > 0 ? r[5] || r[1] || 0 : 0);

export interface Look { item: number; price: number; reference: number; peers: number }

/** Every piece that costs MIN_RATIO times gear just as good, dearest compared with its reference first. */
export function collectorLooks(tips: Tips, catalog: Record<string, CatalogRow>, prices: Record<string, PriceRow>, randomSuffix: ReadonlySet<string>): Look[] {
  const gear: { id: string; g: Gear; p: number }[] = [];
  for (const [id, tip] of Object.entries(tips)) {
    const cls = catalog[id]?.[3];
    if ((cls !== 2 && cls !== 4) || randomSuffix.has(id)) continue;
    const g = readGear(tip.en ?? []), p = price(prices[id]);
    if (g.boe && g.kind && p > 0) gear.push({ id, g, p });
  }
  const byKind = new Map<string, typeof gear>();
  for (const x of gear) byKind.set(x.g.kind, [...(byKind.get(x.g.kind) ?? []), x]);
  const out: Look[] = [];
  for (const x of gear) {
    if (x.p < MIN_PRICE || x.g.effects > 0 || (prices[x.id]![8] ?? 0) < MIN_SOLD_DAY) continue;
    const peers = byKind.get(x.g.kind)!.filter((y) => y !== x && asGood(x.g, y.g)).map((y) => y.p);
    if (peers.length < MIN_PEERS) continue;
    const reference = median(peers);
    if (x.p >= reference * MIN_RATIO) out.push({ item: Number(x.id), price: Math.round(x.p), reference: Math.round(reference), peers: peers.length });
  }
  return out.sort((a, b) => b.price / b.reference - a.price / a.reference || a.item - b.item);
}

/** Item ids whose auctions carry random suffixes (variants/ keys "b<bonus>"). */
export function randomSuffixes(variants: { items: Record<string, [string, ...unknown[]][]> }): Set<string> {
  return new Set(Object.entries(variants.items).filter(([, rows]) => rows.some((r) => String(r[0]).startsWith("b"))).map(([id]) => id));
}

/** src/data/transmog.ts as written by this script. */
export function transmogModule(looks: readonly Look[], built: string): string {
  return [
    "// Written by collector/build-transmog.ts from the game's own item texts and our prices (data branch). Do not edit.",
    `/** Gear that cost at least ${MIN_RATIO} times gear just as good on ${built} (US PvP Horde), most first. */`,
    `export const COLLECTOR_LOOKS: readonly number[] = ${JSON.stringify(looks.map((l) => l.item))};`,
    "",
  ].join("\n");
}

if (import.meta.url === `file://${process.argv[1]}`) {
  const dir = process.argv[2];
  if (!dir) throw new Error("usage: node collector/build-transmog.ts <data dir with items.json, tip/, latest/ and variants/>");
  const read = <T>(...p: string[]): T => JSON.parse(readFileSync(join(dir, ...p), "utf8")) as T;
  const catalog = read<Record<string, CatalogRow>>("items.json"), latest = read<{ t: number; items: Record<string, PriceRow> }>("latest", `${HOUSE}.json`);
  const tips: Tips = {};
  for (const f of readdirSync(join(dir, "tip"))) if (f.endsWith(".json")) Object.assign(tips, read<{ items: Tips }>("tip", f).items);
  const looks = collectorLooks(tips, catalog, latest.items, randomSuffixes(read("variants", `${HOUSE}.json`)));
  writeFileSync("src/data/transmog.ts", transmogModule(looks, new Date(latest.t * 1000).toISOString().slice(0, 10)));
  const gold = (c: number) => `${(c / 10_000).toFixed(1)}g`;
  for (const l of looks) console.log(`${(l.price / l.reference).toFixed(1).padStart(6)}x  ${gold(l.price).padStart(8)}  as good: ${gold(l.reference).padStart(7)} (${l.peers})  ${l.item} ${catalog[String(l.item)]?.[0]}`);
  console.log(`${looks.length} pieces`);
}
