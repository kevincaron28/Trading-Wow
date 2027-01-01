import { readFileSync } from "node:fs";
import { describe, expect, it } from "vitest";
import { BANNER_TABS, bannerWanted, nonPersonalized, retryDelay, startAds } from "../src/app/ads";
import { HELP } from "../src/data/help";
import { policyBlocks } from "../src/lib/policy";

const read = (path: string) => readFileSync(new URL(`../${path}`, import.meta.url), "utf8").replace(/\r\n/g, "\n");
const screen = { tab: "overview" as const, onboarded: true, covered: false, typing: false, removed: false };

describe("where the ad banner shows", () => {
  it("is on the main screens and the episode list, never on Settings", () => {
    expect(BANNER_TABS).toEqual(["overview", "watchlist", "chart", "explore", "shows", "alerts"]);
    for (const tab of BANNER_TABS) expect(bannerWanted({ ...screen, tab })).toBe(true);
    expect(bannerWanted({ ...screen, tab: "menu" })).toBe(false);
  });

  it("is off during the welcome tour, under a page, search or sheet, and while typing", () => {
    expect(bannerWanted({ ...screen, onboarded: false })).toBe(false);
    expect(bannerWanted({ ...screen, covered: true })).toBe(false);
    expect(bannerWanted({ ...screen, typing: true })).toBe(false);
  });

  it("is off on the Shows tab while an episode plays", () => {
    expect(bannerWanted({ ...screen, tab: "shows" })).toBe(true);
    expect(bannerWanted({ ...screen, tab: "shows", playing: true })).toBe(false);
    expect(read("src/app/adsNative.ts")).toContain('playing: s.tab === "shows" && !!s.showVideo,');
  });

  it("does nothing outside the Android app's bundle", () => {
    expect(__ADS__).toBe(false);
    expect(() => startAds()).not.toThrow();
  });
});

describe("consent and retries", () => {
  it("asks for non-personalised ads until the consent form was answered", () => {
    for (const status of ["UNKNOWN", "NOT_REQUIRED", "REQUIRED"]) expect(nonPersonalized(status)).toBe(true);
    expect(nonPersonalized("OBTAINED")).toBe(false);
  });

  it("waits longer after each failed ad, from 30 seconds to at most two minutes", () => {
    expect([1, 2, 3, 4, 5, 6].map(retryDelay)).toEqual([30_000, 60_000, 120_000, 120_000, 120_000, 120_000]);
  });

  it("asks for consent before starting the ads SDK, with content rated Teen at most", () => {
    const code = read("src/app/adsNative.ts");
    expect(code.indexOf("AdMob.requestConsentInfo()")).toBeGreaterThan(0);
    expect(code.indexOf("AdMob.requestConsentInfo()")).toBeLessThan(code.indexOf("AdMob.initialize("));
    expect(code).toContain("if (info.canRequestAds)");
    expect(code).toContain("MaxAdContentRating.Teen");
  });

  it("asks for the full-width adaptive banner and keeps only the 12 px gaps around it (owner, 23 Dec 2026)", () => {
    const code = read("src/app/adsNative.ts");
    expect(code).toContain("adSize: BannerAdSize.ADAPTIVE_BANNER,");
    expect(code).not.toContain("adSize: BannerAdSize.BANNER,");
    expect(code).toContain("const GAP = 12;");
    expect(code).toContain("height + 2 * GAP");
    expect(read("src/styles.css")).toContain(".ad-slot { flex: none; height: var(--ad-h, 0px); }");
  });
});

describe("ad IDs in the Android build", () => {
  const gradle = read("android/app/build.gradle");
  const part = (from: string, to: string) => gradle.slice(gradle.indexOf(from), gradle.indexOf(to));

  it("uses Google's sample IDs in debug builds", () => {
    const debug = part("        debug {", "        release {\n            manifestPlaceholders");
    expect(debug).toContain("ca-app-pub-3940256099942544~3347511713");
    expect(debug).toContain("ca-app-pub-3940256099942544/9214589741");
    expect(debug).not.toContain("6948243189424271");
  });

  it("uses GoldCandle's own only in release builds", () => {
    expect(gradle.match(/ca-app-pub-6948243189424271~9066489032/g)).toHaveLength(1);
    expect(gradle.match(/ca-app-pub-6948243189424271\/7834344594/g)).toHaveLength(1);
    expect(read("android/app/src/main/AndroidManifest.xml")).toContain('android:value="${admobAppId}"');
    expect(read("src/app/adsNative.ts")).not.toContain("ca-app-pub-");
  });

  it("ships the app bundle, with the ad code, in releases", () => {
    expect(read(".github/workflows/android.yml")).toContain("npm run build:app");
    expect(JSON.parse(read("package.json")).scripts["build:app"]).toContain("--mode app");
  });
});

describe("what the app says about ads", () => {
  it("names AdMob in both languages of the policy and no longer claims there are none", () => {
    for (const lang of ["en", "fr"] as const) {
      const text = JSON.stringify(policyBlocks(lang));
      expect(text).toContain("Google AdMob");
      expect(text).not.toMatch(/no advertising and no tracking|ni publicité, ni pistage/);
      const help = JSON.stringify(HELP[lang]);
      expect(help).toContain("Google AdMob");
      expect(help).not.toMatch(/no advertising|aucune publicité/i);
    }
  });

  it("keeps the store descriptions free of a no-ads claim", () => {
    // The texts moved from docs/PLAY_STORE.md to one file with every language (1 January 2027).
    const descriptions = Object.values(JSON.parse(read("docs/play/listing-translations.json")) as Record<string, { full: string }>).map((x) => x.full);
    expect(descriptions).toHaveLength(9);
    for (const text of descriptions) expect(text).not.toMatch(/no ads|no tracking|aucune publicité|aucun pistage/i);
  });
});
