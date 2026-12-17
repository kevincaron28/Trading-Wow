/**
 * Item tooltips (1.6): the text a player sees when hovering an item in game, built from Blizzard's item API
 * (`/data/wow/item/{id}`, static namespace), so the app can show what an item is and does next to its prices.
 *
 * Blizzard returns every text in every locale when no `locale` is asked for (`{ en_US, fr_FR, ... }`); `localize`
 * turns the body into one language and `tooltipLines` reads it. Most parts of `preview_item` carry a ready-made
 * `display_string` ("+12 Stamina", "Requires Level 40"), used as is. An item whose body has no `preview_item` gets
 * the few lines its top-level fields allow (level, type, required level), never invented text.
 *
 * Published as `tip/{itemId % 64}.json` = `{ v, items: { [id]: { s?: vendor sell price (copper), b?: vendor buy
 * price, il?, rl?, en: Line[], fr: Line[] } } }` (US data only: item texts are the same in every region).
 */

/** One tooltip line: [left text, colour, right text]. Colour: "" white, g green, y yellow, r red, d grey, b blue, q quality. */
export type TipLine = [string, TipColor?, string?];
export type TipColor = "" | "g" | "y" | "r" | "d" | "b" | "q";
export interface TipEntry {
  s?: number;
  b?: number;
  /** Item level and required level, only for an item without a preview (the lines carry them otherwise). */
  il?: number;
  rl?: number;
  en: TipLine[];
  fr: TipLine[];
  /** 1: built from the game's own tables (collector/game-tables.ts) because Blizzard's API had no tooltip for it. */
  g?: 1;
}
export interface TipShard {
  v: number;
  items: Record<string, TipEntry>;
}

/** Bump when the line format or reading changes: shards of an older version are rebuilt (a few hundred items a run). */
export const TIP_VERSION = 1;
export const TIP_SHARDS = 64;
export const tipShard = (id: number) => id % TIP_SHARDS;

type Json = null | boolean | number | string | Json[] | { [k: string]: Json };
const LOCALES: Record<"en" | "fr", string> = { en: "en_US", fr: "fr_FR" };

/** True for Blizzard's all-locales text object ({ en_US: "...", fr_FR: "..." }). */
function isLocalized(v: Record<string, Json>): boolean {
  return "en_US" in v && typeof v.en_US === "string";
}

/** The body with every all-locales object replaced by its text in `lang` (English when that locale is missing). */
export function localize(value: unknown, lang: "en" | "fr"): unknown {
  if (Array.isArray(value)) return value.map((v) => localize(v, lang));
  if (value && typeof value === "object") {
    const obj = value as Record<string, Json>;
    if (isLocalized(obj)) return (obj[LOCALES[lang]] as string | undefined) || (obj.en_US as string);
    const out: Record<string, unknown> = {};
    for (const [k, v] of Object.entries(obj)) out[k] = localize(v, lang);
    return out;
  }
  return value;
}

// Loose reading of one localized body: every field optional, any of them may be missing on Forever's items.
type Obj = Record<string, any>;
const str = (v: unknown): string => (typeof v === "string" ? v.trim() : "");
const disp = (v: Obj | undefined): string => str(v?.display_string) || str(v?.display?.display_string);

/** Green when Blizzard colours the line green (equip bonuses), else white. */
function colorOf(c: Obj | undefined): TipColor {
  if (!c || typeof c.g !== "number") return "";
  return c.g > 200 && (c.r ?? 0) < 100 ? "g" : c.r > 200 && (c.g ?? 0) < 100 ? "r" : "";
}

/** Vendor prices from the top-level body (copper); 0 means none. */
export function vendorPrices(body: Obj): { sell: number; buy: number } {
  const sell = typeof body.sell_price === "number" ? body.sell_price : typeof body.preview_item?.sell_price?.value === "number" ? body.preview_item.sell_price.value : 0;
  const buy = typeof body.purchase_price === "number" ? body.purchase_price : 0;
  return { sell, buy };
}

/**
 * The tooltip lines of one item body already localized with `localize`, in the game's order: name description,
 * item level, binding, uniqueness, slot and type, weapon damage, armour, stats, sockets, durability, requirements,
 * effects (Use/Equip), set, flavour text. The item name and the sell price are left out: the app shows them already.
 */
export function tooltipLines(body: Obj): TipLine[] {
  const p: Obj | undefined = body.preview_item;
  const out: TipLine[] = [];
  const push = (text: string, color: TipColor = "", right = "") => {
    if (!text && !right) return;
    out.push(right ? [text, color, right] : color ? [text, color] : [text]);
  };
  if (!p) {
    // No preview: what the top-level fields say (item and required levels go in the entry as numbers, see tipEntry).
    const slot = body.is_equippable ? str(body.inventory_type?.name) : "";
    if (slot) push(slot, "", str(body.item_subclass?.name));
    else push(str(body.item_subclass?.name) || str(body.item_class?.name), "d");
    return out;
  }

  push(disp(p.name_description), colorOf(p.name_description?.color) || "g");
  push(disp(p.level), "y");
  push(str(p.binding?.name));
  push(str(p.unique_equipped));
  push(disp(p.limit_category) || str(p.limit_category));
  push(disp(p.container_slots));
  const equip = p.inventory_type && p.inventory_type.type !== "NON_EQUIP";
  if (equip) push(str(p.inventory_type.name), "", p.is_subclass_hidden ? "" : str(p.item_subclass?.name));
  const w: Obj | undefined = p.weapon;
  if (w) {
    push(str(w.damage?.display_string), "", str(w.attack_speed?.display_string));
    push(str(w.dps?.display_string));
  }
  push(disp(p.armor));
  push(disp(p.shield_block));
  for (const s of Array.isArray(p.stats) ? p.stats : []) {
    const text = disp(s);
    if (text) push(text, s.is_equip_bonus ? "g" : colorOf(s.display?.color));
  }
  for (const s of Array.isArray(p.sockets) ? p.sockets : []) push(str(s.socket_type?.name) || disp(s), "d");
  push(str(p.socket_bonus), "d");
  push(str(p.gem_properties?.effect), "g");
  push(disp(p.durability));
  const req: Obj = p.requirements ?? {};
  push(disp(req.playable_classes));
  push(disp(req.playable_races));
  push(disp(req.level));
  push(disp(req.skill));
  push(disp(req.ability));
  push(disp(req.reputation));
  for (const s of Array.isArray(p.spells) ? p.spells : []) {
    const text = str(s.description);
    if (text) push(text, s.display_color ? colorOf(s.display_color) || "g" : "g");
  }
  push(str(p.charges?.display_string) || disp(p.charges));
  if (p.recipe) {
    push(str(p.recipe.reagents_display_string), "");
    const made: Obj | undefined = p.recipe.item;
    if (made?.name) push(str(made.name), "q");
  }
  const set: Obj | undefined = p.set;
  if (set) {
    push(disp(set) || str(set.item_set?.name), "y");
    for (const i of Array.isArray(set.items) ? set.items : []) push(`  ${str(i.item?.name)}`, "d");
    for (const e of Array.isArray(set.effects) ? set.effects : []) push(str(e.display_string), "d");
  }
  push(str(p.crafting_reagent), "b");
  const flavour = str(p.description);
  if (flavour) push(`"${flavour.replace(/^"|"$/g, "")}"`, "y");
  return out;
}

/** The published entry for one raw (all-locales) item body. */
export function tipEntry(raw: unknown): TipEntry {
  const en = localize(raw, "en") as Obj;
  const fr = localize(raw, "fr") as Obj;
  const { sell, buy } = vendorPrices(en);
  const entry: TipEntry = { en: tooltipLines(en), fr: tooltipLines(fr) };
  if (sell > 0) entry.s = sell;
  if (buy > 0) entry.b = buy;
  if (!en.preview_item) {
    if (en.is_equippable && typeof en.level === "number" && en.level > 0) entry.il = en.level;
    if (typeof en.required_level === "number" && en.required_level > 1) entry.rl = en.required_level;
  }
  return entry;
}
