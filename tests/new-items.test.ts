import { describe, expect, it } from "vitest";
import { DAY, HOUR, NEW_DAYS, firstSeen, newRow, type ItemHistory } from "../collector/store";

// New on the auction house (media/ROADMAP.md F5): new/{house}.json lists items first seen in the last week.
describe("new on the auction house (collector)", () => {
  const now = 1_800_000_000;
  const h = (hoursAgo: number, market: number) => [Math.floor((now - hoursAgo * HOUR) / HOUR), market - 10, market, 5, 2] as ItemHistory["h"][number];

  it("takes the first hour, or the first day's open when the hourly rows were compacted", () => {
    expect(firstSeen({ h: [h(30, 5000), h(1, 7000)], d: [] })).toEqual([Math.floor((now - 30 * HOUR) / HOUR), 5000]);
    const day = Math.floor((now - 40 * DAY) / DAY);
    expect(firstSeen({ h: [h(30, 5000)], d: [[day, 900, 1000, 800, 950, 4, 850]] })).toEqual([day * 24, 900]);
    expect(firstSeen({ h: [], d: [] })).toBeNull();
  });

  it("lists items first seen this week and listed in the last day", () => {
    expect(newRow({ h: [h(48, 5000), h(2, 7000)], d: [] }, now)).toEqual([Math.floor((now - 48 * HOUR) / HOUR), 5000]);
    expect(newRow({ h: [h(NEW_DAYS * 24 + 2, 5000), h(2, 7000)], d: [] }, now)).toBeNull();   // older than a week
    expect(newRow({ h: [h(60, 5000), h(30, 7000)], d: [] }, now)).toBeNull();                 // not listed today
  });
});
