/**
 * The WoW Forever regions GoldCandle can collect, and their auction houses (7 Dec 2026).
 *
 * Every region uses the same house IDs (Blizzard's `/data/wow/ruleset/{id}/auctions/index` lists 110–125 in each), so a
 * house is named by its region and its ID. The US is the original collection and keeps its files at the root of the
 * data (`latest/113.json`); every other region lives under its own folder on R2 (`eu/latest/113.json`), written by its
 * own run (collector/publish-region.sh) into its own data directory, so a slow or failing region never costs the US.
 *
 * Sources for the layout outside the US (no secret needed to check them again: `BNET_REGION=eu npm run probe:blizzard`):
 * - EU: same five sets as the US, 110/113/116 PvP and 111/114/117 Normal (Fimbulverk/forever-eu-hub, jkc-be/goldbook);
 *   119–121 and 123–125 are the two roleplay rulesets, assumed in the US order (RP, then RP-PvP), not confirmed.
 * - KR and TW: only the PvP and Normal rulesets exist (Pinta365/blizzard_api, "Rulesets replace realms"), so only their
 *   two sets of houses are collected. A house that answers empty is skipped by the collector anyway.
 * - 112/115/118 are empty in every region since launch.
 */
export type Region = "us" | "eu" | "kr" | "tw";
export type Faction = "alliance" | "horde" | "blackwater";
export interface HouseDef { id: number; realm: string; faction: Faction }

export const REGIONS: readonly Region[] = ["us", "eu", "kr", "tw"];

const set = (realm: string, alliance: number, horde: number, blackwater: number): HouseDef[] => [
  { id: alliance, realm, faction: "alliance" },
  { id: horde, realm, faction: "horde" },
  { id: blackwater, realm, faction: "blackwater" },
];
const FULL: readonly HouseDef[] = [...set("pvp", 110, 113, 116), ...set("b", 111, 114, 117), ...set("c", 119, 120, 121), ...set("d", 123, 124, 125)];
const PVP_NORMAL: readonly HouseDef[] = [...set("pvp", 110, 113, 116), ...set("b", 111, 114, 117)];

export const REGION_HOUSES: Readonly<Record<Region, readonly HouseDef[]>> = { us: FULL, eu: FULL, kr: PVP_NORMAL, tw: PVP_NORMAL };

/** Houses known to be empty in every region. Not collected, and not reported as new. */
export const EMPTY_HOUSES: readonly number[] = [112, 115, 118];
/** Listed but not used in a region (KR and TW have no roleplay rulesets): not reported as new. */
export const REGION_UNUSED: Readonly<Record<Region, readonly number[]>> = { us: [], eu: [], kr: [119, 120, 121, 123, 124, 125], tw: [119, 120, 121, 123, 124, 125] };
/** Rulesets known at launch: 1 PvP, 2 Normal, 3 Roleplay, 15 Roleplay PvP. Any other (a Hardcore ruleset) is reported. */
export const KNOWN_RULESETS: readonly number[] = [1, 2, 3, 15];

export function parseRegion(value: string | undefined): Region {
  const r = (value ?? "us").trim().toLowerCase();
  if (!(REGIONS as readonly string[]).includes(r)) throw new Error(`unknown region "${value}" (us, eu, kr or tw)`);
  return r as Region;
}

/**
 * When each region's own collection began (7 Dec 2026, about 14:20 UTC): its recaps (collector/recaps.ts) never cover a
 * period that starts earlier, where it has no prices (the first daily, 8 Dec, misses its first hour or so). The US has prices from launch (collector/recaps.ts FIRST_END).
 */
export const REGION_SINCE: Readonly<Record<Region, number>> = {
  us: 0,
  eu: Date.UTC(2026, 11, 7, 13) / 1000,
  kr: Date.UTC(2026, 11, 7, 13) / 1000,
  tw: Date.UTC(2026, 11, 7, 13) / 1000,
};

/** Where a region's files live on R2: the US at the root, the others in their own folder. */
export const regionPrefix = (region: Region): string => (region === "us" ? "" : `${region}/`);

export interface Discovery {
  /** When the indexes were read (unix seconds). */
  checked: number;
  rulesets: { id: number; name: string }[];
  /** Rulesets that were not there at launch (Hardcore, when Blizzard opens it). */
  newRulesets: { id: number; name: string }[];
  /** Houses listed by Blizzard that GoldCandle does not collect yet (not the known empty ones). */
  newHouses: number[];
}

/** What the ruleset and auction house indexes show that GoldCandle does not collect yet. */
export function discover(
  rulesets: readonly { id: number; name?: unknown }[],
  listedHouses: readonly number[],
  collected: readonly HouseDef[],
  now: number,
  unused: readonly number[] = [],
): Discovery {
  const name = (n: unknown) => (typeof n === "string" ? n : n && typeof n === "object" ? String((n as Record<string, unknown>).en_US ?? "") : "");
  const all = rulesets.map((r) => ({ id: r.id, name: name(r.name) })).sort((a, b) => a.id - b.id);
  const known = new Set(collected.map((h) => h.id));
  return {
    checked: now,
    rulesets: all,
    newRulesets: all.filter((r) => !KNOWN_RULESETS.includes(r.id)),
    newHouses: [...new Set(listedHouses)].filter((id) => !known.has(id) && !EMPTY_HOUSES.includes(id) && !unused.includes(id)).sort((a, b) => a - b),
  };
}
