/**
 * Who sells the merchant recipes that the Level up routes use (26 Dec 2026, ROADMAP item 51): the 27 recipes bought from a
 * merchant in the cheapest routes of the eight faction houses that day, read one by one on Warcraft Wiki (CC BY-SA 4.0). On
 * the 22 pages that name a price, it is the price in Blizzard's item data. Community data from the original game's
 * merchants: a merchant may have moved in WoW Forever. A recipe that is not here shows as sold by a merchant, without a name.
 * `only`: the page says one faction alone can buy it, so the other faction's routes don't. `limited`: a few in stock at a time.
 */
export interface RecipeMerchant { at: readonly (readonly [who: string, zone: string])[]; only?: "alliance" | "horde"; limited?: true }

export const RECIPE_MERCHANTS: Readonly<Record<number, RecipeMerchant>> = {
  // First Aid
  16112: { at: [["Deneb Walker", "Arathi Highlands"], ["Balai Lok'Wein", "Dustwallow Marsh"]] },
  16113: { at: [["Deneb Walker", "Arathi Highlands"], ["Balai Lok'Wein", "Dustwallow Marsh"]] },
  // Alchemy
  5640: { at: [["Defias Profiteer", "Westfall"], ["Xandar Goodbeard", "Loch Modan"], ["Hagrus", "Durotar"], ["Ranik", "The Barrens"]] },
  5643: { at: [["Ulthir", "Teldrassil"], ["Hagrus", "Durotar"]] },
  6057: { at: [["Logannas", "Feralas"], ["Bronk", "Feralas"], ["Glyx Brewright", "Booty Bay"], ["Alchemist Pestlezugg", "Tanaris"]] },
  13478: { at: [["Soolie Berryfizz", "Ironforge"], ["Kor'geld", "Orgrimmar"]], limited: true },
  // Cooking
  5483: { at: [["Grimtak", "Durotar"]], only: "horde" },
  5528: { at: [["Kriggon Talsone", "Westfall"], ["Heldan Galesong", "Darkshore"]], only: "alliance" },
  6326: { at: [["Kriggon Talsone", "Westfall"], ["Tansy Puddlefizz", "Dun Morogh"], ["Nessa Shadowsong", "Teldrassil"], ["Zansoa", "Durotar"], ["Martine Tramblay", "Tirisfal Glades"]] },
  6328: { at: [["Tharynn Bouden", "Elwynn Forest"], ["Khara Deepwater", "Loch Modan"], ["Harn Longcast", "Mulgore"], ["Killian Sanatha", "Silverpine Forest"]] },
  6329: { at: [["Khara Deepwater", "Loch Modan"]], only: "alliance" },
  6330: { at: [["Catherine Leland", "Stormwind City"], ["Lindea Rabonne", "Hillsbrad Foothills"], ["Sewa Mistrunner", "Thunder Bluff"], ["Ronald Burch", "Undercity"], ["Kilxx", "The Barrens"]] },
  6368: { at: [["Catherine Leland", "Stormwind City"], ["Stuart Fleming", "Wetlands"], ["Shankys", "Durotar"], ["Killian Sanatha", "Silverpine Forest"], ["Kilxx", "The Barrens"]] },
  6369: { at: [["Lindea Rabonne", "Hillsbrad Foothills"], ["Stuart Fleming", "Wetlands"], ["Shankys", "Durotar"], ["Lizbeth Cromwell", "Tirisfal Glades"], ["Kelsey Yance", "Stranglethorn Vale"]] },
  6892: { at: [["Drac Roughcut", "Loch Modan"], ["Andrew Hilbert", "Silverpine Forest"]] },
  13939: { at: [["Gikkix", "Tanaris"]] },
  13941: { at: [["Kelsey Yance", "Stranglethorn Vale"]] },
  // Engineering
  16041: { at: [["Gearcutter Cogspinner", "Ironforge"], ["Sovik", "Orgrimmar"]], limited: true },
  16042: { at: [["Gearcutter Cogspinner", "Ironforge"], ["Sovik", "Orgrimmar"]], limited: true },
  18647: { at: [["Buckslappy", "Badlands"], ["Nogg", "Orgrimmar"], ["Sovik", "Orgrimmar"]], limited: true },
  // Enchanting
  16224: { at: [["Lorelae Wintersong", "Moonglade"]] },
  20754: { at: [["Kania", "Silithus"]] },
  20755: { at: [["Kania", "Silithus"]] },
  // Tailoring
  14468: { at: [["Qia", "Winterspring"]], limited: true },
  18487: { at: [["Shen'dralar Provisioner", "Dire Maul"]] },
  22308: { at: [["Kania", "Silithus"]] },
  // Leatherworking
  6474: { at: [["Kalldan Felmoon", "The Barrens"]] },
};
