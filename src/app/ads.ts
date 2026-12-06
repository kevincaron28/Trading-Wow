/**
 * One AdMob banner above the tab bar, in the Android app only: never on Settings (and so never on the privacy, help or
 * feedback pages), the welcome tour, the search screen, a bottom sheet, or while typing. The website build contains no
 * ad code at all (__ADS__ is false there); the native side is src/app/adsNative.ts.
 * Someone who bought "Remove ads" (removeAds.ts) gets no banner, no consent question and no ads SDK.
 */
import { Capacitor } from "@capacitor/core";
import type { Tab } from "./store";

export const BANNER_TABS: readonly Tab[] = ["overview", "watchlist", "chart", "explore", "alerts"];

/** What covers the screen: the welcome tour, search, a full page or a bottom sheet. */
export const COVERS = ".overlay, .sheet-backdrop";

export interface ScreenNow {
  tab: Tab;
  onboarded: boolean;
  covered: boolean;
  typing: boolean;
  /** "Remove ads" was bought. */
  removed: boolean;
}

export function bannerWanted(screen: ScreenNow): boolean {
  return !screen.removed && screen.onboarded && !screen.covered && !screen.typing && BANNER_TABS.includes(screen.tab);
}

/** Non-personalized ads until the person has answered Google's consent form, which the ads SDK then follows. */
export function nonPersonalized(consentStatus: string): boolean {
  return consentStatus !== "OBTAINED";
}

/** Wait after a failed ad before asking again: 1 minute, doubling, at most 10 minutes. */
export function retryDelay(failures: number): number {
  return Math.min(60_000 * 2 ** Math.max(0, failures - 1), 600_000);
}

// "Ad privacy choices" in Settings: only where Google's consent rules ask for a way to change the answer.
let privacyForm: (() => void) | null = null;
const listeners = new Set<() => void>();

export function setAdPrivacyForm(open: (() => void) | null): void {
  privacyForm = open;
  listeners.forEach((fn) => fn());
}

export function adPrivacyForm(): (() => void) | null {
  return privacyForm;
}

export function onAdPrivacyForm(fn: () => void): () => void {
  listeners.add(fn);
  return () => listeners.delete(fn);
}

let started = false;

/** Call once the welcome tour is done. Asks for consent, then shows the banner where bannerWanted() says so. */
export function startAds(): void {
  // __ADS__ first: the website build drops the import, and with it the whole ads plugin.
  if (__ADS__ && Capacitor.isNativePlatform() && !started) {
    started = true;
    void import("./adsNative").then((ads) => ads.runBanner()).catch(() => {});
  }
}
