/**
 * "Remove ads": a one-time Google Play purchase (Kevin's decision, 4 December 2026: no close button on ads, supporters
 * turn them off instead). Goblin Ledger has no accounts, so Google Play is the record: the app asks Play at every start
 * whether this Google account owns the product, and keeps the answer on the phone so an offline start shows no ad.
 *
 * Nothing shows until Play actually offers the product (it has to exist and be active in Play Console), so the website,
 * a build without Play Billing and an app released before the product is created look exactly as before.
 * The store side is src/app/billingNative.ts, loaded only by the Android app's bundle.
 */
import { Capacitor } from "@capacitor/core";

/** One-time (non-consumable) in-app product, created by the owner in Play Console (docs/play/ads-release.md). */
export const REMOVE_ADS_PRODUCT = "remove_ads";
const SAVED = "goldline.noads";

export interface StorePurchase {
  productIdentifier: string;
  /** Google Play: "1" is paid, "2" is pending (for example a cash payment not made yet). */
  purchaseState?: string;
}

export function ownsRemoveAds(purchases: readonly StorePurchase[]): boolean {
  return purchases.some((p) => p.productIdentifier === REMOVE_ADS_PRODUCT && (p.purchaseState ?? "1") === "1");
}

/** What the app needs from Google Play. */
export interface BillingStore {
  /** The product's local price, or null when Play does not offer it. */
  price(): Promise<string | null>;
  purchases(): Promise<StorePurchase[]>;
  buy(): Promise<void>;
  restore(): Promise<void>;
}

export interface RemoveAdsState {
  owned: boolean;
  /** Null until Play offers the product. */
  price: string | null;
  busy: boolean;
  note: "none" | "thanks" | "failed" | "nothingToRestore";
}

interface Memory {
  getItem(key: string): string | null;
  setItem(key: string, value: string): void;
  removeItem(key: string): void;
}

function memory(): Memory | null {
  try {
    return typeof localStorage === "undefined" ? null : localStorage;
  } catch {
    return null;
  }
}

function saved(): boolean {
  try {
    return memory()?.getItem(SAVED) === "1";
  } catch {
    return false;
  }
}

let state: RemoveAdsState = { owned: saved(), price: null, busy: false, note: "none" };
let store: BillingStore | null = null;
const listeners = new Set<() => void>();

function update(patch: Partial<RemoveAdsState>): void {
  state = { ...state, ...patch };
  listeners.forEach((fn) => fn());
}

export function removeAdsState(): RemoveAdsState {
  return state;
}

export function onRemoveAds(fn: () => void): () => void {
  listeners.add(fn);
  return () => listeners.delete(fn);
}

export function adsRemoved(): boolean {
  return state.owned;
}

function setOwned(owned: boolean): void {
  try {
    if (owned) memory()?.setItem(SAVED, "1");
    else memory()?.removeItem(SAVED);
  } catch {
    // Not remembered: the next start asks Play again.
  }
  if (owned !== state.owned) update({ owned });
}

/** Ask Play what is owned and what it offers. A failed question (offline) changes nothing. */
export async function refreshRemoveAds(from: BillingStore | null = store): Promise<void> {
  if (!from) return;
  store = from;
  try {
    // Play's answer is the truth, so a refunded purchase brings the banner back.
    setOwned(ownsRemoveAds(await from.purchases()));
  } catch {
    // Keep what was saved.
  }
  if (state.owned) return;
  try {
    update({ price: await from.price() });
  } catch {
    // No offer to show.
  }
}

export async function buyRemoveAds(): Promise<void> {
  if (!store || state.busy) return;
  update({ busy: true, note: "none" });
  try {
    await store.buy();
    await refreshRemoveAds();
    update({ note: state.owned ? "thanks" : "failed" });
  } catch {
    // Cancelled, pending or refused. "Already owned" also lands here, so ask Play before saying it failed.
    await refreshRemoveAds();
    update({ note: state.owned ? "thanks" : "failed" });
  } finally {
    update({ busy: false });
  }
}

export async function restoreRemoveAds(): Promise<void> {
  if (!store || state.busy) return;
  update({ busy: true, note: "none" });
  try {
    await store.restore();
    await refreshRemoveAds();
    update({ note: state.owned ? "thanks" : "nothingToRestore" });
  } catch {
    update({ note: "failed" });
  } finally {
    update({ busy: false });
  }
}

let started: Promise<void> | null = null;

/** Once per start, in the Android app only. The website build drops the billing plugin (__ADS__ is false there). */
export function startBilling(): Promise<void> {
  if (!__ADS__ || !Capacitor.isNativePlatform()) return Promise.resolve();
  started ??= import("./billingNative").then((m) => refreshRemoveAds(m.playStore)).catch(() => {});
  return started;
}

/** For tests. */
export function resetRemoveAds(): void {
  store = null;
  started = null;
  state = { owned: saved(), price: null, busy: false, note: "none" };
}
