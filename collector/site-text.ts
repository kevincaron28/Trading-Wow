/**
 * The written take on a recap for the kcaron.top recap pages (kcaron repo, site/recaps.mjs), in English and French.
 *
 *   node collector/site-text.ts <dataDir> --house 113 --kind daily --key 2026-12-14 --out <dir>
 *
 * Run by the Post recap workflow after the Discord post (.github/workflows/recap-post.yml): writes
 * <dir>/<kind>-<key>.json = { v: 1, house, kind, key, en: { text, source }, fr: { text, source } }, which the workflow
 * pushes to the `recap-text` branch (<house>/<kind>-<key>.json). The text is collector/recap-ai.ts summarize: the
 * model's text only when it passed the accuracy guard, else the template; `source` says which. Item names follow the
 * language, as the website's tables do (the Discord post keeps English names).
 */
import { mkdirSync, readFileSync, writeFileSync, existsSync } from "node:fs";
import { join } from "node:path";
import type { SiteLang as Lang } from "../src/lib/i18n.ts";
import type { RecapFile, RecapKind } from "../src/lib/weekly.ts";
import { aiConfigFromEnv, summarize, type CardChangeLike, type AiConfig, type Summary, type SummaryNames } from "./recap-ai.ts";
import { FACTIONS, REALMS } from "./discord-recap.ts";

export interface SiteText {
  v: 1;
  house: number;
  kind: RecapKind;
  key: string;
  en: { text: string; source: Summary["source"] };
  fr: { text: string; source: Summary["source"] };
}

type Items = Record<string, [string, string, ...unknown[]]>;
interface Inputs {
  recap: RecapFile;
  items: Items;
  indexNames: Record<string, Record<Lang, string>>;
  house: { realm: string; faction: string } | undefined;
  changes: CardChangeLike[];
}

/** The names the summary may use, in one language: items, indexes, the house, and the whole catalog for the guard. */
export function namesFor(input: Inputs, houseId: number, lang: Lang): SummaryNames {
  const col = lang === "fr" ? 1 : 0;
  const { items, indexNames, house } = input;
  return {
    item: (id) => items[id]?.[col] || items[id]?.[0] || `#${id}`,
    index: (id) => indexNames[id]?.[lang] ?? id,
    house: house ? `${REALMS[house.realm]?.[lang] ?? house.realm} ${FACTIONS[house.faction]?.[lang] ?? house.faction}` : `#${houseId}`,
    catalog: Object.values(items).map((r) => r[col] || r[0]),
  };
}

export async function siteText(input: Inputs, houseId: number, cfg: AiConfig | null, opts: { fetch?: typeof fetch; now?: number } = {}): Promise<SiteText> {
  const now = Math.max(opts.now ?? Date.now() / 1000, input.recap.end);
  const one = async (lang: Lang) => {
    const s = await summarize(input.recap, namesFor(input, houseId, lang), lang, input.changes, cfg, { fetch: opts.fetch, now });
    if (s.problems.length) console.log(`site-text ${lang}: ${s.source} (${s.problems.slice(0, 3).join("; ")})`);
    return { text: s.text, source: s.source };
  };
  const en = await one("en");
  const fr = await one("fr");
  return { v: 1, house: houseId, kind: input.recap.kind, key: input.recap.key, en, fr };
}

function readInputs(dataDir: string, house: number, kind: string, key: string): Inputs {
  const read = <T,>(...path: string[]) => JSON.parse(readFileSync(join(dataDir, ...path), "utf8")) as T;
  const recap = read<RecapFile>("recap", String(house), `${kind}-${key}.json`);
  const meta = read<{ houses: { id: number; realm: string; faction: string }[] }>("meta.json");
  const indexMeta = existsSync(join(dataDir, "index", "meta.json")) ? read<{ indexes: { id: string; name: Record<Lang, string> }[] }>("index", "meta.json") : { indexes: [] };
  type IndexJson = { changes?: { at: number; kind: "monthly" | "quarterly"; added: [number, number][]; removed: [number, number][] }[] };
  const indexes = existsSync(join(dataDir, "index", `${house}.json`)) ? read<{ indexes: Record<string, IndexJson> }>("index", `${house}.json`).indexes : {};
  return {
    recap,
    items: read<Items>("items.json"),
    indexNames: Object.fromEntries(indexMeta.indexes.map((d) => [d.id, d.name])),
    house: meta.houses.find((h) => h.id === house),
    changes: Object.entries(indexes).flatMap(([id, x]) => (x.changes ?? []).map((c) => ({ index: id, at: c.at, kind: c.kind, added: c.added.map(([i]) => i), removed: c.removed.map(([i]) => i) }))),
  };
}

async function main(): Promise<void> {
  const arg = (name: string) => {
    const i = process.argv.indexOf(`--${name}`);
    return i > 0 ? process.argv[i + 1] : undefined;
  };
  const dataDir = process.argv[2];
  const house = Number(arg("house"));
  const kind = arg("kind");
  const key = arg("key");
  const out = arg("out") ?? "site-text";
  if (!dataDir || !Number.isInteger(house) || !/^(daily|weekly|monthly)$/.test(kind ?? "") || !/^\d{4}-\d{2}(-\d{2})?$/.test(key ?? "")) {
    throw new Error("usage: node collector/site-text.ts <dataDir> --house 113 --kind daily --key 2026-12-14 --out <dir>");
  }
  const text = await siteText(readInputs(dataDir, house, kind!, key!), house, aiConfigFromEnv());
  mkdirSync(out, { recursive: true });
  writeFileSync(join(out, `${kind}-${key}.json`), JSON.stringify(text) + "\n");
  console.log(`site-text: ${house} ${kind} ${key} written (en ${text.en.source}, fr ${text.fr.source})`);
}

if (process.argv[1]?.endsWith("site-text.ts")) main().catch((error) => {
  // Never print the model's key or address: only the message.
  console.error(`site-text: ${error instanceof Error ? error.message.replace(/https:\/\/\S+/g, "<url>") : "error"}`);
  process.exit(1);
});
