import { readFileSync } from "node:fs";
import { describe, expect, it } from "vitest";
import { LANGS } from "../src/lib/i18n";
import { BUILT_IN_WATCHLISTS } from "../src/data/watchlists";

const listing = JSON.parse(readFileSync("docs/play/listing-translations.json", "utf8")) as Record<string, { title: string; short: string; full: string }>;
const entries = Object.entries(listing);

describe("Google Play listing texts", () => {
  it("has one text per app language, within Play's limits", () => {
    expect(entries.map(([play]) => play.slice(0, 2)).sort()).toEqual([...LANGS].sort());
    for (const [play, x] of entries) {
      expect(x.title.length, play).toBeLessThanOrEqual(30);
      expect(x.short.length, play).toBeLessThanOrEqual(80);
      expect(x.full.length, play).toBeLessThanOrEqual(4000);
    }
  });

  it("says what the app has today", () => {
    // Fourteen ready-made watchlists: change every text when this number changes.
    expect(BUILT_IN_WATCHLISTS.length).toBe(14);
    expect(LANGS.length).toBe(9);
    for (const [play, { full }] of entries) {
      expect(full.split("\n").filter((l) => l.startsWith("■")).length, play).toBe(10);
      expect(full, play).toContain("Blizzard Entertainment");
      // The app is not in beta (Kevin, 20 Dec 2026), and the Remove ads purchase is not live yet.
      expect(full, play).not.toMatch(/b[eê]ta\b|бета|베타|測試版/i);
      expect(full, play).not.toMatch(/Remove ads|Retirer les publicités/);
    }
  });
});
