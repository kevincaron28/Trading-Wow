/**
 * The website as an installable app (7 Dec 2026, owner decision: iPhone is web only for now, no App Store fee until
 * there is demand). Registers public/sw.js on the website, and decides when to show the "Add to Home Screen" tip on
 * an iPhone or iPad that opened GoldCandle in Safari. Nothing here runs inside the Android app.
 */
import { Capacitor } from "@capacitor/core";

const TIP_KEY = "goldcandle.installTip";

/** The service worker: offline start and "install" on the website only (never in the Android app or `vite dev`). */
export function registerWebApp(): void {
  if (Capacitor.isNativePlatform() || !import.meta.env.PROD || typeof navigator === "undefined" || !("serviceWorker" in navigator)) return;
  window.addEventListener("load", () => {
    navigator.serviceWorker.register("./sw.js").catch(() => {
      // The site still works without it.
    });
  });
}

/** An iPhone, iPad or iPod in a browser tab (not already opened from the home screen). */
export function isIosBrowser(ua: string, standalone: boolean | undefined, touchPoints = 0, platform = ""): boolean {
  if (standalone) return false;
  // iPadOS 13+ reports itself as a Mac; a Mac with a touch screen is an iPad.
  const ios = /iPhone|iPad|iPod/.test(ua) || (platform === "MacIntel" && touchPoints > 1);
  return ios;
}

/** Show the tip: an iOS browser tab, not dismissed before. */
export function showInstallTip(): boolean {
  if (Capacitor.isNativePlatform() || typeof navigator === "undefined") return false;
  try {
    if (localStorage.getItem(TIP_KEY)) return false;
  } catch {
    return false;
  }
  const standalone = (navigator as Navigator & { standalone?: boolean }).standalone || window.matchMedia?.("(display-mode: standalone)").matches;
  return isIosBrowser(navigator.userAgent, standalone, navigator.maxTouchPoints, navigator.platform);
}

export function dismissInstallTip(): void {
  try {
    localStorage.setItem(TIP_KEY, String(Date.now()));
  } catch {
    // Private browsing: the tip shows again next time.
  }
}
