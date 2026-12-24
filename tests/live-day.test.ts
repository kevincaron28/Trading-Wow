import { describe, expect, it } from "vitest";
import { liveEnd } from "../collector/live-day.ts";

describe("the last 24 hours for the evening shows (collector/live-day.ts)", () => {
  const now = 499_500.75; // 45 minutes past the hour
  it("ends at the newest snapshot", () => expect(liveEnd(499_500, 499_500, now)).toBe(499_500));
  it("waits for the indexes: the hour both have", () => expect(liveEnd(499_500, 499_499, now)).toBe(499_499));
  it("refuses prices more than 3 hours old, none at all, and an hour that isn't here yet", () => {
    expect(liveEnd(499_497, 499_500, now)).toBeNull();
    expect(liveEnd(499_500, 0, now)).toBeNull();
    expect(liveEnd(499_502, 499_502, now)).toBeNull();
  });
});
