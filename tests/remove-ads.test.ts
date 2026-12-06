import { readFileSync } from "node:fs";
import { afterEach, describe, expect, it } from "vitest";
import { bannerWanted } from "../src/app/ads";
import {
  adsRemoved, buyRemoveAds, ownsRemoveAds, refreshRemoveAds, REMOVE_ADS_PRODUCT, removeAdsState, resetRemoveAds, restoreRemoveAds,
  startBilling, type BillingStore, type StorePurchase,
} from "../src/app/removeAds";
import { policyBlocks } from "../src/lib/policy";

const read = (path: string) => readFileSync(new URL(`../${path}`, import.meta.url), "utf8").replace(/\r\n/g, "\n");
const paid: StorePurchase = { productIdentifier: REMOVE_ADS_PRODUCT, purchaseState: "1" };

function fakeStore(over: Partial<BillingStore> & { owned?: StorePurchase[] } = {}): BillingStore & { owned: StorePurchase[] } {
  const store = {
    owned: over.owned ?? [],
    price: async () => "CA$3.99",
    purchases: async () => store.owned,
    buy: async () => { store.owned = [paid]; },
    restore: async () => {},
    ...over,
  } as BillingStore & { owned: StorePurchase[] };
  return store;
}

afterEach(async () => {
  await refreshRemoveAds(fakeStore());
  resetRemoveAds();
});

describe("who owns Remove ads", () => {
  it("is a paid purchase of the product, not a pending or another one", () => {
    expect(ownsRemoveAds([paid])).toBe(true);
    expect(ownsRemoveAds([{ ...paid, purchaseState: "2" }])).toBe(false);
    expect(ownsRemoveAds([{ productIdentifier: "other", purchaseState: "1" }])).toBe(false);
    expect(ownsRemoveAds([])).toBe(false);
  });

  it("removes the banner", () => {
    const screen = { tab: "overview" as const, onboarded: true, covered: false, typing: false };
    expect(bannerWanted({ ...screen, removed: false })).toBe(true);
    expect(bannerWanted({ ...screen, removed: true })).toBe(false);
  });
});

describe("Play's answer", () => {
  it("offers the price when not owned, and nothing when Play has no such product", async () => {
    await refreshRemoveAds(fakeStore());
    expect(removeAdsState()).toMatchObject({ owned: false, price: "CA$3.99" });
    await refreshRemoveAds(fakeStore({ price: async () => null }));
    expect(removeAdsState().price).toBeNull();
  });

  it("brings the banner back after a refund, but not just because Play is unreachable", async () => {
    await refreshRemoveAds(fakeStore({ owned: [paid] }));
    expect(adsRemoved()).toBe(true);
    await refreshRemoveAds(fakeStore({ purchases: async () => { throw new Error("offline"); } }));
    expect(adsRemoved()).toBe(true);
    await refreshRemoveAds(fakeStore());
    expect(adsRemoved()).toBe(false);
  });

  it("buying removes ads; a cancelled purchase says so and keeps them", async () => {
    await refreshRemoveAds(fakeStore({ buy: async () => { throw new Error("cancelled"); } }));
    await buyRemoveAds();
    expect(removeAdsState()).toMatchObject({ owned: false, note: "failed", busy: false });
    await refreshRemoveAds(fakeStore());
    await buyRemoveAds();
    expect(removeAdsState()).toMatchObject({ owned: true, note: "thanks", busy: false });
  });

  it("restore finds an earlier purchase or says there is none", async () => {
    await refreshRemoveAds(fakeStore());
    await restoreRemoveAds();
    expect(removeAdsState().note).toBe("nothingToRestore");
    const store = fakeStore();
    store.restore = async () => { store.owned = [paid]; };
    await refreshRemoveAds(store);
    await restoreRemoveAds();
    expect(adsRemoved()).toBe(true);
  });

  it("does nothing outside the Android app's bundle", async () => {
    await startBilling();
    expect(removeAdsState().price).toBeNull();
  });
});

describe("where it is offered", () => {
  it("is in Settings only, and Play is asked before any ad or consent question", () => {
    expect(read("src/ui/MenuScreen.tsx")).toContain("<RemoveAdsSection />");
    const native = read("src/app/adsNative.ts");
    const start = native.slice(native.indexOf("export async function runBanner"));
    expect(start.indexOf("startBilling()")).toBeGreaterThan(0);
    expect(start.indexOf("startBilling()")).toBeLessThan(start.indexOf("schedule();"));
  });

  it("is explained in both languages of the privacy policy", () => {
    expect(JSON.stringify(policyBlocks("en"))).toContain("Remove ads");
    expect(JSON.stringify(policyBlocks("fr"))).toContain("Retirer les publicités");
  });
});
