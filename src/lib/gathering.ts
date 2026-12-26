/**
 * Level up for Mining, Herbalism, Skinning and Fishing (26 Dec 2026, ROADMAP item 51): what to gather or fish between two
 * skills, and where. No source says how many nodes, beasts or catches a point takes, so no count or cost is given. The
 * facts and their sources are in src/data/gathering.ts. Mining also has a craft route: smelting (leveling.ts), whose gaps
 * this guide fills.
 */
import { FISH_STEPS, HERB_NODES, HERB_STEPS, MINING_NODES, MINING_STEPS, SKIN_STEPS, type FishStep, type GatherNode, type GatherStep, type Side, type SkinStep, type Zone } from "../data/gathering.ts";
import { LEVEL_PROFESSIONS, MAX_SKILL, MINING } from "./leveling.ts";

/** Every profession of WoW Forever: nine primary (a character has two) and three secondary (it can have all). */
export const PRIMARY_PROFESSIONS = [171, 164, 333, 202, 182, 165, 186, 393, 197] as const;
export const SECONDARY_PROFESSIONS = [185, 129, 356] as const;
export const ALL_PROFESSIONS: readonly number[] = [...PRIMARY_PROFESSIONS, ...SECONDARY_PROFESSIONS];
export const isGathering = (profession: number): boolean => !(LEVEL_PROFESSIONS as readonly number[]).includes(profession);

/** The highest level of a beast that a skill can skin: 10 up to skill 9, a level per 10 skill to level 20, then per 5. */
export function skinnableLevel(skill: number): number {
  if (skill < 10) return 10;
  return skill < 100 ? 10 + Math.floor(skill / 10) : Math.floor(skill / 5);
}

export interface GuideStep {
  from: number;
  to: number;
  zones: string[];
  nodes: GatherNode[];
  beasts: SkinStep["beasts"];
  fish: Pick<FishStep, "cast" | "sure" | "lure" | "fish"> | null;
}

const STEPS: Readonly<Record<number, readonly GatherStep[]>> = { [MINING]: MINING_STEPS, 182: HERB_STEPS, 393: SKIN_STEPS, 356: FISH_STEPS };
const NODES: Readonly<Record<number, readonly GatherNode[]>> = { [MINING]: MINING_NODES, 182: HERB_NODES };
const sided = (side: Side | undefined, of: Side | undefined): boolean => !side || !of || side === of;

/** The guide between two skills, cut to them; zones and beasts of the other side are left out when the side is known. */
export function gatherGuide(profession: number, from: number, to: number, side?: Side): GuideStep[] {
  const end = Math.min(MAX_SKILL, to);
  return (STEPS[profession] ?? []).filter((s) => s.from < end && s.to > from).map((s) => {
    const a = Math.max(s.from, from);
    const b = Math.min(s.to, end);
    const zones = s.zones.filter(([, of]: Zone) => sided(side, of)).map(([name]) => name);
    return {
      from: a, to: b, zones,
      // What gives points in those zones; what asks for the most skill first, since it gives them for longest.
      nodes: (NODES[profession] ?? []).filter((n) => n.min < b && n.grey > a && n.zones.some((z) => zones.includes(z))).sort((x, y) => y.min - x.min),
      beasts: ((s as SkinStep).beasts ?? []).filter((x) => sided(side, x.side) && x.from < b && x.to > a),
      fish: "sure" in s ? (s as FishStep) : null,
    };
  });
}
