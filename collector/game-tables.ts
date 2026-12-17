/**
 * WoW Forever's own item tables (17 Dec 2026): the game client's DB2 tables with Blizzard's hotfixes applied, as
 * wago.tools exports them (product `wowf`, `useHotfixes=1`). They fill what Blizzard's item API leaves out.
 *
 * Why: on 17 Dec 2026, 319 of the 7,949 items listed on the US auction houses had no item data in Blizzard's API
 * (Forever's new items, ids 216xxx to 288xxx: name only, or nothing), and where both exist the API was behind the game
 * on about 2% of items (quality, vendor price, required level, stats). Checked against the live client (an auction addon's
 * item cache, build 71427): these tables matched the game on 100% of names and qualities and on every recipe's reagents,
 * Blizzard's API on 99.8% of qualities and 94% of recipes.
 *
 * `collector/game-items.ts` downloads the tables once a day and writes the compact `GameItem` records below to
 * state/game-items.json; `collector/collect.ts` uses them for catalog rows and tooltips (`correctTip`, `gameTipEntry`).
 * Everything here is pure (no network) apart from `latestBuild` and `downloadTable`.
 */
import type { TipColor, TipEntry, TipLine } from "./tooltips.ts";

export const WAGO = "https://wago.tools";
export const PRODUCT = "wowf";

/** The newest build wago.tools lists for WoW Forever, such as "1.60.1.71427". */
export async function latestBuild(fetcher: typeof fetch = fetch): Promise<string> {
  const res = await fetcher(`${WAGO}/api/builds`, { signal: AbortSignal.timeout(30_000) });
  if (!res.ok) throw new Error(`wago builds: HTTP ${res.status}`);
  const list = ((await res.json()) as Record<string, { version: string }[]>)[PRODUCT];
  if (!Array.isArray(list) || !list[0]?.version) throw new Error(`wago builds: no ${PRODUCT} build`);
  return list[0].version;
}

/** One table as CSV text, hotfixes applied; `locale` (frFR) for the French texts. */
export async function downloadTable(name: string, build: string, locale = "", fetcher: typeof fetch = fetch): Promise<string> {
  const url = `${WAGO}/db2/${name}/csv?build=${build}&useHotfixes=1${locale ? `&locale=${locale}` : ""}`;
  for (let attempt = 0; ; attempt++) {
    try {
      const res = await fetcher(url, { signal: AbortSignal.timeout(120_000) });
      if (res.ok) {
        const text = await res.text();
        if (!text.startsWith("ID,") && !text.includes(",ID,") && !/^\w+_lang,/.test(text)) throw new Error(`${name}: not a CSV`);
        return text;
      }
      if (res.status < 500 && res.status !== 429) throw new Error(`${name}: HTTP ${res.status}`);
    } catch (error) {
      if (attempt >= 2) throw error;
    }
    await new Promise((r) => setTimeout(r, 3_000 * (attempt + 1)));
  }
}

/** Tables read (file name = table, `.fr` for the French copy). */
export const TABLES: readonly { name: string; fr?: boolean }[] = [
  { name: "ItemSparse", fr: true },
  { name: "Item" },
  { name: "ItemModifiedAppearance" },
  { name: "ItemAppearance" },
  { name: "ItemSubClass", fr: true },
  { name: "RandPropPoints" },
  { name: "ItemArmorQuality" },
  { name: "ItemArmorTotal" },
  { name: "ItemArmorShield" },
  { name: "ArmorLocation" },
  { name: "ItemDamageOneHand" },
  { name: "ItemDamageTwoHand" },
  { name: "ItemDamageOneHandCaster" },
  { name: "ItemDamageTwoHandCaster" },
  { name: "ItemXItemEffect" },
  { name: "ItemEffect" },
  { name: "Spell", fr: true },
  { name: "SpellEffect" },
  { name: "SpellMisc" },
  { name: "SpellDuration" },
  { name: "SkillLineAbility" },
  { name: "SpellReagents" },
];

/**
 * Rows of a CSV export as objects (quoted fields, doubled quotes, commas and newlines inside quotes). `columns` keeps
 * only those columns and `where` only the rows it accepts, so big tables stay small in memory.
 */
export function parseCsv(text: string, columns?: readonly string[], where?: (row: Record<string, string>) => boolean): Record<string, string>[] {
  const out: Record<string, string>[] = [];
  let keep: (readonly [string, number])[] | null = null;
  let row: string[] = [];
  let field = "";
  let quoted = false;
  const endRow = () => {
    row.push(field);
    field = "";
    if (!keep) keep = row.map((h, i) => [h, i] as const).filter(([h]) => !columns || columns.includes(h));
    else if (row.length > 1) {
      const obj: Record<string, string> = {};
      for (const [h, i] of keep) obj[h] = row[i] ?? "";
      if (!where || where(obj)) out.push(obj);
    }
    row = [];
  };
  for (let i = 0; i < text.length; i++) {
    const c = text[i]!;
    if (quoted) {
      if (c === '"') {
        if (text[i + 1] === '"') {
          field += '"';
          i++;
        } else quoted = false;
      } else field += c;
    } else if (c === '"') quoted = true;
    else if (c === ",") {
      row.push(field);
      field = "";
    } else if (c === "\n") endRow();
    else if (c !== "\r") field += c;
  }
  if (field !== "" || row.length) endRow();
  return out;
}

/**
 * One item as the game shows it. Short keys keep state/game-items.json small (about 26,000 items).
 * Stats, armour and weapon damage are computed the way the client does (item level budget × the item's percentages,
 * checked on 17 Dec 2026 against Blizzard's own tooltips: stats 2,296 of 2,372 items, armour 4,087 of 4,175).
 */
export interface GameItem {
  /** English and French names (f only when the French table has the item). */
  n: string;
  f?: string;
  /** Quality, item class, subclass, icon file id (Blizzard's render server serves icons by that id). */
  q: number;
  c: number;
  s: number;
  ic: number;
  /** Item level, required level, inventory type, bonding (1 picked up, 2 equipped, 3 used, 4 quest). */
  il: number;
  rl: number;
  inv: number;
  bd: number;
  /** Vendor sell and buy prices in copper. */
  sp: number;
  bp: number;
  /** Uniqueness: the most one can carry ("Unique", "Unique (n)"). */
  u?: number;
  /** Flavour text. */
  d?: string;
  df?: string;
  /** Stats as [stat id, amount]. */
  st?: [number, number][];
  ar?: number;
  /** Weapon: min, max damage, speed in ms. */
  w?: [number, number, number];
  /** Item spells: [trigger (0 use, 1 equip, 2 chance on hit), English, French]. */
  fx?: [number, string, string][];
  /** How many Use/Equip/Chance on hit effects the item has, read or not (0: none, so Blizzard's old ones are gone). */
  fxn?: number;
  /** Required skill and rank ("Requires Alchemy (275)"): the skill line id. */
  rs?: [number, number];
}

export interface GameItems {
  v: 1;
  build: string;
  at: number;
  items: Record<string, GameItem>;
  /** Weapon and armour subclass names (see `subclassNames`). */
  subclasses?: SubclassNames;
}

type Row = Record<string, string>;
const num = (v: string | undefined): number => {
  const n = Number(v);
  return Number.isFinite(n) ? n : 0;
};
const byId = (rows: Row[], key = "ID"): Map<string, Row> => new Map(rows.map((r) => [r[key]!, r]));

/** RandPropPoints column for each inventory type (0 head/chest/legs/two-hand, 1 shoulders/waist/feet/hands/trinket, 2 neck/wrist/finger/back/shield/off-hand, 3 one-hand, 4 ranged). */
export const BUDGET_COLUMN: Record<number, number> = {
  1: 0, 2: 2, 3: 1, 5: 0, 6: 1, 7: 0, 8: 1, 9: 2, 10: 1, 11: 2, 12: 1, 13: 3, 14: 2, 15: 4, 16: 2, 17: 0, 20: 0, 21: 3, 22: 3,
  23: 2, 25: 4, 26: 4, 28: 4,
};

const budgetPrefix = (q: number): "Good" | "Superior" | "Epic" => (q <= 2 ? "Good" : q === 3 ? "Superior" : "Epic");

/** Stat amounts from the item level budget: round(budget × percent / 10000). */
export function itemStats(sparse: Row, rpp: Map<string, Row>): [number, number][] {
  const out: [number, number][] = [];
  const col = BUDGET_COLUMN[num(sparse.InventoryType)];
  const points = rpp.get(sparse.ItemLevel ?? "");
  if (col === undefined || !points) return out;
  const budget = num(points[`${budgetPrefix(num(sparse.OverallQualityID))}F_${col}`]);
  for (let k = 0; k < 10; k++) {
    const stat = num(sparse[`StatModifier_bonusStat_${k}`]);
    const pct = num(sparse[`StatPercentEditor_${k}`]);
    if (stat < 0 || !pct) continue;
    const amount = Math.round((budget * pct) / 10_000);
    if (amount) out.push([stat, amount]);
  }
  return out;
}

const ARMOR_COLUMN: Record<number, [string, string]> = {
  1: ["Cloth", "Clothmodifier"],
  2: ["Leather", "Leathermodifier"],
  3: ["Mail", "Chainmodifier"],
  4: ["Plate", "Platemodifier"],
};

interface ArmorTables {
  quality: Map<string, Row>;
  total: Map<string, Row>;
  shield: Map<string, Row>;
  location: Map<string, Row>;
}

/** Armour of an armour item (class 4): cloth to plate from the totals × slot × quality, shields from their own table. */
export function itemArmor(cls: number, sub: number, sparse: Row, t: ArmorTables): number {
  if (cls !== 4) return 0;
  const il = sparse.ItemLevel ?? "";
  const q = num(sparse.OverallQualityID);
  let inv = num(sparse.InventoryType);
  if (sub === 6) return num(t.shield.get(il)?.[`Quality_${q}`]);
  // Cloaks are cloth whatever their subclass says.
  const armorSub = inv === 16 ? 1 : sub;
  const column = ARMOR_COLUMN[armorSub];
  if (!column) return 0;
  if (inv === 20) inv = 5; // robe = chest
  const total = num(t.total.get(il)?.[column[0]]);
  const loc = num(t.location.get(String(inv))?.[column[1]]);
  const qual = num(t.quality.get(il)?.[`Qualitymod_${q}`]);
  return total && loc && qual ? Math.floor(total * loc * qual + 0.5) : 0;
}

/** Weapon damage from the dps tables (melee only: ranged weapons keep Blizzard's numbers, their table did not match). */
export function weaponDamage(cls: number, sub: number, sparse: Row, dps: Record<string, Map<string, Row>>): [number, number, number] | undefined {
  if (cls !== 2) return undefined;
  const inv = num(sparse.InventoryType);
  const delay = num(sparse.ItemDelay);
  if (!delay || [15, 25, 26].includes(inv) || sub === 19) return undefined;
  const caster = (num(sparse.Flags_1) & 0x200) !== 0;
  const table = `${inv === 17 ? "TwoHand" : "OneHand"}${caster ? "Caster" : ""}`;
  const perSecond = num(dps[table]?.get(sparse.ItemLevel ?? "")?.[`Quality_${num(sparse.OverallQualityID)}`]);
  if (!perSecond) return undefined;
  const avg = (perSecond * delay) / 1000;
  const v = num(sparse.DmgVariance);
  return [Math.floor(avg * (1 - v / 2)), Math.floor(avg * (1 + v / 2) + 0.5), delay];
}

interface SpellTables {
  en: Map<string, Row>;
  fr: Map<string, Row>;
  effects: Map<string, Row[]>;
  misc: Map<string, Row>;
  duration: Map<string, Row>;
}

const fmtDuration = (ms: number, lang: "en" | "fr"): string => {
  const s = Math.round(ms / 1000);
  if (s >= 3600 && s % 3600 === 0) return `${s / 3600} ${lang === "fr" ? "h" : s === 3600 ? "hour" : "hours"}`;
  if (s >= 60 && s % 60 === 0) return `${s / 60} min`;
  return `${s} sec`;
};

/**
 * A spell description with its numbers filled in: $s1-$s3 and $m1-$m3 (effect amounts), $o1-$o3 (amount over the
 * duration), $t1-$t3 (tick period), $d (duration), $lsingular:plural; and the same tokens of another spell ($12345s1).
 * Null when a token is left that this does not read (formulas, variables): such a line is not shown rather than garbled.
 */
export function spellText(spellId: string, lang: "en" | "fr", t: SpellTables): string | null {
  const raw = (lang === "fr" ? t.fr.get(spellId)?.Description_lang : undefined) || t.en.get(spellId)?.Description_lang || "";
  if (!raw) return null;
  const effect = (id: string, i: number): Row | undefined => t.effects.get(id)?.find((e) => num(e.EffectIndex) === i - 1);
  const duration = (id: string): number => num(t.duration.get(t.misc.get(id)?.DurationIndex ?? "")?.Duration);
  const amount = (id: string, i: number): number => Math.abs(Math.round(num(effect(id, i)?.EffectBasePointsF)));
  let lastNumber = 0;
  let text = raw.replace(/\$(\d*)([smotd])(\d?)/g, (all, other: string, kind: string, idx: string) => {
    const id = other || spellId;
    const i = Number(idx || 1);
    let value: number | string;
    if (kind === "s" || kind === "m") {
      // An effect with a variance rolls between two numbers: "40 to 60".
      const variance = num(effect(id, i)?.Variance);
      const base = amount(id, i);
      if (variance > 0 && base > 0 && effect(id, i)) {
        const lo = Math.round(base * (1 - variance / 2));
        const hi = Math.round(base * (1 + variance / 2));
        if (lo !== hi) {
          lastNumber = hi;
          return `${lo} ${lang === "fr" ? "à" : "to"} ${hi}`;
        }
      }
      value = base;
    }
    else if (kind === "t") value = num(effect(id, i)?.EffectAuraPeriod) / 1000;
    else if (kind === "o") {
      const period = num(effect(id, i)?.EffectAuraPeriod);
      value = period ? Math.round((amount(id, i) * duration(id)) / period) : NaN;
    } else value = fmtDuration(duration(id), lang);
    if (typeof value === "number") {
      if (!Number.isFinite(value) || (kind !== "d" && !effect(id, i))) return all;
      lastNumber = value;
      return lang === "fr" ? String(value).replace(".", ",") : String(value);
    }
    if (kind === "d" && !duration(id)) return all;
    return value;
  });
  text = text.replace(/\$[lL]([^:;]*):([^;]*);/g, (_, one: string, many: string) => (lastNumber === 1 ? one : many));
  text = text.trim();
  return text.includes("$") ? null : text;
}

/** " (2 Min Cooldown)" / " (2 min de recharge.)" after a Use: line, as Blizzard writes it; empty without a cooldown. */
export function cooldown(ms: number, lang: "en" | "fr"): string {
  if (ms <= 0) return "";
  const s = Math.round(ms / 1000);
  const days = Math.floor(s / 86_400);
  const hours = Math.floor((s % 86_400) / 3600);
  let text: string;
  if (days) text = lang === "fr" ? `${days} jours${hours ? ` ${hours} h` : ""}` : `${days} Days${hours ? ` ${hours} Hr` : ""}`;
  else if (s >= 3600) text = lang === "fr" ? `${Math.round(s / 360) / 10} h` : `${Math.round(s / 360) / 10} Hr`;
  else if (s >= 60) text = lang === "fr" ? `${Math.round(s / 6) / 10} min` : `${Math.round(s / 6) / 10} Min`;
  else text = lang === "fr" ? `${s} s` : `${s} Sec`;
  return lang === "fr" ? ` (${text.replace(".", ",")} de recharge.)` : ` (${text} Cooldown)`;
}

export interface Tables {
  sparse: Row[];
  sparseFr: Row[];
  item: Row[];
  /** Item → appearance → icon, for items whose Item row has no icon (many of Forever's new items). */
  modifiedAppearance?: Row[];
  appearance?: Row[];
  subclass: Row[];
  subclassFr: Row[];
  rpp: Row[];
  armorQuality: Row[];
  armorTotal: Row[];
  armorShield: Row[];
  armorLocation: Row[];
  dps: Record<string, Row[]>;
  itemXEffect: Row[];
  itemEffect: Row[];
  spell: Row[];
  spellFr: Row[];
  spellEffect: Row[];
  spellMisc: Row[];
  spellDuration: Row[];
}

/** Every item of ItemSparse (hotfixes applied) as a GameItem. */
export function buildGameItems(t: Tables): Record<string, GameItem> {
  const item = byId(t.item);
  const fr = byId(t.sparseFr);
  const appearanceIcon = new Map((t.appearance ?? []).map((r) => [r.ID!, num(r.DefaultIconFileDataID)]));
  const iconOf = new Map<string, number>();
  for (const r of t.modifiedAppearance ?? []) {
    const icon = appearanceIcon.get(r.ItemAppearanceID!) ?? 0;
    if (icon && (!iconOf.has(r.ItemID!) || num(r.ItemAppearanceModifierID) === 0)) iconOf.set(r.ItemID!, icon);
  }
  const rpp = byId(t.rpp);
  const armor: ArmorTables = {
    quality: byId(t.armorQuality),
    total: new Map(t.armorTotal.map((r) => [r.ItemLevel!, r])),
    shield: new Map(t.armorShield.map((r) => [r.ItemLevel!, r])),
    location: byId(t.armorLocation),
  };
  const dps = Object.fromEntries(Object.entries(t.dps).map(([k, rows]) => [k, new Map(rows.map((r) => [r.ItemLevel!, r]))]));
  const effects = new Map<string, Row[]>();
  for (const e of t.spellEffect) {
    if (num(e.DifficultyID) !== 0) continue;
    const list = effects.get(e.SpellID!) ?? [];
    list.push(e);
    effects.set(e.SpellID!, list);
  }
  const spells: SpellTables = { en: byId(t.spell), fr: byId(t.spellFr), effects, misc: new Map(t.spellMisc.filter((r) => num(r.DifficultyID) === 0).map((r) => [r.SpellID!, r])), duration: byId(t.spellDuration) };
  const itemEffect = byId(t.itemEffect);
  const effectsOf = new Map<string, Row[]>();
  for (const x of t.itemXEffect) {
    const e = itemEffect.get(x.ItemEffectID!);
    if (!e) continue;
    const list = effectsOf.get(x.ItemID!) ?? [];
    list.push(e);
    effectsOf.set(x.ItemID!, list);
  }

  const out: Record<string, GameItem> = {};
  for (const r of t.sparse) {
    const id = r.ID!;
    const it = item.get(id);
    const g: GameItem = {
      n: (r.Display_lang ?? "").trim(),
      q: num(r.OverallQualityID),
      c: it ? num(it.ClassID) : -1,
      s: it ? num(it.SubclassID) : -1,
      ic: (it ? num(it.IconFileDataID) : 0) || iconOf.get(id) || 0,
      il: num(r.ItemLevel),
      rl: num(r.RequiredLevel),
      inv: num(r.InventoryType),
      bd: num(r.Bonding),
      sp: num(r.SellPrice),
      bp: num(r.BuyPrice),
    };
    if (!g.n) continue;
    const frName = fr.get(id)?.Display_lang?.trim();
    if (frName && frName !== g.n) g.f = frName;
    const maxCount = num(r.MaxCount);
    if (maxCount > 0) g.u = maxCount;
    if (r.Description_lang) g.d = r.Description_lang.trim();
    const frDesc = fr.get(id)?.Description_lang?.trim();
    if (frDesc && frDesc !== g.d) g.df = frDesc;
    const stats = itemStats(r, rpp);
    if (stats.length) g.st = stats;
    const ar = itemArmor(g.c, g.s, r, armor);
    if (ar > 0) g.ar = ar;
    const w = weaponDamage(g.c, g.s, r, dps);
    if (w) g.w = w;
    const skill = num(r.RequiredSkill);
    if (skill > 0) g.rs = [skill, num(r.RequiredSkillRank)];
    const fx: [number, string, string][] = [];
    let fxn = 0;
    for (const e of (effectsOf.get(id) ?? []).sort((a, b) => num(a.LegacySlotIndex) - num(b.LegacySlotIndex))) {
      const trigger = num(e.TriggerType);
      if (trigger > 2) continue;
      fxn++;
      const en = spellText(e.SpellID!, "en", spells);
      if (!en) continue;
      const cd = trigger === 0 ? Math.max(num(e.CoolDownMSec), num(e.CategoryCoolDownMSec)) : 0;
      fx.push([trigger, en + cooldown(cd, "en"), (spellText(e.SpellID!, "fr", spells) ?? en) + cooldown(cd, "fr")]);
    }
    if (fx.length) g.fx = fx;
    if (fxn) g.fxn = fxn;
    out[id] = g;
  }
  return out;
}

// ---- Tooltip lines ----

type Lang = "en" | "fr";
const T = {
  bind: { 1: ["Binds when picked up", "Lié quand ramassé"], 2: ["Binds when equipped", "Lié quand équipé"], 3: ["Binds when used", "Lié quand utilisé"], 4: ["Quest Item", "Objet de quête"] } as Record<number, [string, string]>,
  slot: {
    1: ["Head", "Tête"], 2: ["Neck", "Cou"], 3: ["Shoulder", "Epaule"], 4: ["Shirt", "Chemise"], 5: ["Chest", "Torse"], 6: ["Waist", "Taille"],
    7: ["Legs", "Jambes"], 8: ["Feet", "Pieds"], 9: ["Wrist", "Poignets"], 10: ["Hands", "Mains"], 11: ["Finger", "Doigt"], 12: ["Trinket", "Bijou"],
    13: ["One-Hand", "À une main"], 14: ["Off Hand", "Main gauche"], 15: ["Ranged", "À distance"], 16: ["Back", "Dos"], 17: ["Two-Hand", "Deux mains"],
    19: ["Tabard", "Tabard"], 20: ["Chest", "Torse"], 21: ["Main Hand", "Main droite"], 22: ["Off Hand", "Main gauche"], 23: ["Held In Off-hand", "Tenu(e) en main gauche"],
    25: ["Thrown", "Armes de jet"], 26: ["Ranged", "À distance"], 28: ["Relic", "Relique"],
  } as Record<number, [string, string]>,
  /** Stat names as Blizzard's tooltips write them (EN, FR), by ItemSparse stat id. */
  stat: {
    3: ["Agility", "Agilité"], 4: ["Strength", "Force"], 5: ["Intellect", "Intelligence"], 6: ["Spirit", "Esprit"], 7: ["Stamina", "Endurance"],
    12: ["Defense", "Défense"], 13: ["Dodge", "Esquive"], 14: ["Parry", "Parade"], 15: ["Block", "Blocage"], 31: ["Hit", "Toucher"],
    32: ["Critical Strike", "Score de crit."], 38: ["Attack Power", "Puissance d’attaque"], 39: ["Ranged Attack Power", "Puissance d'attaque à distance"],
    41: ["Spell Healing", "Soins des sorts"], 42: ["Spell Damage", "Dégâts des sorts"], 43: ["Mana Regeneration per 5 sec", "Régénération de mana toutes les 5 s"],
    45: ["Spell Power", "Puissance des sorts"], 48: ["Block Value", "Valeur de blocage"], 50: ["Bonus Armor", "Armure bonus"],
    51: ["Fire Resistance", "à la résistance Feu"], 52: ["Frost Resistance", "à la résistance Givre"], 53: ["Holy Resistance", "à la résistance Sacré"],
    54: ["Shadow Resistance", "à la résistance Ombre"], 55: ["Nature Resistance", "à la résistance Nature"], 56: ["Arcane Resistance", "à la résistance Arcanes"],
    83: ["Physical Damage", "Dégâts physiques"], 84: ["Holy Damage", "Dégâts du sacré"], 85: ["Fire Damage", "Dégâts de feu"], 86: ["Nature Damage", "Dégâts de nature"],
    87: ["Frost Damage", "Dégâts de givre"], 88: ["Shadow Damage", "Dégâts d’ombre"], 89: ["Arcane Damage", "Dégâts des arcanes"],
    112: ["Herbalism Skill", "Compétence en herboristerie"], 113: ["Mining Skill", "Compétence en minage"], 117: ["Fishing Skill", "Compétence en pêche"],
    90: ["Two-Handed Axes Skill", "Compétence en haches à deux mains"], 124: ["Spell Resistance", "Résistance aux sorts"],
    132: ["Attack Power Vs Mechanical", "Puissance d’attaque contre les machines"],
  } as Record<number, [string, string]>,
  trigger: { 0: ["Use: ", "Utiliser : "], 1: ["Equip: ", "Equipé : "], 2: ["Chance on hit: ", "Chances quand vous touchez : "] } as Record<number, [string, string]>,
};
const L = (pair: [string, string] | undefined, lang: Lang): string => (pair ? pair[lang === "fr" ? 1 : 0] : "");
const n2 = (v: number, lang: Lang): string => (lang === "fr" ? v.toFixed(2).replace(".", ",") : v.toFixed(2));
/** Damage per second with one decimal, as Blizzard writes it in both languages. */
const n1 = (v: number): string => v.toFixed(1);

/** Weapon and armour subclass names by "class:subclass" (from ItemSubClass), set by `subclassNames`. */
export type SubclassNames = Record<string, [string, string]>;
export function subclassNames(en: Row[], fr: Row[]): SubclassNames {
  const frById = byId(fr);
  const out: SubclassNames = {};
  for (const r of en) {
    const c = num(r.ClassID);
    if (c !== 2 && c !== 4) continue;
    out[`${c}:${r.SubClassID}`] = [r.DisplayName_lang ?? "", frById.get(r.ID!)?.DisplayName_lang || r.DisplayName_lang || ""];
  }
  return out;
}

/**
 * Stat lines ("+10 Agility", "-3 Spirit"): the five base stats in white, the others green, as Blizzard colours them.
 * With `strict`, null when a stat's name is unknown (a correction then leaves Blizzard's lines); otherwise unknown stats are skipped.
 */
export function statLines(g: GameItem, lang: Lang, strict = true): TipLine[] | null {
  const lines: TipLine[] = [];
  for (const [stat, amount] of g.st ?? []) {
    const name = T.stat[stat];
    if (!name) {
      if (strict) return null;
      continue;
    }
    const text = `${amount < 0 ? "-" : "+"}${Math.abs(amount)} ${L(name, lang)}`;
    lines.push(stat >= 3 && stat <= 7 ? [text] : [text, "g"]);
  }
  return lines;
}

const armorLine = (v: number, lang: Lang): TipLine => [lang === "fr" ? `Armure : ${v}` : `${v} Armor`];
const reqLevelLine = (v: number, lang: Lang): TipLine => [lang === "fr" ? `Niveau ${v} requis` : `Requires Level ${v}`];
const damageLines = (w: [number, number, number], lang: Lang): TipLine[] => {
  const speed = w[2] / 1000;
  const dps = (w[0] + w[1]) / 2 / speed;
  return lang === "fr"
    ? [[`Dégâts : ${w[0]} - ${w[1]}`, "", `Vitesse ${n2(speed, lang)}`], [`(${n1(dps)} dégâts par seconde)`]]
    : [[`${w[0]} - ${w[1]} Damage`, "", `Speed ${n2(speed, lang)}`], [`(${n1(dps)} damage per second)`]];
};

/** The whole tooltip of an item Blizzard's API does not have, in the order of tooltips.ts. */
export function gameTipLines(g: GameItem, lang: Lang, subs: SubclassNames): TipLine[] {
  const out: TipLine[] = [];
  const push = (text: string, color: TipColor = "", right = "") => {
    if (!text && !right) return;
    out.push(right ? [text, color, right] : color ? [text, color] : [text]);
  };
  push(L(T.bind[g.bd], lang));
  if (g.u === 1) push("Unique");
  else if (g.u && g.u > 1) push(`Unique (${g.u})`);
  const slot = L(T.slot[g.inv], lang);
  const sub = g.c === 2 || (g.c === 4 && [1, 2, 3, 4, 6].includes(g.s) && g.inv !== 16) ? L(subs[`${g.c}:${g.s}`], lang) : "";
  if (slot) push(slot, "", sub);
  if (g.w) for (const l of damageLines(g.w, lang)) out.push(l);
  if (g.ar) out.push(armorLine(g.ar, lang));
  for (const l of statLines(g, lang, false) ?? []) out.push(l);
  if (g.rl > 1) out.push(reqLevelLine(g.rl, lang));
  for (const [trigger, en, fr] of g.fx ?? []) push(`${L(T.trigger[trigger], lang)}${lang === "fr" ? fr : en}`, "g");
  const flavour = lang === "fr" ? g.df ?? g.d : g.d;
  if (flavour) push(`"${flavour.replace(/^"|"$/g, "")}"`, "y");
  return out;
}

/** A tooltip entry built from the game tables alone (for an item Blizzard's API does not know). */
export function gameTipEntry(g: GameItem, subs: SubclassNames): TipEntry {
  const entry: TipEntry = { en: gameTipLines(g, "en", subs), fr: gameTipLines(g, "fr", subs) };
  if (g.sp > 0) entry.s = g.sp;
  if (g.bp > 0) entry.b = g.bp;
  return entry;
}

const isStat = (l: TipLine): boolean => /^[+-]\d+ /.test(l[0]) && l[1] !== "d";
const isArmor = (l: TipLine): boolean => /^\d+ Armor$/.test(l[0]) || /^Armure : \d+$/.test(l[0]);
const isReqLevel = (l: TipLine): boolean => /^Requires Level \d+$/.test(l[0]) || /^Niveau \d+ requis$/.test(l[0]);
const isDamage = (l: TipLine): boolean => /^\d+ - \d+ Damage$/.test(l[0]) || /^Dégâts : \d+ - \d+$/.test(l[0]);
const isDps = (l: TipLine): boolean => /^\(\d+([.,]\d+)? (damage|dégâts) per second\)$/.test(l[0]) || /^\(\d+([.,]\d+)? dégâts par seconde\)$/.test(l[0]);
const isSpell = (l: TipLine): boolean => /^(Use|Equip|Chance on hit|Utiliser|Equipé|Chances quand vous touchez) ?: /.test(l[0]);
const same = (a: TipLine[], b: TipLine[]): boolean => JSON.stringify(a) === JSON.stringify(b);

/**
 * One language of a Blizzard tooltip brought in line with the game tables, where they disagree:
 * - required level, armour and stats (stats only when Blizzard shows none, other stat names, or a gap of more than 1:
 *   a gap of 1 is a rounding difference, and Blizzard's number is kept);
 * - melee weapon damage and speed (never ranged weapons: their table did not match Blizzard's);
 * - Use / Equip / Chance on hit texts when the game tables resolve as many of them as Blizzard shows (Forever reworked
 *   many item effects, such as the Lifestone's heal);
 * - a Blizzard tooltip with no lines at all gets the game's.
 * Everything else (durability, sockets, set bonuses, spell texts Blizzard has) stays as Blizzard wrote it.
 */
export function correctLines(lines: TipLine[], g: GameItem, lang: Lang, subs: SubclassNames): TipLine[] {
  if (!lines.length) {
    const built = gameTipLines(g, lang, subs);
    return built.length ? built : lines;
  }
  let out = lines.slice();
  // Required level.
  const req = out.findIndex(isReqLevel);
  if (g.rl > 1) {
    const want = reqLevelLine(g.rl, lang);
    if (req >= 0) out[req] = want;
  } else if (req >= 0) out.splice(req, 1);
  // Armour.
  const ar = out.findIndex(isArmor);
  if (g.ar && ar >= 0) out[ar] = armorLine(g.ar, lang);
  // Melee weapon damage and speed (g.w is never set for ranged weapons).
  const dmg = out.findIndex(isDamage);
  if (g.w && dmg >= 0) {
    const [d, dps] = damageLines(g.w, lang);
    const nums = (l: TipLine) => `${l[0]} ${l[2] ?? ""}`.replace(/[^\d]+/g, " ").trim();
    if (nums(out[dmg]!) !== nums(d!)) {
      out[dmg] = d!;
      if (out[dmg + 1] && isDps(out[dmg + 1]!)) out[dmg + 1] = dps!;
    }
  }
  // Use / Equip / Chance on hit texts whose numbers changed, when the game has as many as Blizzard shows (none left
  // unread). Same numbers: Blizzard's wording stays (it joins some effects the tables keep apart). Blizzard's cooldown
  // is kept when the tables have none for the item (some cooldowns live on the spell).
  const spellIdx = out.map((l, i) => (isSpell(l) ? i : -1)).filter((i) => i >= 0);
  const fx = (g.fx ?? []).map(([trigger, en, fr]): TipLine => [`${L(T.trigger[trigger], lang)}${lang === "fr" ? fr : en}`, "g"]);
  if (!g.fxn && spellIdx.length && g.c >= 2 && g.c <= 4 && (g.st?.length ?? 0) > 0) {
    // Forever turned many old "Equip:" bonuses (mana per 5, spell damage) into plain stats: an equippable item whose
    // game record has stats and no effect at all no longer has Blizzard's old lines.
    out = out.filter((l) => !isSpell(l));
  } else if (fx.length && fx.length === spellIdx.length && fx.length === g.fxn) {
    const cdRe = / \((?:[^()]*Cooldown|[^()]*de recharge\.?)\)$/;
    const digits = (t: string) => (t.replace(cdRe, "").replace(/(\d)[, \u00a0\u202f](?=\d{3}\b)/g, "$1").match(/\d+(?:[.,]\d+)?/g) ?? []).join(" ");
    spellIdx.forEach((at, k) => {
      const have = out[at]![0];
      const want = fx[k]![0];
      if (digits(have) === digits(want)) return;
      const cd = cdRe.exec(have)?.[0];
      out[at] = [!cdRe.test(want) && cd ? want + cd : want, "g"];
    });
  }
  // Stats.
  const want = statLines(g, lang);
  if (want) {
    const have = out.filter(isStat);
    const amount = (l: TipLine) => Number(/^([+-]\d+)/.exec(l[0])![1]);
    const label = (l: TipLine) => l[0].replace(/^[+-]\d+ /, "");
    const haveBy = new Map(have.map((l) => [label(l), amount(l)]));
    const close = have.length === want.length && want.every((l) => haveBy.has(label(l)) && Math.abs(haveBy.get(label(l))! - amount(l)) <= 1);
    if (!close) {
      const first = out.findIndex(isStat);
      out = out.filter((l) => !isStat(l));
      if (want.length) {
        // Stats go after armour or damage, else after the slot line (Blizzard's order).
        let at = first >= 0 ? first : Math.max(out.findIndex(isArmor), out.findIndex(isDps), out.findIndex(isDamage)) + 1;
        if (at <= 0) at = Math.min(out.length, out.findIndex((l) => l[2] !== undefined || /^(Head|Neck|Shoulder|Chest|Waist|Legs|Feet|Wrist|Hands|Finger|Trinket|Back|Off Hand|Held In Off-hand|Tête|Cou|Epaule|Torse|Taille|Jambes|Pieds|Poignets|Mains|Doigt|Bijou|Dos|Main gauche|Tenu)/.test(l[0])) + 1 || out.length);
        out.splice(at, 0, ...want.map((l) => [...l] as TipLine));
      }
    }
  }
  return same(out, lines) ? lines : out;
}

/** A Blizzard tooltip entry brought in line with the game (prices and both languages). Returns the same object when nothing changed. */
export function correctTip(entry: TipEntry, g: GameItem, subs: SubclassNames): TipEntry {
  const en = correctLines(entry.en, g, "en", subs);
  const fr = correctLines(entry.fr, g, "fr", subs);
  const s = g.sp > 0 ? g.sp : entry.s;
  const b = g.bp > 0 ? g.bp : entry.b;
  if (en === entry.en && fr === entry.fr && s === entry.s && b === entry.b) return entry;
  const out: TipEntry = { ...entry, en, fr };
  if (s) out.s = s;
  else delete out.s;
  if (b) out.b = b;
  else delete out.b;
  return out;
}

/** Catalog row [en, fr, quality, class, subclass, icon] for a GameItem. */
export function gameCatalogRow(g: GameItem): [string, string, number, number, number, string] {
  return [g.n, g.f ?? g.n, g.q, g.c, g.s, g.ic ? String(g.ic) : ""];
}

/**
 * A catalog row corrected by the game tables: the game's English name, quality, class and subclass win (Blizzard's
 * API lags the game's hotfixes); the French name and icon are kept unless missing or a copy of the English name.
 */
export function correctCatalogRow(row: [string, string, number, number, number, string], g: GameItem): [string, string, number, number, number, string] {
  const fr = g.f && (row[1] === row[0] || !row[1]) ? g.f : row[1] || g.n;
  const icon = row[5] || (g.ic ? String(g.ic) : "");
  const next: [string, string, number, number, number, string] = [g.n, fr, g.q, g.c >= 0 ? g.c : row[3], g.s >= 0 ? g.s : row[4], icon];
  return JSON.stringify(next) === JSON.stringify(row) ? row : next;
}
