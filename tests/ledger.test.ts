import { describe, expect, it, vi } from "vitest";
import { fetchLedger, ledgerKeyFrom, ledgerTotals, sortLedgerItems, type Ledger } from "../src/lib/ledger";
import { linkState } from "../src/app/store";

const KEY = "abcdefghijklmnopqrstuvwx";
const ledger: Ledger = {
  v: 1, at: 1_796_000_000, days: 90, characters: ["Lebowski - PvP"],
  items: [
    { i: 1, bq: 10, bc: 1_000, sq: 10, sn: 1_900, profit: 900, cost: 100, last: 5 },
    { i: 2, bq: 5, bc: 500, sq: 0, sn: 0, profit: -500, last: 9 },
    { i: 3, bq: 1, bc: 100, sq: 1, sn: 90, profit: -10, last: 1 },
  ],
  recent: [],
  gold: [[20_000, 1_000_000], [20_010, 1_200_000], [20_040, 1_500_000]],
};

describe("My trading", () => {
  it("reads the key from a link or a bare key", () => {
    expect(ledgerKeyFrom(`https://kcaron.top/goldcandle/app/?ledger=${KEY}`)).toBe(KEY);
    expect(ledgerKeyFrom(` ${KEY} `)).toBe(KEY);
    expect(ledgerKeyFrom("https://kcaron.top/goldcandle/app/?ledger=short")).toBeNull();
    expect(ledgerKeyFrom("hello")).toBeNull();
  });

  it("opens the page from a ?ledger= link", () => {
    expect(linkState(`?ledger=${KEY}`)).toMatchObject({ ledgerKey: KEY, ledgerOpen: true, tab: "menu", onboarded: true });
    expect(linkState("?ledger=bad")).toBeNull();
  });

  it("sums the headline numbers", () => {
    expect(ledgerTotals(ledger)).toEqual({ profit: 390, spent: 1_600, earned: 1_990, flips: 1, goldNow: 1_500_000, goldChange: 300_000 });
    expect(ledgerTotals({ ...ledger, gold: [] }).goldNow).toBeNull();
  });

  it("sorts best, worst and recent", () => {
    expect(sortLedgerItems(ledger.items, "profit").map((r) => r.i)).toEqual([1, 3, 2]);
    expect(sortLedgerItems(ledger.items, "loss").map((r) => r.i)).toEqual([2, 3, 1]);
    expect(sortLedgerItems(ledger.items, "recent").map((r) => r.i)).toEqual([2, 1, 3]);
  });

  it("tells a known, an empty and an unknown key apart", async () => {
    const reply = (status: number, body: unknown) => vi.fn(async () => new Response(JSON.stringify(body), { status })) as unknown as typeof fetch;
    expect(await fetchLedger(KEY, reply(200, ledger))).toEqual({ kind: "ledger", ledger });
    expect(await fetchLedger(KEY, reply(200, { empty: true }))).toEqual({ kind: "empty" });
    expect(await fetchLedger(KEY, reply(404, { error: "Not found" }))).toEqual({ kind: "unknown" });
    await expect(fetchLedger(KEY, reply(502, {}))).rejects.toThrow("HTTP 502");
    const f = reply(200, ledger);
    await fetchLedger(KEY, f);
    expect((f as unknown as { mock: { calls: unknown[][] } }).mock.calls[0]![0]).toBe(`https://guilded.kcaron.top/api/v1/goldcandle/ledger?key=${KEY}`);
  });
});
