import { describe, expect, it } from "vitest";
import { RAIDS, basketGear, basketItems, basketPrice, cheapestHour, type HourPrice } from "../src/lib/raids";
import { RAID_TABLES } from "../src/data/raids";
import { toQuote } from "../src/lib/quotes";
import { lastWeeklyReset } from "../collector/regions";
import { fireGear, fireProtection } from "../collector/build-raids";
import { BUILT_IN_WATCHLISTS } from "../src/data/watchlists";

const q = (id: number, price: number, auctions = 5) => toQuote(id, [price, price, 20, auctions, 0, price, 3]);
const RAID = BUILT_IN_WATCHLISTS.find((w) => w.id === "raid")!.items;

describe("raid baskets", () => {
  it("finds fire protection and fire resistance gear in the game's own tooltips", () => {
    const tips = {
      "13457": { en: [["Use: Absorbs 1,950 to 3,250 fire damage.  Lasts 2 min. (2 Min Cooldown)", "g"]] },
      "4376": { en: [["Use: Absorbs 500 Fire damage. Lasts 1 min. (15 Min Cooldown)", "g"]] },
      "18641": { en: [["Use: Inflicts 340 to 460 Fire damage in a 5 yard radius. (1 Min Cooldown)", "g"]] }, // deals fire: not protection
      "12410": { en: [["Plate"], ["+10 Fire Resistance"]] },
      "12406": { en: [["Plate"], ["+6 Fire Resistance"]] }, // under the minimum
      "16866": { en: [["Plate"], ["+10 Fire Resistance"]] }, // a weapon class: not armour
    } as Record<string, { en: [string, string?][] }>;
    const cat = { "13457": ["", "", 1, 0, 1, ""], "4376": ["", "", 1, 0, 14, ""], "18641": ["", "", 1, 0, 0, ""], "12410": ["", "", 2, 4, 4, ""], "12406": ["", "", 2, 4, 4, ""], "16866": ["", "", 2, 2, 4, ""] } as Record<string, [string, string, number, number, number, string]>;
    expect(fireProtection(tips, cat)).toEqual([4376, 13457]);
    expect(fireGear(tips, cat)).toEqual([[12410, 10]]);
  });

  it("builds one basket per raid: Onyxia's adds fire protection and gear, the others are the raid list", () => {
    expect(RAIDS.map((r) => [r.name, r.players])).toEqual([["Barrow Deeps", 10], ["Hyjal Summit", 20], ["Onyxia's Lair", 40]]);
    const [bd, hs, ony] = RAIDS.map((r) => basketItems(r, RAID));
    expect(bd).toEqual(RAID);
    expect(hs).toEqual(RAID);
    expect(ony).toEqual([...RAID, ...RAID_TABLES.fireProtection.filter((id) => !RAID.includes(id))]);
    expect(ony).toContain(6049); // Fire Protection Potion, from the tooltips
    expect(basketGear(RAIDS[0]!)).toEqual([]);
    expect(basketGear(RAIDS[2]!).length).toBeGreaterThan(10);
    expect(new Set(ony!).size).toBe(ony!.length);
  });

  it("prices one of each listed item", () => {
    const quotes = new Map([[1, q(1, 100)], [2, q(2, 250)], [3, q(3, 999, 0)]]);
    expect(basketPrice([1, 2, 3, 4], quotes, "market")).toEqual({ total: 350, priced: 2, missing: 2 });
  });

  it("finds the cheapest hour of the raid week from hourly prices, against each item's weekly median", () => {
    const now = Date.UTC(2026, 11, 23, 12) / 1000; // Wed 23 Dec, after the Tue 22 Dec reset
    const reset = lastWeeklyReset(now);
    expect(new Date(reset * 1000).toISOString()).toBe("2026-12-22T15:00:00.000Z");
    const start = reset - 2 * 7 * 86_400; // two full weeks
    const series = new Map<number, HourPrice[]>();
    for (let id = 1; id <= 6; id++) {
      const pts: HourPrice[] = [];
      for (let h = 0; h < 2 * 168 + 20; h++) {
        const off = h % 168;
        // A 10 g and a 1 g item count alike; every item is 20% cheaper 130 hours after reset (Sunday night).
        pts.push({ time: start + h * 3_600, price: (id % 2 ? 100_000 : 10_000) * (off === 130 ? 0.8 : 1) });
      }
      series.set(id, pts);
    }
    const c = cheapestHour(series, now)!;
    expect(c.offset).toBe(130);
    expect(c.weeks).toBe(2);
    expect(c.pct).toBeCloseTo(-20, 5);
    expect(c.next).toBe(reset + 130 * 3_600);
    // Too few items priced, or no full week: no answer.
    expect(cheapestHour(new Map([...series].slice(0, 4)), now)).toBeNull();
    expect(cheapestHour(new Map([[1, series.get(1)!.slice(-50)]]), now)).toBeNull();
    expect(cheapestHour(new Map(), now)).toBeNull();
  });
});
