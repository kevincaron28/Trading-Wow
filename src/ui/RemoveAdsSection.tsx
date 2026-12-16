import { useEffect, useState } from "preact/hooks";
import { t } from "../lib/i18n";
import { adBreakState, breakOn, onAdBreak, watchForAdBreak } from "../app/adBreak";
import { buyRemoveAds, onRemoveAds, removeAdsState, restoreRemoveAds } from "../app/removeAds";
import { useStore } from "../app/store";

/** The break's end as a local time, with the day when it is not today. */
function endsAt(until: number, lang: string): string {
  const end = new Date(until);
  const sameDay = end.toDateString() === new Date().toDateString();
  return end.toLocaleString(lang === "fr" ? "fr-CA" : "en-CA", sameDay ? { hour: "numeric", minute: "2-digit" } : { weekday: "short", hour: "numeric", minute: "2-digit" });
}

/**
 * Settings only, never on or next to the ad. Remove ads is absent until Google Play offers the product, and "No ads for
 * 24 hours" until the ads SDK is ready with a rewarded unit (adBreak.ts), so neither ever shows on the website.
 */
export function RemoveAdsSection() {
  const s = useStore();
  const [ads, setAds] = useState(removeAdsState);
  const [brk, setBrk] = useState(adBreakState);
  useEffect(() => {
    setAds(removeAdsState());
    setBrk(adBreakState());
    const offAds = onRemoveAds(() => setAds(removeAdsState()));
    const offBreak = onAdBreak(() => setBrk(adBreakState()));
    return () => {
      offAds();
      offBreak();
    };
  }, []);
  const onBreak = breakOn(brk.until, Date.now());
  const offerBreak = !ads.owned && (onBreak || brk.available);
  if (!__ADS__ || (!ads.owned && !ads.price && !offerBreak)) return null;
  return (
    <div class="menu-section">
      <p class="sheet-label">{t(s.lang, "removeAds")}</p>
      {ads.owned ? (
        <p class="small" role="status">{t(s.lang, "removeAdsOwned")}</p>
      ) : (
        ads.price && (
          <>
            <p class="small">{t(s.lang, "removeAdsText")}</p>
            <button type="button" class="btn" disabled={ads.busy} onClick={() => void buyRemoveAds()}>
              {t(s.lang, "removeAdsBuy").replace("{price}", ads.price ?? "")}
            </button>{" "}
            <button type="button" class="btn ghost" disabled={ads.busy} onClick={() => void restoreRemoveAds()}>{t(s.lang, "removeAdsRestore")}</button>
            {(ads.note === "failed" || ads.note === "nothingToRestore") && (
              <p class="small" role="status">{t(s.lang, ads.note === "failed" ? "removeAdsFailed" : "removeAdsNothing")}</p>
            )}
          </>
        )
      )}
      {offerBreak &&
        (onBreak ? (
          <p class="small" role="status">{t(s.lang, "adBreakOn").replace("{time}", endsAt(brk.until, s.lang))}</p>
        ) : (
          <>
            <p class="small">{t(s.lang, "adBreakText")}</p>
            <button type="button" class="btn ghost" disabled={brk.busy} onClick={() => void watchForAdBreak()}>{t(s.lang, "adBreakWatch")}</button>
            {brk.note !== "none" && (
              <p class="small" role="status">{t(s.lang, brk.note === "skipped" ? "adBreakSkipped" : "adBreakUnavailable")}</p>
            )}
          </>
        ))}
    </div>
  );
}
