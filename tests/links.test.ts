import { readFileSync } from "node:fs";
import { describe, expect, it } from "vitest";
import { privacyUrl, recapPageUrl } from "../src/lib/links";

describe("privacyUrl", () => {
  it("is the address given to Google Play", () => {
    expect(readFileSync("docs/PLAY_STORE.md", "utf8")).toContain(privacyUrl("en"));
  });
  it("jumps to the French heading, which exists in the policy", () => {
    const heading = readFileSync("PRIVACY.md", "utf8").match(/^# (Politique.*)$/m)![1]!;
    const anchor = heading.trim().toLowerCase().replace(/ /g, "-");
    expect(privacyUrl("fr")).toBe(`${privacyUrl("en")}#${anchor}`);
  });
});

describe("recapPageUrl", () => {
  it("opens the recap's own page on kcaron.top", () => {
    expect(recapPageUrl(113, "weekly", "2026-12-29", true, "en")).toBe("https://kcaron.top/goldcandle/recaps/pvp-horde/weekly-2026-12-29/");
    expect(recapPageUrl(113, "monthly", "2026-12", false, "fr")).toBe("https://kcaron.top/fr/goldcandle/recaps/pvp-horde/monthly-2026-12/");
    expect(recapPageUrl(113, "daily", "2027-01-01", true, "de")).toBe("https://kcaron.top/goldcandle/recaps/pvp-horde/today/");
  });
  it("gives no link to a page that does not exist: an older day, another house, another region", () => {
    expect(recapPageUrl(113, "daily", "2026-12-30", false, "en")).toBeNull();
    expect(recapPageUrl(110, "weekly", "2026-12-29", true, "en")).toBeNull();
    expect(recapPageUrl(1113, "weekly", "2026-12-30", true, "en")).toBeNull();
  });
});
