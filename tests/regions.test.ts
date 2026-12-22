import { readFileSync } from "node:fs";
import { runInNewContext } from "node:vm";
import { describe, expect, it } from "vitest";
import { REGION_HOUSES, REGION_UNUSED, discover, hardcoreHouses, houseFaction, parseRegion, regionPrefix } from "../collector/regions";
import { historyDueNow } from "../collector/r2-publish";
import { houseKey, mergeMetas, r2Path, regionOfHouse, regionPath, type Meta } from "../src/data/live";
import { houseId, houseSetting, linkState, realmGroupsOf } from "../src/app/store";

describe("regions (collector)", () => {
  it("collects the four rulesets in the US and EU, and PvP and Normal in KR and TW", () => {
    expect(REGION_HOUSES.us.map((h) => h.id)).toEqual([110, 113, 116, 111, 114, 117, 119, 120, 121, 123, 124, 125]);
    expect(REGION_HOUSES.eu).toEqual(REGION_HOUSES.us);
    expect(REGION_HOUSES.kr.map((h) => h.id)).toEqual([110, 113, 116, 111, 114, 117]);
    expect(regionPrefix("us")).toBe("");
    expect(regionPrefix("eu")).toBe("eu/");
    expect(parseRegion(undefined)).toBe("us");
    expect(parseRegion(" EU ")).toBe("eu");
    expect(() => parseRegion("cn")).toThrow(/unknown region/);
  });

  it("reports a ruleset or house that appears after launch (Hardcore), never the known empty ones", () => {
    const listed = [110, 111, 112, 113, 114, 115, 116, 117, 118, 119, 120, 121, 123, 124, 125];
    const now = 1_800_000_000;
    const today = discover([{ id: 1, name: { en_US: "PvP" } }, { id: 2, name: "Normal" }, { id: 3 }, { id: 15 }], listed, REGION_HOUSES.us, now);
    expect(today.newRulesets).toEqual([]);
    expect(today.newHouses).toEqual([]);
    expect(today.rulesets[0]).toEqual({ id: 1, name: "PvP" });
    const later = discover([{ id: 1 }, { id: 2 }, { id: 3 }, { id: 15 }, { id: 20, name: { en_US: "Hardcore" } }], [...listed, 126, 127, 128], REGION_HOUSES.us, now);
    expect(later.newRulesets).toEqual([{ id: 20, name: "Hardcore" }]);
    expect(later.newHouses).toEqual([126, 127, 128]);
    // KR lists the roleplay houses too but has no roleplay ruleset: not news.
    expect(discover([{ id: 1 }, { id: 2 }], listed, REGION_HOUSES.kr, now, REGION_UNUSED.kr).newHouses).toEqual([]);
  });

  it("collects the Hardcore ruleset's own houses from its first hour, only when each names one faction", () => {
    const launch = [110, 111, 113, 114, 116, 117, 119, 120, 121, 123, 124, 125].map((id) => ({ id, name: "Auction House" }));
    const known = [1, 2, 3, 15].map((id) => ({ ruleset: { id }, auctions: launch }));
    const hc = (auctions: { id: number; name?: unknown }[], name: unknown = { en_US: "Hardcore" }) => [...known, { ruleset: { id: 20, name }, auctions: [...launch, ...auctions] }];
    const three = [{ id: 126, name: { en_US: "Alliance Auction House" } }, { id: 127, name: "Horde Auction House" }, { id: 128, name: "Blackwater Auction House" }];
    expect(hardcoreHouses(hc(three), REGION_HOUSES.us)).toEqual([
      { id: 126, realm: "hc", faction: "alliance" }, { id: 127, realm: "hc", faction: "horde" }, { id: 128, realm: "hc", faction: "blackwater" },
    ]);
    expect(hardcoreHouses(known, REGION_HOUSES.us)).toEqual([]);                                     // today: nothing new
    expect(hardcoreHouses(hc(three, "Self-Found Hardcore"), REGION_HOUSES.us)).toEqual([]);           // no auction house there
    expect(hardcoreHouses(hc(three, "Seasonal"), REGION_HOUSES.us)).toEqual([]);                      // not Hardcore: report only
    expect(hardcoreHouses(hc([{ id: 126, name: "Auction House" }]), REGION_HOUSES.us)).toEqual([]);   // no faction in the name
    expect(hardcoreHouses(hc([{ id: 126, name: "Horde" }, { id: 127, name: "Horde" }]), REGION_HOUSES.us)).toEqual([]); // twice
    expect(hardcoreHouses(hc(three), [...REGION_HOUSES.us, { id: 126, realm: "hc", faction: "alliance" }]).map((h) => h.id)).toEqual([127, 128]);
    expect(houseFaction("Neutral Auction House")).toBe("blackwater");
    expect(houseFaction("Alliance and Horde")).toBeNull();
  });

  it("uploads another region's histories once every few hours", () => {
    expect(historyDueNow(0, 1_000, 0)).toBe(true);
    expect(historyDueNow(10_000, 10_001, 1)).toBe(true);
    expect(historyDueNow(0, 3 * 3600 - 900, 3)).toBe(true);
    expect(historyDueNow(0, 2 * 3600, 3)).toBe(false);
  });
});

describe("regions (app)", () => {
  it("keys another region's houses by region and maps them to its R2 folder", () => {
    expect(houseKey("eu", 113)).toBe(1113);
    expect(regionOfHouse(113)).toBe("us");
    expect(regionOfHouse(2110)).toBe("kr");
    expect(regionPath("latest/113.json")).toBeNull();
    expect(regionPath("latest/1113.json")).toBe("eu/latest/113.json");
    expect(r2Path("latest/1113.json")).toBe("eu/latest/113.json");
    expect(r2Path("h2/3117/200.json")).toBe("tw/h64/117/8.json");
    expect(r2Path("h2/113/200.json")).toBe("h64/113/8.json");
    expect(r2Path("weekly/1110.json")).toBe("eu/weekly/110.json");
  });

  it("merges the regions' meta files under the app's keys", () => {
    const house = (id: number) => ({ id, realm: "pvp", faction: "horde" as const, snapshot: 1, lastModified: null, items: 5 });
    const us: Meta = { updated: 1, iconBase: "x", houses: [house(113)] };
    const merged = mergeMetas(us, [["eu", { updated: 1, iconBase: "x", houses: [house(113)] }]]);
    expect(merged.regions).toEqual(["us", "eu"]);
    expect(merged.houses.map((h) => h.id)).toEqual([113, 1113]);
    expect(merged.houses[1]!.region).toBe("eu");
  });

  it("picks houses, labels and links per region; US keys are unchanged", () => {
    expect(houseId({ realm: "pvp", faction: "horde" })).toBe(113);
    expect(houseId({ region: "us", realm: "b", faction: "alliance" })).toBe(111);
    expect(houseId({ region: "eu", realm: "pvp", faction: "horde" })).toBe(1113);
    expect(realmGroupsOf("tw").map((g) => g.id)).toEqual(["pvp", "b"]);
    expect(houseSetting(1117)).toEqual({ region: "eu", realm: "b", faction: "blackwater" });
    expect(houseSetting(2120)).toBeNull();
    expect(linkState("?house=1113&item=2589")).toMatchObject({ region: "eu", realm: "pvp", faction: "horde", chartItem: 2589 });
    expect(linkState("?house=113")).toMatchObject({ region: "us", realm: "pvp", faction: "horde" });
  });

  it("the background runner reads another region's prices from its R2 folder only", async () => {
    const urls: string[] = [];
    const kv = new Map<string, string>();
    const handlers = new Map<string, (resolve: (v?: unknown) => void, reject: (e: unknown) => void, args?: unknown) => unknown>();
    const notes: { body: string }[] = [];
    runInNewContext(readFileSync("public/runners/alerts.js", "utf8"), {
      addEventListener: (n: string, fn: never) => handlers.set(n, fn),
      CapacitorKV: { get: (k: string) => (kv.has(k) ? { value: kv.get(k)! } : undefined), set: (k: string, v: string) => kv.set(k, v) },
      CapacitorNotifications: { schedule: (l: { body: string }[]) => notes.push(...l) },
      fetch: async (url: string) => {
        urls.push(url);
        return { ok: url.includes("/eu/latest/113.json"), json: async () => ({ t: Math.floor(Date.now() / 1000), items: { "2589": [100, 120, 5, 2, 0, 130, -1] } }) };
      },
      Date, Math, JSON,
    });
    const fire = (n: string, args?: unknown) => new Promise((res, rej) => handlers.get(n)!(res, rej, args));
    await fire("syncAlerts", { alerts: [{ id: "e", itemId: 2589, house: 1113, field: "market", op: "below", price: 200, active: true, createdAt: 0 }], lang: "en", names: {} });
    await fire("checkAlerts");
    expect(urls).toHaveLength(1);
    expect(urls[0]).toMatch(/^https:\/\/data\.kcaron\.top\/eu\/latest\/113\.json/);
    expect(notes).toHaveLength(1);
  });
});
