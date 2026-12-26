import { ALL_PROFESSIONS } from "../lib/gathering";
import { MAX_SKILL, type RecipeChoice } from "../lib/leveling";
import { readJson, writeJson } from "../lib/storage";

/** What the player told the Level up calculator about one profession. */
export interface LevelChoices {
  from: number;
  to: number;
  /** Recipe ids they know, and ids they can't get. */
  known: number[];
  skip: number[];
  /** Backup crafts swapped in. */
  pins: { from: number; to: number; recipe: number }[];
  /** Where to buy one recipe, when it differs from the choice for all of them. */
  buy: [number, RecipeChoice][];
}

/** The Level up calculator's settings, saved on the device. */
export interface LevelSettings {
  profession: number;
  choice: RecipeChoice;
  prices: "now" | "avg7";
  make: boolean;
  resale: boolean;
  /** Mining: smelt bought ore where that gives points, and mine only the rest. */
  smelt: boolean;
  by: Record<number, LevelChoices>;
}

const KEY = "goldline:levelup";
const CHOICES: readonly RecipeChoice[] = ["cheapest", "merchant", "ah"];
export const NO_CHOICES: Readonly<LevelChoices> = { from: 1, to: MAX_SKILL, known: [], skip: [], pins: [], buy: [] };

/** A skill the player typed, kept between `lo` and the profession's maximum; `fallback` when it is no number. */
export function skillInput(text: string, lo: number, fallback: number): number {
  const n = Math.floor(Number(text));
  return text.trim() === "" || !Number.isFinite(n) ? fallback : Math.max(lo, Math.min(MAX_SKILL, n));
}

const numbers = (v: unknown): number[] => (Array.isArray(v) ? v.filter((x): x is number => Number.isInteger(x)) : []);

function readChoices(raw: Partial<LevelChoices> | undefined): LevelChoices {
  const from = Number.isInteger(raw?.from) ? Math.max(1, Math.min(MAX_SKILL, raw!.from!)) : NO_CHOICES.from;
  const to = Number.isInteger(raw?.to) ? Math.max(1, Math.min(MAX_SKILL, raw!.to!)) : NO_CHOICES.to;
  return {
    from, to, known: numbers(raw?.known), skip: numbers(raw?.skip),
    pins: Array.isArray(raw?.pins) ? raw!.pins!.filter((p) => p && [p.from, p.to, p.recipe].every(Number.isInteger)) : [],
    buy: Array.isArray(raw?.buy) ? raw!.buy!.filter((b) => Array.isArray(b) && Number.isInteger(b[0]) && CHOICES.includes(b[1])) : [],
  };
}

export function loadLevelSettings(): LevelSettings {
  const saved = readJson<Partial<LevelSettings> | null>(KEY, null);
  const by: Record<number, LevelChoices> = {};
  for (const p of ALL_PROFESSIONS) if (saved?.by?.[p]) by[p] = readChoices(saved.by[p]);
  return {
    profession: ALL_PROFESSIONS.includes(saved?.profession as never) ? saved!.profession! : ALL_PROFESSIONS[0]!,
    choice: CHOICES.includes(saved?.choice as RecipeChoice) ? saved!.choice! : "cheapest",
    prices: saved?.prices === "avg7" ? "avg7" : "now",
    make: saved?.make !== false,
    resale: saved?.resale === true,
    smelt: saved?.smelt !== false,
    by,
  };
}

export function saveLevelSettings(settings: LevelSettings): void {
  writeJson(KEY, settings);
}
