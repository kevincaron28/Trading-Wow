/**
 * Gathering professions for the Level up calculator (26 Dec 2026, ROADMAP item 51): what gives points at which skill and
 * where. Facts read on 26 Dec 2026 from WoW Forever pages, none of them guessed:
 * - skill a node asks for and where it stops giving points: Warcraft Wiki "Forever mining techniques" and "Forever herbalism
 *   techniques" (CC BY-SA 4.0) and Icy Veins, which agree; zones per node: Icy Veins;
 * - which zones to gather in at which skill, and the beasts: wow-professions.com, with Icy Veins (skinning) and Warcraft
 *   Tavern (mining, herbalism, fishing);
 * - fishing: skill to cast and to lose no fish from Warcraft Tavern; lures and their price from the game's item tooltips.
 * Zone and beast names stay in English, as in recipeMerchants.ts.
 */
export type Side = "alliance" | "horde";
/** A zone, and the side it belongs to when the other one can't safely start there. */
export type Zone = readonly [string, Side?];
export type Habitat = "open" | "trees" | "hills" | "water" | "buildings" | "graves" | "caves";

export interface GatherNode {
  item: number;
  /** Skill to gather it, and where it gives no more points. */
  min: number;
  grey: number;
  zones: readonly string[];
  habitat?: Habitat;
  /** Two veins give thorium ore. */
  vein?: "small" | "rich";
}

export interface GatherStep { from: number; to: number; zones: readonly Zone[] }
export interface SkinStep extends GatherStep {
  beasts: readonly { zone: string; side?: Side; names: readonly string[]; levels: readonly [number, number]; from: number; to: number }[];
}
export interface FishStep extends GatherStep {
  /** Skill (lure included) to cast at all, and from which no fish gets away; 0 when the sources differ. */
  cast: number;
  sure: number;
  lure: { item: number; plus: number; copper: number; skill: number } | null;
  /** Fish the zones give that Cooking uses. */
  fish: readonly number[];
}

export const MINING_NODES: readonly GatherNode[] = [
  { item: 2770, min: 1, grey: 100, zones: ["Zephras Isle", "Mulgore", "The Barrens", "Dun Morogh", "Elwynn Forest", "Tirisfal Glades", "Durotar"] },
  { item: 2771, min: 65, grey: 165, zones: ["Ashenvale", "The Barrens", "Redridge Mountains", "Loch Modan", "Hillsbrad Foothills", "Wetlands", "Riverglades"] },
  { item: 2775, min: 75, grey: 175, zones: ["Arathi Highlands", "Thousand Needles", "The Barrens", "Hillsbrad Foothills", "Stranglethorn Vale", "Redridge Mountains", "Riverglades"] },
  { item: 2772, min: 125, grey: 225, zones: ["Arathi Highlands", "Desolace", "Stranglethorn Vale", "Thousand Needles", "Alterac Mountains", "Badlands", "Riverglades"] },
  { item: 2776, min: 155, grey: 255, zones: ["Arathi Highlands", "Badlands", "Stranglethorn Vale", "Tanaris", "The Hinterlands", "Thousand Needles"] },
  { item: 3858, min: 175, grey: 275, zones: ["The Hinterlands", "Tanaris", "Azshara", "Desolace", "Badlands", "Searing Gorge"] },
  { item: 7911, min: 230, grey: 330, zones: ["Winterspring", "The Hinterlands", "Burning Steppes", "Eastern Plaguelands", "Un'Goro Crater", "Azshara"] },
  { item: 11370, min: 230, grey: 330, zones: ["Burning Steppes", "Searing Gorge"] },
  { item: 10620, min: 245, grey: 345, vein: "small", zones: ["Un'Goro Crater", "Silithus", "Burning Steppes", "Winterspring", "Western Plaguelands", "Eastern Plaguelands"] },
  { item: 10620, min: 275, grey: 375, vein: "rich", zones: ["Winterspring", "Eastern Plaguelands", "Azshara", "Burning Steppes", "Un'Goro Crater", "Western Plaguelands"] },
];

const STARTERS: readonly Zone[] = [["Zephras Isle"], ["Elwynn Forest", "alliance"], ["Dun Morogh", "alliance"], ["Teldrassil", "alliance"], ["Durotar", "horde"], ["Mulgore", "horde"], ["Tirisfal Glades", "horde"]];

export const MINING_STEPS: readonly GatherStep[] = [
  { from: 1, to: 65, zones: STARTERS },
  { from: 65, to: 125, zones: [["The Barrens"], ["Hillsbrad Foothills"], ["Redridge Mountains", "alliance"], ["Riverglades"]] },
  { from: 125, to: 175, zones: [["Thousand Needles"], ["Riverglades"], ["Arathi Highlands"], ["Desolace"]] },
  { from: 175, to: 245, zones: [["The Hinterlands"], ["Tanaris"], ["Badlands"], ["Searing Gorge"]] },
  { from: 245, to: 275, zones: [["Un'Goro Crater"], ["Blasted Lands"], ["Felwood"]] },
  { from: 275, to: 300, zones: [["Un'Goro Crater"], ["Eastern Plaguelands"], ["Winterspring"], ["Burning Steppes"]] },
];

export const HERB_NODES: readonly GatherNode[] = [
  { item: 2447, min: 1, grey: 100, habitat: "open", zones: ["Mulgore", "Tirisfal Glades", "Zephras Isle", "Teldrassil", "Durotar", "The Barrens", "Dun Morogh", "Elwynn Forest"] },
  { item: 765, min: 1, grey: 100, habitat: "trees", zones: ["Mulgore", "Tirisfal Glades", "Elwynn Forest", "Teldrassil", "Zephras Isle", "Dun Morogh", "The Barrens", "Durotar"] },
  { item: 2449, min: 15, grey: 115, habitat: "hills", zones: ["Mulgore", "The Barrens", "Tirisfal Glades", "Teldrassil", "Dun Morogh", "Elwynn Forest", "Durotar", "Zephras Isle"] },
  { item: 785, min: 50, grey: 150, habitat: "open", zones: ["The Barrens", "Silverpine Forest", "Loch Modan", "Westfall", "Redridge Mountains"] },
  { item: 2450, min: 70, grey: 170, habitat: "trees", zones: ["The Barrens", "Duskwood", "Silverpine Forest", "Redridge Mountains", "Westfall"] },
  { item: 3820, min: 85, grey: 185, habitat: "water", zones: ["Wetlands", "Stranglethorn Vale", "Ashenvale", "Desolace", "Westfall"] },
  { item: 2453, min: 100, grey: 200, habitat: "buildings", zones: ["Stonetalon Mountains", "The Barrens", "Ashenvale", "Duskwood", "Redridge Mountains"] },
  { item: 3355, min: 115, grey: 215, habitat: "hills", zones: ["Stranglethorn Vale", "Stonetalon Mountains", "Arathi Highlands", "Wetlands", "Thousand Needles"] },
  { item: 3369, min: 120, grey: 220, habitat: "graves", zones: ["Desolace", "Duskwood"] },
  { item: 3356, min: 125, grey: 225, habitat: "open", zones: ["Stranglethorn Vale", "Wetlands", "Hillsbrad Foothills", "Ashenvale", "Stonetalon Mountains"] },
  { item: 3357, min: 150, grey: 250, habitat: "water", zones: ["Dustwallow Marsh", "Stranglethorn Vale", "Swamp of Sorrows", "Wetlands", "Alterac Mountains", "Desolace"] },
  { item: 3818, min: 160, grey: 260, habitat: "trees", zones: ["Dustwallow Marsh", "Stranglethorn Vale", "Arathi Highlands", "Alterac Mountains", "Swamp of Sorrows"] },
  { item: 3821, min: 170, grey: 270, habitat: "hills", zones: ["Stranglethorn Vale", "Feralas", "Arathi Highlands", "Dustwallow Marsh", "Swamp of Sorrows"] },
  { item: 3358, min: 185, grey: 285, habitat: "trees", zones: ["Stranglethorn Vale", "Feralas", "Arathi Highlands", "Dustwallow Marsh", "Swamp of Sorrows"] },
  { item: 3819, min: 195, grey: 295, habitat: "open", zones: ["Alterac Mountains"] },
  { item: 4625, min: 205, grey: 305, habitat: "open", zones: ["Tanaris", "Searing Gorge", "Blasted Lands", "Badlands"] },
  { item: 8831, min: 210, grey: 310, habitat: "buildings", zones: ["Azshara", "The Hinterlands", "Feralas", "Tanaris", "Stranglethorn Vale"] },
  { item: 8836, min: 220, grey: 320, habitat: "open", zones: ["Eastern Plaguelands", "Western Plaguelands", "Felwood"] },
  { item: 8838, min: 230, grey: 330, habitat: "open", zones: ["Feralas", "Azshara", "The Hinterlands", "Un'Goro Crater", "Western Plaguelands"] },
  { item: 8839, min: 235, grey: 335, habitat: "water", zones: ["Swamp of Sorrows", "Un'Goro Crater"] },
  { item: 8845, min: 245, grey: 345, habitat: "caves", zones: ["The Hinterlands"] },
  { item: 8846, min: 250, grey: 350, habitat: "open", zones: ["Felwood", "Blasted Lands", "Desolace"] },
  { item: 13464, min: 260, grey: 360, habitat: "open", zones: ["Azshara", "Un'Goro Crater", "Eastern Plaguelands", "Felwood", "Burning Steppes"] },
  { item: 13463, min: 270, grey: 370, habitat: "open", zones: ["Azshara", "Eastern Plaguelands", "Un'Goro Crater", "Felwood", "Burning Steppes", "Silithus", "Western Plaguelands"] },
  { item: 13465, min: 280, grey: 380, habitat: "hills", zones: ["Winterspring", "Eastern Plaguelands", "Azshara", "Un'Goro Crater", "Burning Steppes"] },
  { item: 13466, min: 285, grey: 385, habitat: "open", zones: ["Eastern Plaguelands", "Western Plaguelands", "Felwood"] },
  { item: 13467, min: 290, grey: 390, habitat: "hills", zones: ["Winterspring"] },
];

export const HERB_STEPS: readonly GatherStep[] = [
  { from: 1, to: 70, zones: STARTERS },
  { from: 70, to: 115, zones: [["The Barrens"], ["Loch Modan", "alliance"], ["Darkshore", "alliance"], ["Silverpine Forest", "horde"]] },
  { from: 115, to: 170, zones: [["Hillsbrad Foothills"], ["Stonetalon Mountains"], ["Wetlands"]] },
  { from: 170, to: 205, zones: [["Stranglethorn Vale"], ["Arathi Highlands"]] },
  { from: 205, to: 230, zones: [["Tanaris"], ["Searing Gorge"]] },
  { from: 230, to: 270, zones: [["The Hinterlands"]] },
  { from: 270, to: 300, zones: [["Felwood"], ["Un'Goro Crater"]] },
];

export const SKIN_STEPS: readonly SkinStep[] = [
  { from: 1, to: 75, zones: STARTERS, beasts: [
    { zone: "Elwynn Forest", side: "alliance", names: ["Young Wolf", "Timber Wolf"], levels: [1, 2], from: 1, to: 75 },
    { zone: "Durotar", side: "horde", names: ["Mottled Boar"], levels: [1, 2], from: 1, to: 75 },
  ] },
  { from: 75, to: 150, zones: [["The Barrens"], ["Loch Modan", "alliance"], ["Wetlands"]], beasts: [
    { zone: "The Barrens", names: ["Sunscale Scytheclaw", "Zhevra Charger", "Ornery Plainstrider"], levels: [16, 18], from: 75, to: 150 },
    { zone: "Loch Modan", side: "alliance", names: ["Elder Mountain Boar", "Black Bear Patriarch", "Loch Crocolisk"], levels: [16, 17], from: 75, to: 130 },
    { zone: "Wetlands", names: ["Mottled Scytheclaw", "Mottled Razormaw"], levels: [25, 27], from: 130, to: 150 },
  ] },
  { from: 150, to: 225, zones: [["Thousand Needles"], ["Hillsbrad Foothills"], ["Duskwood", "alliance"]], beasts: [
    { zone: "Thousand Needles", names: ["Highperch Wyvern", "Highperch Consort", "Highperch Patriarch"], levels: [28, 31], from: 150, to: 225 },
    { zone: "Hillsbrad Foothills", names: ["Cave Yeti", "Ferocious Yeti"], levels: [30, 32], from: 160, to: 225 },
    { zone: "Duskwood", side: "alliance", names: ["Nightbane Worgen", "Nightbane Shadow Weaver", "Nightbane Dark Runner"], levels: [26, 29], from: 150, to: 225 },
  ] },
  { from: 225, to: 250, zones: [["Feralas"], ["Tanaris"]], beasts: [
    { zone: "Feralas", names: ["Feral Scar Yeti", "Enraged Feral Scar", "Hulking Feral Scar"], levels: [43, 46], from: 225, to: 250 },
    { zone: "Tanaris", names: ["Blisterpaw Hyena", "Rabid Blisterpaw"], levels: [47, 48], from: 235, to: 250 },
  ] },
  { from: 250, to: 300, zones: [["Un'Goro Crater"], ["Felwood"], ["Western Plaguelands"], ["Winterspring"]], beasts: [
    { zone: "Un'Goro Crater", names: ["Ravasaur", "Ravasaur Runner", "Ravasaur Hunter", "Venomhide Ravasaur"], levels: [48, 51], from: 250, to: 300 },
    { zone: "Felwood", names: ["Angerclaw Grizzly", "Felpaw Ravager"], levels: [51, 52], from: 255, to: 275 },
    { zone: "Western Plaguelands", names: ["Diseased Wolf", "Diseased Grizzly"], levels: [55, 56], from: 275, to: 300 },
    { zone: "Un'Goro Crater", names: ["Elder Diemetradon", "Frenzied Pterrordax"], levels: [52, 55], from: 280, to: 300 },
    { zone: "Winterspring", names: ["Frostsaber"], levels: [56, 57], from: 280, to: 300 },
  ] },
];

const SHINY = { item: 6529, plus: 25, copper: 50, skill: 1 };
const BRIGHT = { item: 6532, plus: 75, copper: 250, skill: 100 };
export const FISH_STEPS: readonly FishStep[] = [
  { from: 1, to: 75, zones: STARTERS, cast: 1, sure: 25, lure: SHINY, fish: [6303] },
  { from: 75, to: 150, zones: [["The Barrens"], ["Stormwind City", "alliance"], ["Ironforge", "alliance"], ["Darnassus", "alliance"], ["Darkshore", "alliance"], ["Loch Modan", "alliance"], ["Westfall", "alliance"], ["Orgrimmar", "horde"], ["Thunder Bluff", "horde"], ["Undercity", "horde"], ["Silverpine Forest", "horde"]], cast: 1, sure: 0, lure: { item: 6530, plus: 50, copper: 100, skill: 50 }, fish: [6289] },
  { from: 150, to: 225, zones: [["Dustwallow Marsh"], ["Stranglethorn Vale"], ["Arathi Highlands"], ["Alterac Mountains"], ["Desolace"], ["Swamp of Sorrows"], ["Thousand Needles"]], cast: 126, sure: 225, lure: BRIGHT, fish: [6308] },
  { from: 225, to: 300, zones: [["Tanaris"], ["Feralas"], ["The Hinterlands"], ["Felwood"], ["Un'Goro Crater"], ["Western Plaguelands"]], cast: 201, sure: 300, lure: BRIGHT, fish: [8365, 13758] },
];

/** Tools a merchant sells, by profession: item and price (the game's tooltips). Herbalism needs none. */
export const GATHER_TOOLS: Readonly<Record<number, readonly [item: number, copper: number]>> = { 186: [2901, 10], 393: [7005, 10], 356: [6256, 23] };
