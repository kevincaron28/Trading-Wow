import { describe, expect, it } from "vitest";
import { summarizeVariants, variantFields, variantKey, type RawAuction } from "../collector/store";
import { variantCode, variantViews } from "../src/lib/variants";

const a = (id: number, buyout: number, item: Partial<RawAuction["item"]> = {}, quantity = 1): RawAuction => ({ item: { id, ...item }, buyout, quantity });

describe("gear variants", () => {
  it("keys a variant by rand, else by sorted bonus lists, never by modifiers", () => {
    expect(variantKey({ id: 1, rand: -40, seed: 5 })).toBe("r-40");
    expect(variantKey({ id: 1, bonus_lists: [6654, 1704] })).toBe("b1704.6654");
    expect(variantKey({ id: 1, rand: 0, modifiers: [{ type: 9, value: 60 }] })).toBeNull();
    expect(variantKey(undefined)).toBeNull();
  });

  it("counts the fields that can name a variant", () => {
    expect(variantFields([a(1, 1, { rand: 5, seed: 1 }), a(2, 1, { bonus_lists: [1] }), a(3, 1, { modifiers: [{ type: 9, value: 60 }] }), a(4, 1)]))
      .toEqual({ rand: 1, bonus: 1, modifiers: 1, seed: 1 });
  });

  it("keeps items listed with two or more variants, cheapest first", () => {
    const out = summarizeVariants([
      a(10, 50_000, { rand: 5 }), a(10, 40_000, { rand: 5 }), a(10, 900_000, { rand: -12 }), a(10, 0, { rand: 7 }),
      a(11, 100, { rand: 5 }), a(11, 200, { rand: 5 }), // one variant only: left out
      a(12, 300), a(12, 400), // no variant: left out
      { item: { id: 13, rand: 1 }, unit_price: 10, quantity: 4 }, { item: { id: 13, rand: 2 }, unit_price: 5, quantity: 1 },
    ]);
    expect(out).toEqual({ "10": [["r5", 40_000, 2, 2], ["r-12", 900_000, 1, 1]], "13": [["r2", 5, 1, 1], ["r1", 10, 4, 1]] });
  });

  it("numbers variants by key so a suffix keeps its number, and hides a stale file", () => {
    expect(variantCode("r-40")).toBe("-40");
    expect(variantCode("b1704.6654")).toBe("1704+6654");
    const views = variantViews([["r5", 40_000, 2, 2], ["r-12", 900_000, 1, 1]], 1_000, 1_000);
    expect(views.map((v) => [v.code, v.label, v.cheapest])).toEqual([["5", 2, true], ["-12", 1, false]]);
    expect(variantViews([["r5", 1, 1, 1], ["r6", 2, 1, 1]], 0, 4 * 3600)).toEqual([]);
    expect(variantViews([["r5", 1, 1, 1]], 0, 0)).toEqual([]);
    expect(variantViews(undefined, 0, 0)).toEqual([]);
  });
});
