import { describe, expect, it } from "vitest";
import { readFileSync } from "node:fs";
import { EVENTS, compareEvent, eventBasket, eventsNow, spanEnd, spanStart, type DayPrice, type GameEvent } from "../src/lib/events";
import { parseRecipes, type RecipeFile } from "../src/lib/crafting";

const DAY = 86_400;
const at = (date: string) => Date.parse(`${date}T12:00:00Z`) / 1000;

describe("event calendar", () => {
  it("has Winter Veil on Blizzard's posted dates, with its source, and the Darkmoon Faire with none yet", () => {
    const veil = EVENTS.find((e) => e.id === "winter-veil")!;
    expect(veil.spans).toEqual([{ start: "2026-12-15", end: "2027-01-02", source: "https://worldofwarcraft.blizzard.com/news/24315750", checked: "2026-12-23" }]);
    for (const e of EVENTS) for (const s of e.spans) expect(s.source).toMatch(/^https:\/\/(worldofwarcraft|news)\.blizzard\.com\//);
    expect(EVENTS.find((e) => e.id === "darkmoon-faire")!.spans).toEqual([]);
  });

  it("takes each show highlight from Blizzard's own post", () => {
    const veil = EVENTS.find((e) => e.id === "winter-veil")!;
    expect(veil.highlights!.length).toBeGreaterThanOrEqual(5);
    for (const e of EVENTS) for (const h of e.highlights ?? []) {
      expect(h.source).toMatch(/^https:\/\/(worldofwarcraft|news)\.blizzard\.com\//);
      expect(["do", "vendor", "date"]).toContain(h.kind);
      expect(h.text).not.toMatch(/\d/);
    }
  });

  it("shows an event coming up, running and recently ended, never one with no dates", () => {
    const veil = EVENTS.find((e) => e.id === "winter-veil")!;
    expect(eventsNow(at("2026-12-01"))).toEqual([]);
    expect(eventsNow(at("2026-12-10"))).toMatchObject([{ state: "soon", days: 5 }]);
    expect(eventsNow(at("2026-12-23"))).toMatchObject([{ event: veil, state: "on", days: 11 }]);
    expect(eventsNow(at("2027-01-02"))).toMatchObject([{ state: "on", days: 1 }]); // the last day
    expect(eventsNow(at("2027-01-05"))).toMatchObject([{ state: "ended", days: 2 }]);
    expect(eventsNow(at("2027-01-20"))).toEqual([]);
    expect(spanEnd(veil.spans[0]!) - spanStart(veil.spans[0]!)).toBe(19 * DAY);
  });

  it("builds the basket from Blizzard's items and what the event-only reagents make", () => {
    const book = parseRecipes(JSON.parse(readFileSync("src/data/recipes.json", "utf8")) as RecipeFile);
    const basket = eventBasket(EVENTS.find((e) => e.id === "winter-veil")!, book);
    expect(basket.slice(0, 12)).toEqual(EVENTS[0]!.items);
    expect(basket).toContain(17716); // Snowmaster 9000: made with Snowballs
    expect(basket).not.toContain(5526); // Clam Chowder uses Ice Cold Milk, which is no event-only reagent
    expect(new Set(basket).size).toBe(basket.length);
  });

  it("compares before, during and after on fixture prices", () => {
    const span = { start: "2026-12-15", end: "2026-12-21", source: "" };
    const a = spanStart(span);
    const days = (f: (d: number) => number): DayPrice[] => Array.from({ length: 30 }, (_, i) => ({ time: a - 10 * DAY + i * DAY, close: f(i - 10) }));
    // Item 1: 100 before, 150 during, 110 after. Item 2: 1,000 before, 800 during, 1,000 after. Item 3: no prices before.
    const series = new Map([
      [1, days((d) => (d < 0 ? 100 : d < 7 ? 150 : 110))],
      [2, days((d) => (d < 0 ? 1_000 : d < 7 ? 800 : 1_000))],
      [3, days((d) => (d < 0 ? 0 : 50))],
    ]);
    const mid = compareEvent(span, series, a + 4 * DAY + 3_600); // day 5 of the event: 4 full days so far
    expect(mid.items[0]).toMatchObject({ before: 100, during: 150, after: null, duringPct: 50, afterPct: null, afterDuringPct: null });
    expect(mid.duringItems).toBe(2);
    expect(mid.duringPct).toBeCloseTo((Math.sqrt(1.5 * 0.8) - 1) * 100, 6);
    expect(mid.complete).toBe(false);
    const end = compareEvent(span, series, a + 14 * DAY + 3_600);
    expect(end.items.map((i) => [i.item, i.afterPct])).toEqual([[1, expect.closeTo(10, 6)], [2, 0], [3, null]]);
    expect(end.afterPct).toBeCloseTo((Math.sqrt(1.1) - 1) * 100, 6);
    expect(end.complete).toBe(true);
    // Item 3 first listed with the event: only after vs during (50 then 50).
    expect(end.items[2]).toMatchObject({ before: null, during: 50, after: 50, afterDuringPct: 0 });
    expect(end.afterDuringItems).toBe(3);
    // Too few days: nothing is said.
    const early = compareEvent(span, series, a + DAY + 3_600);
    expect(early.duringPct).toBeNull();
  });

  it("an event with no spans never shows", () => {
    const hook: GameEvent = { id: "x", name: { en: "X", fr: "X" }, spans: [], items: [1], reagents: [] };
    expect(eventsNow(at("2026-12-23"), [hook])).toEqual([]);
  });
});
