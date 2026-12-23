import { describe, expect, it } from "vitest";
import { mkdtempSync, mkdirSync, readFileSync, writeFileSync } from "node:fs";
import { tmpdir } from "node:os";
import { join } from "node:path";
import {
  MIN_LINE_POINTS, SWITCH_FILE, buildReport, indexLine, loadInput, money, pct, pickWeek, publish, renderHtml, writeReport,
  type WeeklyRecapFile,
} from "../collector/weekly-report";

const H = 3_600;
// The US week of 15 to 22 Dec 2026 (Tuesday 15:00 UTC resets), Europe's (Wednesday 04:00 UTC), Korea's last finished one.
const US: [string, number, number] = ["2026-12-22", Date.UTC(2026, 11, 15, 15) / 1000, Date.UTC(2026, 11, 22, 15) / 1000];
const EU: [string, number, number] = ["2026-12-23", Date.UTC(2026, 11, 16, 4) / 1000, Date.UTC(2026, 11, 23, 4) / 1000];
const KR_OLD: [string, number, number] = ["2026-12-16", Date.UTC(2026, 11, 9, 23) / 1000, Date.UTC(2026, 11, 16, 23) / 1000];

const recap = (e: [string, number, number], over: Partial<WeeklyRecapFile> = {}): WeeklyRecapFile => ({
  house: 113, kind: "weekly", key: e[0], start: e[1], end: e[2], indexes: null,
  risers: [[12361, 68474, 123981, 81.06, 212], [999999, 10000, 20000, 100, 50]], // the second item is not in the catalog
  fallers: [[2772, 258000, 113757, -55.9, 140]],
  traded: [[2772, 244286406, 218, 1119846, 13.18]],
  volume: { perDay: 7350045740, prevPerDay: 10031455141, change: -26.73 },
  salesKnown: true,
  ...over,
});
// GoldCandle 100: one point an hour over the US week, from 29.40 to 25.67.
const startH = US[1] / H, endH = US[2] / H;
const hourly: [number, number][] = [];
for (let h = startH; h <= endH; h++) hourly.push([h, h === endH ? 25.67 : h === startH ? 29.4 : 27 + ((h % 7) - 3) / 10]);

function dataDir(): string {
  const dir = mkdtempSync(join(tmpdir(), "weekly-report-"));
  const put = (path: string, v: unknown) => {
    mkdirSync(join(dir, path, ".."), { recursive: true });
    writeFileSync(join(dir, path), JSON.stringify(v));
  };
  put("meta.json", { iconBase: "https://render.worldofwarcraft.com/forever-us/icons/56/" });
  put("items.json", { 12361: ["Blue Sapphire", "Saphir bleu", 2, 7, 7, "134080"], 2772: ["Iron Ore", "Minerai de fer", 1, 7, 7, "134579"] });
  put("index/meta.json", { indexes: [{ id: "gl100", name: { en: "GoldCandle 100" } }, { id: "herbs", name: { en: "Herbs" } }, { id: "ores", name: { en: "Ores & Bars" } }] });
  put("index/113.json", { indexes: { gl100: { hourly } } });
  put("recap/113/list.json", { weekly: [US, ["2026-12-14", US[1] - 7 * 86400, US[1]]] });
  put("recap/113/weekly-2026-12-22.json", recap(US, { indexes: [["gl100", 29.4, 25.67, -12.69], ["herbs", 46.96, 26.13, -44.36], ["ores", 43.55, 47.15, 8.27]] }));
  put("eu/recap/113/list.json", { weekly: [EU] });
  put("eu/recap/113/weekly-2026-12-23.json", recap(EU, { salesKnown: false, volume: null, traded: null }));
  put("eu/items.json", { 12361: ["Blue Sapphire", "Saphir bleu", 2, 7, 7, "134080"] });
  put("kr/recap/113/list.json", { weekly: [KR_OLD] }); // Korea's week of 16 to 23 Dec is not built yet
  return dir;
}

describe("weekly Forever economy report (ROADMAP F10)", () => {
  it("takes each region's own week that overlaps the US week, at least half a week", () => {
    expect(pickWeek({ weekly: [EU] }, US[1], US[2])?.[0]).toBe("2026-12-23");
    expect(pickWeek({ weekly: [KR_OLD] }, US[1], US[2])).toBeNull(); // 32 hours of overlap
    expect(pickWeek(null, US[1], US[2])).toBeNull();
  });

  it("draws the GoldCandle 100 only when the series gives the recap's own two figures", () => {
    expect(indexLine(hourly, US[1], US[2], 29.4, 25.67)?.length).toBe(169);
    expect(indexLine(hourly, US[1], US[2], 29.5, 25.67)).toBeNull();
    expect(indexLine(hourly.slice(0, MIN_LINE_POINTS - 2).concat([hourly[hourly.length - 1]!]), US[1], US[2], 29.4, 25.67)).toBeNull();
    expect(indexLine(hourly.slice(0, -10), US[1], US[2], 29.4, 25.67)).toBeNull(); // no value in the last 3 hours
  });

  it("restates the recap files' figures, region by region, and says when a region is missing", () => {
    const rep = buildReport(loadInput(dataDir()))!;
    expect(rep.key).toBe("2026-12-22");
    expect(rep.regions.map((r) => [r.region, r.status, r.key])).toEqual([["us", "ok", "2026-12-22"], ["eu", "ok", "2026-12-23"], ["kr", "not-ready", null], ["tw", "missing", null]]);
    const us = rep.regions[0]!;
    expect(us.indexes?.map((x) => [x.name, x.after])).toEqual([["GoldCandle 100", 25.67], ["Herbs", 26.13], ["Ores & Bars", 47.15]]);
    expect(us.line?.length).toBe(169);
    expect(us.risers.map((x) => x.name)).toEqual(["Blue Sapphire"]); // an item without a name is left out
    expect(us.notes).toEqual([
      "The GoldCandle 100 fell 13% over the week, from 29.40 to 25.67 points.",
      "Among the sector indexes, Herbs moved most: -44%.",
      "Biggest riser among busy items: Blue Sapphire, +81% to 12g 39s 81c.",
      "Biggest faller: Iron Ore, -56% to 11g 37s 57c.",
      "Most gold traded: Iron Ore, about 24,429 gold a day (218 sold a day).",
      "Gold traded a day on busy items: about 735,005 gold, down 27% on the week before.",
    ]);
    const eu = rep.regions[1]!;
    expect(eu.indexes).toBeNull();
    expect(eu.risers[0]?.name).toBe("Blue Sapphire");
    expect(eu.fallers[0]?.name).toBe("Iron Ore"); // the US catalog fills in names the region's own lacks
    expect(eu.notes.at(-1)).toBe("Sales are not known for this week: Blizzard did not refresh the auction house often enough to count them.");
  });

  it("never claims a cause or gives advice in what it writes", () => {
    const rep = buildReport(loadInput(dataDir()))!;
    const text = rep.regions.flatMap((r) => r.notes).join(" ");
    expect(text).not.toMatch(/\b(because|due to|thanks to|caused|buy|sell now|should|will)\b/i);
    const html = renderHtml(rep);
    expect(html).toContain("WoW: Forever economy, week of Dec 15 – Dec 22, 2026");
    expect(html).toContain("not buying or selling advice");
    expect(html).toContain("GoldCandle's indexes are computed for the US houses only so far.");
    expect(html).toContain("This region's week is not finished or not built yet.");
    expect(html).not.toMatch(/<script/i);
  });

  it("writes the page and its figures, and publishes nothing without the switch file", async () => {
    const out = mkdtempSync(join(tmpdir(), "weekly-report-out-"));
    expect(writeReport(dataDir(), out)).toBe("2026-12-22");
    expect(readFileSync(join(out, "2026-12-22.html"), "utf8")).toContain("<h2>Europe</h2>");
    expect(JSON.parse(readFileSync(join(out, "2026-12-22.json"), "utf8")).regions).toHaveLength(4);
    const env = { R2_ACCOUNT_ID: "a", R2_ACCESS_KEY_ID: "b", R2_SECRET_ACCESS_KEY: "c", R2_BUCKET: "d" };
    expect(await publish(out, "2026-12-22", join(out, SWITCH_FILE), env)).toMatch(/^not published: GOLDCANDLE_WEEKLY_PAGE is off/);
    writeFileSync(join(out, SWITCH_FILE), "");
    expect(await publish(out, "2026-12-22", join(out, SWITCH_FILE), {})).toBe("not published: R2 is not configured");
  });

  it("formats coins and percents like the app", () => {
    expect(money(123981)).toBe("12g 39s 81c");
    expect(money(10000)).toBe("1g");
    expect(pct(-12.69)).toBe("-13%");
    expect(pct(4.21)).toBe("+4.2%");
  });
});
