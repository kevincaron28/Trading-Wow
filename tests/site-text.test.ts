import { describe, expect, it, vi } from "vitest";
import { namesFor, siteText } from "../collector/site-text";
import type { RecapFile } from "../src/lib/weekly";

const END = Date.UTC(2026, 11, 14, 13) / 1000;
const recap: RecapFile = {
  v: 1, house: 113, kind: "weekly", key: "2026-12-14", start: END - 7 * 86_400, end: END, ownSince: END - 30 * 86_400,
  indexes: [["gl100", 37.98, 30.3, -20.22], ["herbs", 47.15, 47.41, 0.55]],
  risers: [[4407, 3_043, 8_574, 181.76, 313]],
  fallers: [[20750, 6_876, 2_321, -66.24, 463]],
  highs: [], lows: [], flips: null, crafts: null, traded: null, raid: null,
};
const input = {
  recap,
  items: { 4407: ["Accurate Scope", "Lunette précise"], 20750: ["Wizard Oil", "Huile de sorcier"] } as Record<string, [string, string]>,
  indexNames: { gl100: { en: "GoldCandle 100", fr: "GoldCandle 100" }, herbs: { en: "Herbs", fr: "Herbes" } },
  house: { realm: "pvp", faction: "horde" },
  changes: [],
};

describe("website recap text", () => {
  it("names items, indexes and the house in the page's language", () => {
    const fr = namesFor(input, 113, "fr");
    expect(fr.item(4407)).toBe("Lunette précise");
    expect(fr.index("herbs")).toBe("Herbes");
    expect(fr.house).toBe("JcJ Horde");
    expect(namesFor(input, 113, "en").item(20750)).toBe("Wizard Oil");
    expect(fr.item(1)).toBe("#1");
  });

  it("falls back to the template in both languages without a model", async () => {
    const text = await siteText(input, 113, null);
    expect(text).toMatchObject({ v: 1, house: 113, kind: "weekly", key: "2026-12-14" });
    expect(text.en.source).toBe("template");
    expect(text.en.text).toContain("GoldCandle 100");
    expect(text.fr.text).toContain("Lunette précise");
  });

  it("keeps the template when the model is down, without a second call", async () => {
    const fetch = vi.fn(async () => new Response("down", { status: 400 }));
    const text = await siteText(input, 113, { baseUrl: "https://model.example", model: "m", apiKey: "k", timeoutMs: 1000 }, { fetch: fetch as unknown as typeof globalThis.fetch });
    expect(text.en.source).toBe("template");
    expect(text.fr.source).toBe("template");
    expect(fetch).toHaveBeenCalledTimes(2);
  });
});
