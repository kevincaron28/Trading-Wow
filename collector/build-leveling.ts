/**
 * Level up calculator data (26 Dec 2026, ROADMAP item 51): for every recipe that can still raise a skill, the skill
 * where it turns yellow and grey and where it is learned. Writes src/data/leveling.json, which only the Level up view
 * loads (src/data/recipes.json, used by the Crafts list, stays as it is: enchants must not appear there).
 *
 *   node collector/build-leveling.ts --recipes <recipes.csv> --data <checkout of the data branch>
 *
 * Sources, each used for what it is good at:
 * - src/data/recipes.json: reagents and crafted quantities (hotfixes applied, collector/build-recipes-wago.ts).
 * - recipes.csv: yellow and grey skill (SkillLineAbility TrivialSkillLineRankLow/High) and the enchants, from the same
 *   game tables. It is data/recipes/recipes.csv of the Guilded repository (scripts/extract-recipes.mjs writes it), so the
 *   app and the GoldCandle addon count from the same numbers. Its reagents are used for enchants only.
 * - collector/enchant-hotfixes.txt: enchants whose reagents Blizzard lowered since that file was made.
 * - The data branch's items.json and tip/: recipe items ("Pattern: ..."), the skill they ask for, their merchant price
 *   and whether they bind when picked up; what a merchant pays for a crafted item.
 * - collector/recipe-sources.txt: trainer, merchant or quest, and the skill trainers ask for (community data).
 *
 * Nothing is guessed: a recipe without a yellow or grey skill is left out, and one whose source is not known is kept with
 * the source "?" (the app leaves it out of a route until the player says they know it). The run prints what did not match.
 */
import { readFileSync, writeFileSync } from "node:fs";
import { join } from "node:path";
import { parseCsv } from "./game-tables.ts";

export const LEVEL_PROFESSIONS: Readonly<Record<string, number>> = {
  Alchemy: 171, Blacksmithing: 164, Cooking: 185, Enchanting: 333, Engineering: 202, "First Aid": 129, Leatherworking: 165, Mining: 186, Tailoring: 197,
};

/**
 * How a recipe is learned: A with the profession, T from a trainer, X from a trainer for one specialization only, V sold by
 * a merchant for gold, F for Merchant's Favor, Q a quest, "?" loot or not known.
 */
export type LearnHow = "A" | "T" | "X" | "V" | "F" | "Q" | "?";
/** A recipe item: [item id, skill it asks for, merchant price in copper (0 when no merchant is known to sell it), flags]. */
export type TeachRow = [number, number, number, number];
/** Flags of a recipe item. */
export const TEACH_BINDS = 1;
export const TEACH_SPECIALIZATION = 2;
/**
 * [id, profession, crafted item (0 for an enchant), made per craft, yellow, grey, skill to learn it (0 = not known), how,
 * reagents, recipe items, what a merchant pays for one crafted item, English name, French name]; names only for enchants and for items
 * the app's catalog doesn't have yet.
 */
export type LevelRow = [number, number, number, number, number, number, number, LearnHow, [number, number][], TeachRow[], number, string?, string?];

type RecipeRow = [number, number, number, number, number, [number, number][]];
type Tip = { s?: number; b?: number; en: [string, string?, string?][] };
export interface LevelInputs {
  recipes: RecipeRow[];
  cooldowns: Readonly<Record<string, unknown>>;
  csv: Record<string, string>[];
  items: Record<string, [string, string, number, number, number, string]>;
  tips: ReadonlyMap<number, Tip>;
  sources: string;
  /** enchant-hotfixes.txt. */
  hotfixes?: string;
}

/** One line of recipe-sources.txt: a recipe name of a profession, how it is learned and the trainer's skill (0 unknown). */
export interface SourceLine { profession: number; name: string; how: LearnHow; skill: number }

/** Names compared without case, punctuation or a "(Forever)" note. */
export const plainName = (s: string): string => s.toLowerCase().replace(/\(forever\)/g, "").replace(/[’']/g, "").replace(/[^a-z0-9]+/g, " ").trim();

/** "{Azure,Cloudy} Cord" → both names. */
export function expand(name: string): string[] {
  const m = /^(.*?)\{([^}]*)\}(.*)$/.exec(name);
  return m ? m[2]!.split(",").flatMap((x) => expand(`${m[1]}${x}${m[3]}`)) : [name];
}

export function parseSources(text: string): SourceLine[] {
  const out: SourceLine[] = [];
  let profession = 0;
  for (const [i, raw] of text.split(/\r?\n/).entries()) {
    const line = raw.trim();
    if (!line || line.startsWith("#")) continue;
    const head = /^\[(.+)\]$/.exec(line);
    if (head) {
      profession = LEVEL_PROFESSIONS[head[1]!] ?? 0;
      if (!profession) throw new Error(`recipe-sources line ${i + 1}: unknown profession ${head[1]}`);
      continue;
    }
    const m = /^([ACTXVFQ])(\d*) (.+)$/.exec(line);
    if (!m || !profession || (/[TX]/.test(m[1]!) !== (m[2] !== ""))) throw new Error(`recipe-sources line ${i + 1}: cannot read "${line.slice(0, 40)}"`);
    const how = (m[1] === "C" ? "T" : m[1]) as LearnHow;
    const skill = m[1] === "A" || m[1] === "C" ? 1 : Number(m[2] || 0);
    for (const part of m[3]!.split(";")) for (const name of expand(part.trim())) if (name) out.push({ profession, name, how, skill });
  }
  return out;
}

/** A line of enchant-hotfixes.txt: an enchant's name and its reagents' counts, [item, old, new]. */
export interface HotfixLine { name: string; changes: [number, number, number][] }

export function parseHotfixes(text: string): HotfixLine[] {
  const out: HotfixLine[] = [];
  for (const [i, raw] of text.split(/\r?\n/).entries()) {
    const line = raw.trim();
    if (!line || line.startsWith("#")) continue;
    const m = /^(Enchant [^:]+): (.+)$/.exec(line);
    const changes = (m?.[2] ?? "").split(", ").map((c) => /^(\d+) (\d+)>(\d+) \(.+\)$/.exec(c));
    if (!m || changes.some((c) => !c)) throw new Error(`enchant-hotfixes line ${i + 1}: cannot read "${line.slice(0, 40)}"`);
    out.push({ name: m[1]!, changes: changes.map((c) => [Number(c![1]), Number(c![2]), Number(c![3])]) });
  }
  return out;
}

/** What a recipe item says: its profession, the skill it asks for, the item it makes, its reagents and flags. */
export function readTeachItem(id: number, name: string, tip: Tip): { id: number; taught: string; profession: number; skill: number; makes: string; reagents: string; flags: number } | null {
  const lines = tip.en.map((l) => l[0]);
  const need = lines.map((l) => /^Requires ([A-Za-z ]+) \((\d+)\)$/.exec(l)).find((m) => m && LEVEL_PROFESSIONS[m[1]!]);
  if (!need) return null;
  const made = tip.en.find((l) => l[1] === "q")?.[0] ?? "";
  const at = tip.en.findIndex((l) => l[1] === "q");
  let flags = 0;
  if (lines.includes("Binds when picked up")) flags |= TEACH_BINDS;
  if (lines.some((l) => /^Requires (?!Level )[A-Za-z ]*(Leatherworking|smith|Engineer)$/.test(l))) flags |= TEACH_SPECIALIZATION;
  return { id, taught: name.replace(/^[^:]+:\s*/, ""), profession: LEVEL_PROFESSIONS[need[1]!]!, skill: Number(need[2]), makes: made, reagents: at > 0 ? lines[at - 1]! : "", flags };
}

/** "Light Leather (7), Coarse Thread" from reagent ids, in the order of a tooltip, sorted so two lists can be compared. */
const reagentKey = (text: string): string => text.split(/,\s*/).map((x) => x.replace(/ \(1\)$/, "").trim().toLowerCase()).sort().join("|");

/** Pairs rows of the same name in order of skill: the lower trainer skill belongs to the recipe that turns yellow first. */
function pairBySkill<T extends { yellow: number }>(sources: SourceLine[], recipes: T[]): Map<T, SourceLine> {
  const out = new Map<T, SourceLine>();
  const s = [...sources].sort((a, b) => a.skill - b.skill);
  const r = [...recipes].sort((a, b) => a.yellow - b.yellow);
  if (s.length === r.length) r.forEach((x, i) => out.set(x, s[i]!));
  else if (s.length === 1) {
    // One line for several recipes: the one whose yellow skill is nearest above it (a remade recipe keeps its name).
    const fits = r.filter((x) => x.yellow >= s[0]!.skill).sort((a, b) => a.yellow - b.yellow);
    if (s[0]!.skill > 0 && fits[0]) out.set(fits[0], s[0]!);
    else if (s[0]!.skill === 0) for (const x of r) out.set(x, s[0]!);
  }
  return out;
}

export interface LevelReport {
  noSkill: number;
  cooldown: number;
  tooHigh: number;
  neverPoints: number;
  unmatchedSources: string[];
  unmatchedTeach: string[];
  skillClash: string[];
  /** Lines of enchant-hotfixes.txt the table no longer needs, or that match nothing. */
  oldHotfixes: string[];
  how: Record<string, number>;
}

/** The highest skill of WoW Forever's professions: a recipe learned there can't raise it further. */
export const MAX_SKILL = 300;

export function levelRows(t: LevelInputs): { rows: LevelRow[]; report: LevelReport } {
  const report: LevelReport = { noSkill: 0, cooldown: 0, tooHigh: 0, neverPoints: 0, unmatchedSources: [], unmatchedTeach: [], skillClash: [], oldHotfixes: [], how: {} };
  type Work = { id: number; profession: number; item: number; makes: number; yellow: number; grey: number; reagents: [number, number][]; name: string; fr: string; how: LearnHow; learn: number; teach: TeachRow[] };
  const professions = new Set(Object.values(LEVEL_PROFESSIONS));
  const nameOf = (id: number) => t.items[id]?.[0] ?? "";
  const listOf = (text: string): [number, number][] => text.split(";").map((p) => p.split(":").map(Number) as [number, number]);
  const same = (a: [number, number][], b: [number, number][]) => a.length === b.length && a.every(([id]) => b.some(([x]) => x === id));
  const byItem = new Map<string, Record<string, string>>();
  for (const r of t.csv) byItem.set(`${LEVEL_PROFESSIONS[r.profession!] ?? 0}:${r.key}`, r);
  const perItem = new Map<string, number>();
  for (const r of t.recipes) perItem.set(`${r[1]}:${r[2]}`, (perItem.get(`${r[1]}:${r[2]}`) ?? 0) + 1);

  const work: Work[] = [];
  const add = (w: Omit<Work, "how" | "learn" | "teach">) => {
    if (!(w.grey > 0) || !(w.yellow > 0) || w.grey < w.yellow) report.noSkill++;
    else work.push({ ...w, how: "?", learn: 0, teach: [] });
  };
  for (const [id, profession, item, min, max, reagents] of t.recipes) {
    if (!professions.has(profession)) continue;
    if (t.cooldowns[id]) { report.cooldown++; continue; }
    const c = byItem.get(`${profession}:${item}`);
    // Two recipes for one item (the table keeps one): only the one with the same reagents gets its skills.
    if (!c || (perItem.get(`${profession}:${item}`)! > 1 && !same(listOf(c.reagents!), reagents))) { report.noSkill++; continue; }
    add({ id, profession, item, makes: (min + max) / 2 || 1, yellow: Number(c.yellow), grey: Number(c.grey), reagents, name: c.name || nameOf(item), fr: "" });
  }
  for (const c of t.csv) {
    const profession = LEVEL_PROFESSIONS[c.profession!];
    if (!profession || Number(c.key) >= 0) continue;
    add({ id: Number(c.key), profession, item: 0, makes: 1, yellow: Number(c.yellow), grey: Number(c.grey), reagents: listOf(c.reagents!), name: c.name!, fr: "" });
  }

  for (const { name, changes } of parseHotfixes(t.hotfixes ?? "")) {
    const enchants = work.filter((w) => !w.item && w.name === name);
    for (const [item, old, now] of changes) {
      const reagent = enchants.length === 1 ? enchants[0]!.reagents.find(([id]) => id === item) : undefined;
      if (reagent?.[1] === old) reagent[1] = now;
      else report.oldHotfixes.push(`${name}: ${item} is ${reagent?.[1] ?? "not there"}, not ${old}`);
    }
  }

  const byName = new Map<string, Work[]>();
  for (const w of work) {
    const names = new Set([plainName(w.name), plainName(nameOf(w.item))]);
    for (const n of names) if (n) byName.set(`${w.profession}:${n}`, [...(byName.get(`${w.profession}:${n}`) ?? []), w]);
  }

  // Trainer, merchant, quest.
  const grouped = new Map<string, SourceLine[]>();
  for (const s of parseSources(t.sources)) {
    const k = `${s.profession}:${plainName(s.name)}`;
    grouped.set(k, [...(grouped.get(k) ?? []), s]);
  }
  for (const [k, lines] of grouped) {
    const found = byName.get(k);
    if (!found) { report.unmatchedSources.push(lines[0]!.name); continue; }
    for (const [w, s] of pairBySkill(lines, found)) {
      if (s.skill > w.grey) { report.skillClash.push(`${w.name}: ${s.skill} to learn, grey at ${w.grey}`); continue; }
      w.how = s.how;
      w.learn = s.skill;
    }
  }

  // Recipe items.
  for (const [key, row] of Object.entries(t.items)) {
    if (row[3] !== 9) continue;
    const id = Number(key);
    const tip = t.tips.get(id);
    const teach = tip && readTeachItem(id, row[0], tip);
    if (!teach) continue;
    let found = byName.get(`${teach.profession}:${plainName(teach.taught)}`) ?? byName.get(`${teach.profession}:${plainName(teach.makes)}`) ?? [];
    if (found.length > 1) {
      const text = reagentKey(teach.reagents);
      const exact = found.filter((w) => reagentKey(w.reagents.map(([r, n]) => `${nameOf(r)}${n > 1 ? ` (${n})` : ""}`).join(", ")) === text);
      // Forever remade some recipes under the same name and reagents: the item teaches the one that turns yellow just above it.
      const near = (list: Work[]) => list.filter((w) => w.yellow >= teach.skill).sort((a, b) => a.yellow - b.yellow).slice(0, 1);
      found = exact.length === 1 ? exact : near(exact.length ? exact : found);
    }
    const w = found.length === 1 ? found[0]! : null;
    if (!w) { report.unmatchedTeach.push(`${row[0]} (${id})`); continue; }
    if (teach.skill >= w.grey) { report.skillClash.push(`${row[0]}: asks ${teach.skill}, grey at ${w.grey}`); continue; }
    w.teach.push([id, teach.skill, w.how === "V" ? (tip!.b ?? 0) : 0, teach.flags]);
    if (w.item === 0 && row[1] && row[1] !== row[0]) w.fr = row[1].replace(/^[^:]+?\s*:\s*/, "");
  }

  const rows: LevelRow[] = [];
  for (const w of work.sort((a, b) => a.profession - b.profession || a.yellow - b.yellow || a.id - b.id)) {
    const learn = w.how === "A" || w.how === "T" || w.how === "X" ? w.learn : w.teach.length ? Math.min(...w.teach.map((x) => x[1])) : 0;
    if (learn >= MAX_SKILL) { report.tooHigh++; continue; }
    // A smelt that is grey as soon as it can be learned never gives a point (steel, mithril and thorium bars). Such crafts
    // of the other professions stay: their routes can make a material with them (rugged leather).
    if (w.profession === LEVEL_PROFESSIONS.Mining && learn >= w.grey) { report.neverPoints++; continue; }
    w.teach.sort((a, b) => a[0] - b[0]);
    report.how[w.how] = (report.how[w.how] ?? 0) + 1;
    const row: LevelRow = [w.id, w.profession, w.item, w.makes, w.yellow, w.grey, learn, w.how, w.reagents, w.teach, w.item ? (t.tips.get(w.item)?.s ?? 0) : 0];
    if (!w.item || !nameOf(w.item)) row.push(w.name, w.fr ? w.fr.charAt(0).toUpperCase() + w.fr.slice(1) : w.name);
    rows.push(row);
  }
  return { rows, report };
}

function main(): void {
  const arg = (name: string) => { const i = process.argv.indexOf(`--${name}`); return i > 0 ? process.argv[i + 1] : undefined; };
  const csvFile = arg("recipes");
  const data = arg("data");
  if (!csvFile || !data) {
    console.error("usage: node collector/build-leveling.ts --recipes <recipes.csv> --data <data branch checkout>");
    process.exit(2);
  }
  const json = (file: string | URL) => JSON.parse(readFileSync(file, "utf8"));
  const book = json(new URL("../src/data/recipes.json", import.meta.url)) as { namespace: string; recipes: RecipeRow[]; cooldowns?: Record<string, unknown> };
  const tips = new Map<number, Tip>();
  for (let i = 0; i < 64; i++) for (const [id, tip] of Object.entries((json(join(data, "tip", `${i}.json`)) as { items: Record<string, Tip> }).items)) tips.set(Number(id), tip);
  const { rows, report } = levelRows({
    recipes: book.recipes,
    cooldowns: book.cooldowns ?? {},
    csv: parseCsv(readFileSync(csvFile, "utf8")),
    items: json(join(data, "items.json")),
    tips,
    sources: readFileSync(new URL("./recipe-sources.txt", import.meta.url), "utf8"),
    hotfixes: readFileSync(new URL("./enchant-hotfixes.txt", import.meta.url), "utf8"),
  });
  writeFileSync(new URL("../src/data/leveling.json", import.meta.url), JSON.stringify({ built: new Date().toISOString().slice(0, 10), recipes: rows }) + "\n");
  console.log(`${rows.length} recipes: ${Object.entries(report.how).map(([k, n]) => `${k} ${n}`).join(", ")}`);
  console.log(`left out: ${report.noSkill} without a yellow or grey skill, ${report.cooldown} with a cooldown, ${report.tooHigh} learned at ${MAX_SKILL}, ${report.neverPoints} smelts already grey when learned`);
  for (const [title, list] of [["names in recipe-sources.txt that match no recipe", report.unmatchedSources], ["recipe items that match no recipe", report.unmatchedTeach], ["skills that contradict the game's tables", report.skillClash], ["changes in enchant-hotfixes.txt that no longer apply", report.oldHotfixes]] as const) {
    console.log(`${list.length} ${title}${list.length ? `:\n  ${list.join("\n  ")}` : ""}`);
  }
}

if (process.argv[1]?.endsWith("build-leveling.ts")) main();
