import { describe, expect, it } from "vitest";
import { LANGS, MESSAGES, detectLang, detectRegion, localeOf, t } from "../src/lib/i18n";
import { HELP } from "../src/data/help";
import { hasTerm } from "../src/lib/lang/terms";
import { AH_CATEGORIES } from "../src/lib/categories";

describe("app languages", () => {
  it("every language has every message, none empty", () => {
    // French leaves a few word-order helpers empty on purpose (e.g. "ago").
    const keys = Object.keys(MESSAGES.en).filter((k) => (MESSAGES.fr as Record<string, string>)[k] !== "");
    for (const lang of LANGS) {
      for (const key of keys) {
        expect((MESSAGES[lang] as Record<string, string>)[key], `${lang}.${key}`).toBeTruthy();
      }
    }
  });

  it("keeps message placeholders in every language", () => {
    for (const [key, en] of Object.entries(MESSAGES.en)) {
      const want = (en.match(/\{\w+\}/g) ?? []).sort().join(",");
      for (const lang of LANGS) {
        const got = ((MESSAGES[lang] as Record<string, string>)[key]!.match(/\{\w+\}/g) ?? []).sort().join(",");
        expect(got, `${lang}.${key}`).toBe(want);
      }
    }
  });

  it("names no raid opening date under Stock up before the raids: it stays on the Market page for good", () => {
    for (const lang of LANGS) expect(MESSAGES[lang].investIdeasHint, lang).not.toMatch(/dec|déc|dez|dic|декабр|12\s?月|12월/i);
  });

  it("help has the same sections and questions in every language", () => {
    const shape = (lang: keyof typeof HELP) => HELP[lang].map((s) => `${s.id}:${s.items.length}`).join("|");
    for (const lang of LANGS) expect(shape(lang), lang).toBe(shape("en"));
  });

  it("names every auction house category in every language", () => {
    for (const c of AH_CATEGORIES) {
      expect(hasTerm(c.name.en), c.name.en).toBe(true);
      for (const lang of LANGS) expect(c.name[lang], `${c.name.en} ${lang}`).toBeTruthy();
    }
  });

  it("guesses language and region from the phone", () => {
    expect(detectLang(["de-DE"])).toBe("de");
    expect(detectLang(["pt-BR"])).toBe("pt");
    expect(detectLang(["ja-JP"])).toBe("en");
    expect(detectRegion(["ko-KR"])).toBe("kr");
    expect(detectRegion(["zh-TW"])).toBe("tw");
    expect(detectRegion(["fr-FR"])).toBe("eu");
    expect(detectRegion(["en-US"])).toBe("us");
    expect(localeOf("zh")).toBe("zh-TW");
    expect(t("de", "tf1h")).toBeTruthy();
  });
});
