import { describe, expect, it } from "vitest";
import { earlyEnd, notReady } from "../collector/weekly-early.ts";

const H = 3_600;

describe("the week made for the Tuesday maintenance (collector/weekly-early.ts)", () => {
  it("ends on the reset day at 6 AM in Toronto, winter and summer", () => {
    expect(earlyEnd("2026-12-29")).toBe(Date.UTC(2026, 11, 29, 11) / 1000);
    expect(earlyEnd("2027-06-01")).toBe(Date.UTC(2027, 5, 1, 10) / 1000);
  });

  it("refuses a day that is not a reset day, and anything that is not a day", () => {
    expect(() => earlyEnd("2026-12-30")).toThrow(/not a reset day/);
    expect(() => earlyEnd("../x")).toThrow(/bad key/);
  });

  it("waits for the closing hour's snapshot and indexes, then takes prices up to 3 hours older", () => {
    const end = earlyEnd("2026-12-29") / H;
    expect(notReady(end, end, end, end + 0.7)).toBe("");
    expect(notReady(end, end, end - 1, end + 0.7)).toMatch(/1 h before/);
    expect(notReady(end, end - 1, end - 1, end + 0.9)).toMatch(/1 h before/);
    expect(notReady(end, end - 3, end - 1, end + 1.1)).toBe("");
    expect(notReady(end, end - 4, end - 4, end + 5)).toMatch(/4 h before/);
  });
});
