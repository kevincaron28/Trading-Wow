import { describe, expect, it } from "vitest";
import { keepPercent, percentSign, percentSignPlain, t } from "../src/lib/i18n";
import { pctText } from "../src/lib/weekly";
import { HELP } from "../src/data/help";

// Kevin, Dec 21: in French "20 %" could wrap, leaving the "%" alone on the next line on a phone.
describe("percent signs stay with their number", () => {
  it("uses a no-break space in the app's languages that space the sign", () => {
    for (const lang of ["fr", "de", "es", "ru"]) expect(percentSign(lang)).toBe("\u00a0%");
    expect(percentSign("en")).toBe("%");
  });
  it("has no breakable space before % in French alert and deal texts", () => {
    for (const key of ["dealUnder", "dealOver", "dealEither", "alertPctAbove", "alertPctBelow", "quickDropHint", "quickJumpHint", "quickMoveHint", "dealsHint"] as const) {
      expect(t("fr", key)).not.toMatch(/ %/);
      expect(t("fr", key)).toMatch(/\u00a0%/);
    }
  });
  it("has no breakable space before % in the French help", () => {
    expect(JSON.stringify([HELP.fr, HELP.de, HELP.es, HELP.ru])).not.toMatch(/\d %/);
  });
  it("keeps recap text that leaves the app (Discord, recap pages, the show) unchanged", () => {
    expect(percentSignPlain("fr")).toBe(" %");
    expect(pctText(4.25, "fr")).toBe("4,3 %");
  });
  it("keepPercent joins the number and the sign for the app's recap screens", () => {
    expect(keepPercent("+45 % et 4,2 %")).toBe("+45\u00a0% et 4,2\u00a0%");
    expect(keepPercent("12%")).toBe("12%");
  });
});
