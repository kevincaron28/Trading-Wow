import { readFileSync } from "node:fs";
import { afterEach, describe, expect, it } from "vitest";
import {
  AD_BREAK_MS, adBreakActive, adBreakState, breakOn, resetAdBreak, setAdBreakWatcher, startAdBreak, watchForAdBreak,
} from "../src/app/adBreak";
import { MESSAGES } from "../src/lib/i18n";

const read = (path: string) => readFileSync(new URL(`../${path}`, import.meta.url), "utf8").replace(/\r\n/g, "\n");

afterEach(() => resetAdBreak());

describe("no ads for 24 hours", () => {
  it("lasts 24 hours from the watched video, and a far-off saved end does not count", () => {
    const now = 1_800_000_000_000;
    expect(breakOn(now + AD_BREAK_MS, now)).toBe(true);
    expect(breakOn(now + AD_BREAK_MS, now + AD_BREAK_MS)).toBe(false);
    expect(breakOn(now + 3 * AD_BREAK_MS, now)).toBe(false);
    expect(breakOn(0, now)).toBe(false);
  });

  it("is hidden until the ads code offers a video", () => {
    expect(adBreakState().available).toBe(false);
    setAdBreakWatcher(async () => true);
    expect(adBreakState().available).toBe(true);
    setAdBreakWatcher(null);
    expect(adBreakState().available).toBe(false);
  });

  it("starts only when the video was watched to the end", async () => {
    setAdBreakWatcher(async () => false);
    await watchForAdBreak();
    expect(adBreakActive()).toBe(false);
    expect(adBreakState().note).toBe("skipped");

    setAdBreakWatcher(async () => { throw new Error("no fill"); });
    await watchForAdBreak();
    expect(adBreakActive()).toBe(false);
    expect(adBreakState().note).toBe("unavailable");

    setAdBreakWatcher(async () => true);
    await watchForAdBreak();
    expect(adBreakActive()).toBe(true);
    expect(adBreakState()).toMatchObject({ busy: false, note: "none" });
  });

  it("ends by itself", () => {
    const start = Date.now() - AD_BREAK_MS - 1;
    startAdBreak(start);
    expect(adBreakActive()).toBe(false);
  });

  it("hides the banner like Remove ads, and is offered only in Settings with nothing pushed at people", () => {
    const native = read("src/app/adsNative.ts");
    expect(native).toContain("removed: adsRemoved() || adBreakActive(),");
    expect(native).toContain("RewardAdPluginEvents.Rewarded");
    expect(native).toContain("npa: nonPersonalized(consent.status)");
    expect(native).not.toContain("ca-app-pub-");
    // Only the Settings section calls the video: no prompt, pop-up or interstitial anywhere else.
    expect(read("src/ui/RemoveAdsSection.tsx")).toContain("watchForAdBreak()");
    expect(read("src/ui/App.tsx")).not.toContain("watchForAdBreak");
    expect(native).not.toContain("showInterstitial");
  });

  it("uses Google's sample rewarded unit in debug and GoldCandle's own only in release", () => {
    const gradle = read("android/app/build.gradle");
    expect(gradle).toContain('resValue "string", "admob_rewarded_unit", "ca-app-pub-3940256099942544/5224354917"');
    expect(gradle.match(/ca-app-pub-6948243189424271\/3119694640/g)).toHaveLength(1);
    expect(gradle.indexOf("ca-app-pub-6948243189424271/3119694640")).toBeGreaterThan(gradle.indexOf("        release {\n            manifestPlaceholders"));
    expect(read("android/app/src/main/java/top/kcaron/goldline/AdConfigPlugin.java")).toContain('ret.put("rewardedUnit"');
  });

  it("is in English and French", () => {
    for (const key of ["adBreakText", "adBreakWatch", "adBreakOn", "adBreakSkipped", "adBreakUnavailable"] as const) {
      expect(MESSAGES.en[key]).toBeTruthy();
      expect(MESSAGES.fr[key]).toBeTruthy();
      expect(MESSAGES.fr[key]).not.toBe(MESSAGES.en[key]);
    }
    expect(MESSAGES.en.adBreakOn).toContain("{time}");
    expect(MESSAGES.fr.adBreakOn).toContain("{time}");
  });
});
