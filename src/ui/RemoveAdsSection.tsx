import { useEffect, useState } from "preact/hooks";
import { t } from "../lib/i18n";
import { buyRemoveAds, onRemoveAds, removeAdsState, restoreRemoveAds } from "../app/removeAds";
import { useStore } from "../app/store";

/** Settings only, never on or next to the ad. Absent until Google Play offers the product (never on the website). */
export function RemoveAdsSection() {
  const s = useStore();
  const [ads, setAds] = useState(removeAdsState);
  useEffect(() => {
    setAds(removeAdsState());
    return onRemoveAds(() => setAds(removeAdsState()));
  }, []);
  if (!__ADS__ || (!ads.owned && !ads.price)) return null;
  return (
    <div class="menu-section">
      <p class="sheet-label">{t(s.lang, "removeAds")}</p>
      {ads.owned ? (
        <p class="small" role="status">{t(s.lang, "removeAdsOwned")}</p>
      ) : (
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
      )}
    </div>
  );
}
