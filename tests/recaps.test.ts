import { describe, expect, it } from "vitest";
import { addToList, finishRecap, periods, recapsDue, ROLLING_EVERY_HOURS, type RecapList } from "../collector/recaps";
import { mkdtempSync, mkdirSync, writeFileSync } from "node:fs";
import { tmpdir } from "node:os";
import { join } from "node:path";
import { buildRecap, type WeeklyInput } from "../collector/weekly";
import { INDEXES, basketChanges, chooseBasket, isQuarterly, lastRebalance, nextRebalance, type Period, type MapSeries as Series } from "../collector/indexes";
import { GUILDED_PLAY_URL, KCARON_WEB_URL, MAX_TRIES, PLAY_URL, appLink, linksFromEnv, buildMessage, due, linkItems, parseEvent, pendingStep, periodLabel, recapPage, runName, validWebhook, webLink, type RunInfo } from "../collector/discord-recap";
import { recapSummary, type RecapFile } from "../src/lib/weekly";
import type { HourRow } from "../collector/store";

const H = 3_600;
const iso = (h: number) => new Date(h * H * 1000).toISOString();

describe("recaps due (the collector VM rebuilds a house only then)", () => {
  it("is due when a period ended without a recap or the rolling weekly is 6 hours behind", () => {
    const dir = mkdtempSync(join(tmpdir(), "recaps-due-"));
    const H = 3600;
    const snapshotH = Date.UTC(2026, 11, 2, 12) / 1000 / H;
    expect(recapsDue(dir, 113, snapshotH)).toBe(true); // nothing yet
    mkdirSync(join(dir, "weekly"));
    mkdirSync(join(dir, "recap", "113"), { recursive: true });
    writeFileSync(join(dir, "weekly", "113.json"), JSON.stringify({ end: snapshotH * H }));
    for (const kind of ["daily", "weekly", "monthly"] as const) for (const [, , key] of periods(kind, snapshotH, 7)) writeFileSync(join(dir, "recap", "113", `${kind}-${key}.json`), "{}");
    expect(recapsDue(dir, 113, snapshotH)).toBe(false);
    expect(recapsDue(dir, 113, snapshotH + ROLLING_EVERY_HOURS)).toBe(true); // rolling weekly 6 hours behind
    expect(recapsDue(dir, 113, snapshotH + 2)).toBe(true); // 2 Dec 13:00 UTC: the daily recap is due
  });
});

describe("recap periods", () => {
  const now = Date.UTC(2026, 10, 26, 14) / 1000 / H; // Thursday 26 Nov 2026, 14:00 UTC

  it("ends the day and the month at 13:00 UTC, the week at the weekly reset (US: Tuesday 15:00 UTC)", () => {
    const [d] = periods("daily", now, 1);
    expect([iso(d![0]), iso(d![1]), d![2]]).toEqual(["2026-11-25T13:00:00.000Z", "2026-11-26T13:00:00.000Z", "2026-11-26"]);
    const [w] = periods("weekly", now, 1);
    expect([iso(w![0]), iso(w![1]), w![2]]).toEqual(["2026-11-17T15:00:00.000Z", "2026-11-24T15:00:00.000Z", "2026-11-24"]);
    const [m] = periods("monthly", now, 1);
    expect([iso(m![0]), iso(m![1]), m![2]]).toEqual(["2026-10-01T13:00:00.000Z", "2026-11-01T13:00:00.000Z", "2026-10"]);
  });

  it("ends the day at 12:00 UTC from 22 Dec 2026 on, the month from January 2027 on (Kevin: start the daily sooner)", () => {
    const at = (y: number, mo: number, d: number, h: number) => Date.UTC(y, mo, d, h) / 1000 / H;
    expect(periods("daily", at(2026, 11, 22, 11), 1)[0]![2]).toBe("2026-12-21"); // 6 AM Toronto: the 22nd isn't over
    const [d22, d21, d20] = periods("daily", at(2026, 11, 22, 12), 3);
    expect([iso(d22![0]), iso(d22![1]), d22![2]]).toEqual(["2026-12-21T13:00:00.000Z", "2026-12-22T12:00:00.000Z", "2026-12-22"]);
    expect([iso(d21![0]), iso(d21![1]), d21![2]]).toEqual(["2026-12-20T13:00:00.000Z", "2026-12-21T13:00:00.000Z", "2026-12-21"]);
    expect(d20![2]).toBe("2026-12-20");
    const [d23] = periods("daily", at(2026, 11, 23, 12), 1);
    expect([iso(d23![0]), iso(d23![1])]).toEqual(["2026-12-22T12:00:00.000Z", "2026-12-23T12:00:00.000Z"]);
    expect(periods("monthly", at(2027, 0, 1, 11), 1)[0]![2]).toBe("2026-11");
    const [dec] = periods("monthly", at(2027, 0, 1, 12), 1);
    expect([iso(dec![0]), iso(dec![1]), dec![2]]).toEqual(["2026-12-01T13:00:00.000Z", "2027-01-01T12:00:00.000Z", "2026-12"]);
  });

  it("waits for 13:00 UTC before a day is over", () => {
    const before = Date.UTC(2026, 10, 26, 12) / 1000 / H;
    expect(periods("daily", before, 1)[0]![2]).toBe("2026-11-25");
    expect(periods("monthly", Date.UTC(2026, 11, 1, 13) / 1000 / H, 1)[0]![2]).toBe("2026-11");
  });

  it("keeps the newest periods in the list and returns the ones dropped", () => {
    const list: RecapList = { v: 1, daily: [], weekly: [], monthly: [] };
    for (let i = 0; i < 62; i++) addToList(list, "daily", [`d${i}`, i, i + 1]);
    expect(list.daily).toHaveLength(60);
    expect(list.daily[0]![0]).toBe("d61");
    expect(addToList(list, "daily", ["d62", 62, 63])).toEqual(["d2"]);
  });
});

describe("recap contents", () => {
  const END = 500_000;
  const hours = (from: number, price: (h: number) => number, sold: number): HourRow[] => {
    const out: HourRow[] = [];
    for (let h = from; h <= END; h++) out.push([h, price(h), price(h), 50, 10, sold]);
    return out;
  };

  it("ranks the most traded items by gold a day and compares raid consumable sales with the period before", () => {
    const input: WeeklyInput = {
      house: 113,
      faction: "horde",
      histories: new Map([
        [1, { h: hours(END - 60, () => 10_000, 1), d: [] }], // 24 a day x 1g
        [2, { h: hours(END - 60, () => 1_000, 5), d: [] }], // 120 a day x 10s
        [3, { h: hours(END - 60, () => 50_000, 2), d: [] }], // flask: 48 a day x 5g
        [4, { h: hours(END - 60, (h) => (h > END - 24 ? 30_000 : 30_000), (0)), d: [] }],
      ]),
      early: new Map(),
      classOf: () => 7,
      indexes: {},
      book: null,
      raidItem: (id) => id === 3,
    };
    const r = buildRecap(input, END - 24, END)!;
    expect(r.traded!.map((x) => x[0])).toEqual([3, 1, 2]);
    expect(r.traded![0]![2]).toBe(48);
    expect(r.raid!.soldPerDay).toBe(48);
    expect(r.raid!.prevSoldPerDay).toBe(48);
    expect(r.raid!.change).toBeCloseTo(0);
    expect(r.raid!.rows.map((x) => x[0])).toEqual([3]);
  });

  it("speaks of the day, the week or the month, and announces a rebalance coming within a week", () => {
    const base = { v: 1 as const, house: 113, start: 0, end: Date.UTC(2026, 10, 26, 13) / 1000, ownSince: 0, indexes: [["gl100", 100, 102, 2]] as [string, number, number, number][], risers: null, fallers: null, highs: null, lows: null, flips: null, crafts: null };
    const r = finishRecap(base, "daily", "2026-11-26");
    expect(r.rebalance).toEqual({ last: null, next: Date.UTC(2026, 11, 1, 15) / 1000, quarterly: false });
    const now = Date.UTC(2026, 10, 26, 14) / 1000;
    const en = recapSummary(r, "daily", "en", String, String, now);
    expect(en[0]).toBe("The GoldCandle 100 rose 2.0% over the day.");
    expect(en).toContain("The indexes rebalance on December 1 at 15:00 UTC (monthly).");
    expect(recapSummary(r, "monthly", "fr", String, String, now)[0]).toBe("Le GoldCandle 100 a monté de 2,0 % ce mois-ci.");
  });
});

describe("index rebalancing", () => {
  const herbs = INDEXES.find((d) => d.id === "herbs")!;
  const t = 1000 * H;
  // 40 herbs; item i trades (41 - i) units an hour at 100 copper: item 1 is the busiest.
  const items = new Map<number, Series>();
  const catalog = new Map<number, { itemClass: number; subclass: number }>();
  for (let i = 1; i <= 40; i++) {
    const s: Series = { price: new Map(), sold: new Map() };
    for (let h = 1000 - 167; h <= 1000; h++) { s.price.set(h, 100); s.sold.set(h, 41 - i); }
    items.set(i, s);
    catalog.set(i, { itemClass: 7, subclass: 9 });
  }

  it("keeps constituents ranked within 1.2 x the basket size and fills the rest by rank", () => {
    const plain = chooseBasket(herbs, items, catalog, t, 168).map(([id]) => id);
    expect(plain).toEqual(Array.from({ length: 30 }, (_, i) => i + 1));
    // Incumbents 31..36 rank within 36 (1.2 x 30): they stay, and only the top 24 newcomers join.
    const incumbents = [31, 32, 33, 34, 35, 36, 37, 38];
    const buffered = chooseBasket(herbs, items, catalog, t, 168, { incumbents, buffer: 1.2 }).map(([id]) => id).sort((a, b) => a - b);
    expect(buffered).toEqual([...Array.from({ length: 24 }, (_, i) => i + 1), 31, 32, 33, 34, 35, 36]);
  });

  it("drops items below the liquidity and value thresholds", () => {
    // 100 copper x (41 - i) units an hour x 24 = gold a day; a 1 gold floor keeps items selling 5+ an hour.
    const basket = chooseBasket(herbs, items, catalog, t, 168, { minSoldPerDay: 1, minDailyValue: 100 * 24 * 36 }).map(([id]) => id);
    expect(Math.max(...basket)).toBe(5);
  });

  it("schedules a quarterly review in January, April, July and October", () => {
    expect(isQuarterly(Date.UTC(2027, 0, 5, 15) / 1000)).toBe(true);
    expect(isQuarterly(Date.UTC(2026, 11, 1, 15) / 1000)).toBe(false);
    expect(nextRebalance(Date.UTC(2026, 11, 2) / 1000)).toEqual({ at: Date.UTC(2027, 0, 5, 15) / 1000, quarterly: true });
    expect(lastRebalance(Date.UTC(2026, 11, 2) / 1000)).toBe(Date.UTC(2026, 11, 1, 15) / 1000);
  });

  it("lists what came in and went out at each rebalance", () => {
    const periodsList: Period[] = [
      { start: 1, level: 100, basket: [[1, 0.5, 10], [2, 0.5, 10]] },
      { start: Date.UTC(2026, 11, 1, 15) / 1000, level: 104, kind: "monthly", basket: [[1, 0.6, 11], [3, 0.4, 5]] },
    ];
    expect(basketChanges(periodsList)).toEqual([{ at: Date.UTC(2026, 11, 1, 15) / 1000, kind: "monthly", added: [[3, 0.4]], removed: [[2, 0.5]], kept: 1, level: 104 }]);
  });
});

describe("Discord recap post", () => {
  const recap: RecapFile = {
    v: 1, house: 113, kind: "weekly", key: "2026-11-30",
    start: Date.UTC(2026, 10, 23, 13) / 1000, end: Date.UTC(2026, 10, 30, 13) / 1000, ownSince: 0,
    indexes: [["gl100", 100, 103, 3], ["herbs", 80, 70, -12.5]],
    risers: [[7, 10_000, 15_000, 50, 30]], fallers: [], highs: [], lows: [],
    flips: { found: 1, paid: 1, reached: 1, rows: [[7, 0, 6_000, 10_000, 3_500, 10_000, 58, 1, 12]] },
    crafts: null, traded: [[7, 300_000, 30, 10_000, 5]], raid: { soldPerDay: 100, prevSoldPerDay: 80, change: 25, rows: [[9, 50, 20_000, null]] },
    rebalance: { last: null, next: Date.UTC(2026, 11, 1, 15) / 1000, quarterly: false },
  };
  const names = { item: (id: number) => (id === 7 ? "Black Lotus" : `Item ${id}`), index: (id: string) => (id === "gl100" ? "GoldCandle 100" : "Herbs"), house: "PvP Horde" };

  it("posts a short message as GoldCandle only: summary, four numbers, links, then the images", () => {
    const images = ["1-overview.png", "2-movers.png", "3-raid.png", "4-desk.png"];
    type Msg = { username: string; embeds: { title?: string; url?: string; image?: { url: string }; fields?: { name: string; value: string; inline: boolean }[]; description?: string }[] };
    const msg = buildMessage(recap, "en", names, images, recap.end + 1800, undefined, { web: "https://example.com/ledger/" }) as Msg;
    expect(msg.username).toBe("GoldCandle");
    const embed = msg.embeds[0]!;
    expect(embed.title).toBe("Weekly recap · 23 Nov – 30 Nov 2026 · PvP Horde");
    expect(embed.image?.url).toBe("attachment://1-overview.png");
    // The other images share the main embed's URL: Discord shows them as one gallery.
    expect(msg.embeds.slice(1).map((e) => [e.url, e.image?.url])).toEqual(images.slice(1).map((f) => [embed.url, `attachment://${f}`]));
    expect(embed.url).toBe("https://example.com/ledger/?house=113&tab=overview");
    expect(embed.fields!.every((f) => f.inline)).toBe(true);
    expect(embed.fields!.map((f) => f.name).filter((n) => n !== "\u200b")).toEqual(["GoldCandle 100", "Biggest sector move", "Raid consumables"]);
    expect(embed.description).toContain("[GoldCandle on Google Play](https://play.google.com/store/apps/details?id=top.kcaron.goldline)");
    expect(embed.description).toContain("[Open the market](https://example.com/ledger/?house=113&tab=overview)");
    expect(embed.description).toContain("[Read the full recap](https://kcaron.top/goldcandle/recaps/)");
    expect(recapPage(113, "daily", "fr")).toBe("https://kcaron.top/fr/goldcandle/recaps/pvp-horde/today/");
    expect(recapPage(110, "daily", "fr")).toBeNull();
    // Guilded is named once, as the owner's other app on Google Play (Kevin, 7 Dec 2026: mention both apps).
    expect(embed.description).toContain(`[Guilded, the guild app](${GUILDED_PLAY_URL})`);
    expect(msg.username).not.toMatch(/guilded/i);
    // Without a web address: no market link, no item links, the images one per embed.
    const plain = buildMessage(recap, "fr", names, images, recap.end) as Msg;
    expect(plain.embeds[0]!.description).not.toContain("Ouvrir le marché");
    expect(plain.embeds).toHaveLength(4);
    expect(plain.embeds[0]!.description).toContain("[Guilded, l'appli de guilde]");
  });

  it("always links the app as its Play Store listing, never a tester page", () => {
    expect(appLink(undefined, "fr")).toEqual({ label: "GoldCandle sur Google Play", url: PLAY_URL });
    expect(appLink("https://example.com/testers/", "fr")).toEqual({ label: "GoldCandle sur Google Play", url: PLAY_URL });
    expect(appLink("javascript:alert(1)", "en").url).toBe(PLAY_URL);
    const msg = buildMessage(recap, "fr", names, [], recap.end, undefined, { app: "https://play.google.com/apps/testing/top.kcaron.goldline" }) as { embeds: { description: string }[] };
    expect(msg.embeds[0]!.description).toContain(`📱 [GoldCandle sur Google Play](${PLAY_URL})`);
  });

  it("uses the Play listing and the kcaron.top web app, ignoring leftover tester settings", () => {
    expect(linksFromEnv({}, "fr")).toEqual({ app: PLAY_URL, web: KCARON_WEB_URL });
    expect(linksFromEnv({ GOBLIN_LINKS_LIVE: "1", GOBLIN_APP_URL: "https://kcaron.top/fr/goldcandle/testers/" }, "fr").app).toBe(PLAY_URL);
    expect(linksFromEnv({ GOBLIN_APP_URL: "https://play.google.com/apps/testing/top.kcaron.goldline" }, "en").app).toBe(PLAY_URL);
    expect(linksFromEnv({ GOBLIN_WEB_URL: "https://example.com/" }, "en").web).toBe("https://example.com/");
    expect(webLink(KCARON_WEB_URL, 113, 22457)).toBe("https://kcaron.top/goldcandle/app/?house=113&item=22457");
  });

  it("links item names in the summary to their page, longest names first", () => {
    const link = (id: number) => webLink("https://example.com/", 113, id);
    const out = linkItems("Elixir of the Mongoose rose; Mongoose fell.", [{ id: 2, name: "Mongoose" }, { id: 1, name: "Elixir of the Mongoose" }], link);
    expect(out).toBe("[Elixir of the Mongoose](https://example.com/?house=113&item=1) rose; [Mongoose](https://example.com/?house=113&item=2) fell.");
    expect(webLink("javascript:alert(1)", 113, 1)).toBeNull();
    expect(webLink(undefined, 113)).toBeNull();
  });

  it("labels the month by name", () => {
    expect(periodLabel({ kind: "monthly", start: Date.UTC(2026, 10, 1, 13) / 1000, end: Date.UTC(2026, 11, 1, 13) / 1000 }, "fr")).toBe("Novembre 2026");
  });

  it("accepts only well-formed recap events (they come from a dispatch payload)", () => {
    expect(parseEvent("113", "daily", "2026-11-26")).toEqual({ house: 113, kind: "daily", key: "2026-11-26" });
    expect(parseEvent(113, "yearly", "2026-11-26")).toBeNull();
    expect(parseEvent(113, "daily", "2026-11-26; rm -rf /")).toBeNull();
    expect(parseEvent("1e9", "daily", "2026-11-26")).toBeNull();
  });

  it("accepts the monthly recap's key, which is a month (audit S7: the monthly recap never posted)", () => {
    // recaps.ts keys monthly recaps "2026-11"; a day-only check refused every one of them.
    const monthly = periods("monthly", Date.UTC(2026, 11, 2) / 1000 / H, 1)[0]!;
    expect(monthly[2]).toBe("2026-11");
    expect(parseEvent("113", "monthly", monthly[2])).toEqual({ house: 113, kind: "monthly", key: "2026-11" });
    expect(parseEvent("113", "monthly", "2026-11-30")).toBeNull();
    expect(parseEvent("113", "monthly", "2026-13")).toBeNull();
    expect(parseEvent("113", "daily", "2026-11")).toBeNull();
    expect(parseEvent("113", "weekly", "2026-11-30")).toEqual({ house: 113, kind: "weekly", key: "2026-11-30" });
  });

  it("counts a recap as posted only when its workflow run succeeded", () => {
    const e = { house: 113, kind: "monthly" as const, key: "2026-11" };
    const at = Date.UTC(2026, 11, 1, 14) / 1000;
    const run = (minutes: number, status: string, conclusion: string | null, title = runName(e)): RunInfo => ({ display_title: title, created_at: new Date((at + minutes * 60) * 1000).toISOString(), status, conclusion });
    const p = { key: e.key, at, tries: 1 };
    expect(runName(e)).toBe("Post recap 113 monthly 2026-11");
    expect(pendingStep(p, e, [run(1, "completed", "success")], at + 3600)).toBe("posted");
    expect(pendingStep(p, e, [run(1, "in_progress", null)], at + 3600)).toBe("wait");
    expect(pendingStep(p, e, [], at + 3600)).toBe("wait");
    expect(pendingStep(p, e, [], at + 3 * 3600)).toBe("retry");
    expect(pendingStep(p, e, [run(1, "completed", "failure")], at + 3600)).toBe("retry");
    expect(pendingStep({ ...p, tries: MAX_TRIES }, e, [run(1, "completed", "failure")], at + 3600)).toBe("give-up");
    // Another recap's run, or a run from before this dispatch, says nothing about this one.
    expect(pendingStep(p, e, [run(1, "completed", "success", "Post recap 113 daily 2026-11-30")], at + 3600)).toBe("wait");
    expect(pendingStep(p, e, [run(-60, "completed", "success")], at + 3600)).toBe("wait");
    // The newest run decides: a failure then a running retry waits.
    expect(pendingStep(p, e, [run(1, "completed", "failure"), run(70, "queued", null)], at + 2 * 3600)).toBe("wait");
  });

  it("accepts only Discord webhook URLs", () => {
    expect(validWebhook("https://discord.com/api/webhooks/123/abc-DEF_9")).toBe(true);
    expect(validWebhook("https://example.com/api/webhooks/123/abc")).toBe(false);
    expect(validWebhook("http://discord.com/api/webhooks/123/abc")).toBe(false);
    expect(validWebhook(undefined)).toBe(false);
  });

  it("posts each recap once, only while it is fresh", () => {
    const list: RecapList = { v: 1, daily: [["2026-11-26", 0, 1000 * H]], weekly: [["2026-11-23", 0, 900 * H]], monthly: [] };
    expect(due(list, 113, {}, 1000 * H + 1800)).toEqual([{ kind: "daily", key: "2026-11-26" }]);
    expect(due(list, 113, { "113:daily": "2026-11-26" }, 1000 * H + 1800)).toEqual([]);
    expect(due(list, 113, {}, 1000 * H + 13 * H)).toEqual([]);
    // Sent and waiting for its workflow run: not sent again.
    expect(due(list, 113, {}, 1000 * H + 1800, { "113:daily": { key: "2026-11-26", at: 1000 * H, tries: 1 } })).toEqual([]);
  });
});
