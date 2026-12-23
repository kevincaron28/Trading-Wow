/**
 * The AdMob banner (loaded only by the Android app's bundle, see ads.ts).
 *
 * Order, always: Google's UMP consent first; only when it says ads may be requested, start the ads SDK (content rated
 * "Teen" at most) and ask for one full-width adaptive banner (ADAPTIVE_BANNER, owner 23 Dec 2026: earns more per ad; it replaced the
 * 320x50 one chosen on 4 Dec). Google sizes it to the screen width, about 50 to 65 px tall on most phones. The banner is a native view over the page, just above the tab bar;
 * the page keeps that space free (--ad-h) only while an ad is really there, so nothing shows when none loads.
 */
import { AdMob, BannerAdPluginEvents, BannerAdPosition, BannerAdSize, MaxAdContentRating, RewardAdPluginEvents } from "@capacitor-community/admob";
import { registerPlugin } from "@capacitor/core";
import { bannerWanted, COVERS, nonPersonalized, retryDelay, setAdPrivacyForm } from "./ads";
import { adBreakActive, onAdBreak, setAdBreakWatcher } from "./adBreak";
import { adsRemoved, onRemoveAds, startBilling } from "./removeAds";
import { getState, subscribe } from "./store";

// rewardedUnit is empty until the owner creates GoldCandle's rewarded unit in AdMob (docs/play/ads-release.md); older
// native builds do not send it at all. Either way the "No ads for 24 hours" button stays hidden.
const AdConfig = registerPlugin<{ get(): Promise<{ bannerUnit: string; rewardedUnit?: string }> }>("AdConfig");

/** Space between the banner and the tab bar, and above the banner, so a tap meant for one does not hit the other
 * (AdMob policy: no ad right against buttons). 12 px, was 4 (audit 3 Dec 2026, S9). */
const GAP = 12;
/** How long the first banner waits for Google Play's purchase answer (2 s, was 4 s, owner 22 Dec 2026: ads sooner). */
const BILLING_WAIT_MS = 2000;
const pause = (ms: number) => new Promise((resolve) => setTimeout(resolve, ms));

/** Set once consent allows ad requests and the SDK has started. */
let consent: { status: string } | null = null;
let preparing = false;
/** The native banner: whether it exists, whether it is on screen, and the height of the ad it holds (0 = none yet). */
let exists = false;
let visible = false;
let height = 0;
/** What the banner was built for: rebuilt when the screen turns or the tab bar changes size. */
let builtFor = "";
let failures = 0;
let retryAt = 0;

function wanted(): boolean {
  const s = getState();
  return bannerWanted({
    tab: s.tab,
    onboarded: s.onboarded,
    covered: !!document.querySelector(COVERS),
    typing: document.documentElement.hasAttribute("data-keyboard"),
    playing: s.tab === "shows" && !!s.showVideo,
    // A watched rewarded video hides the banner like Remove ads does, but only for 24 hours (adBreak.ts).
    removed: adsRemoved() || adBreakActive(),
  });
}

function reserve(): void {
  const px = visible && height > 0 && wanted() ? height + 2 * GAP : 0;
  document.documentElement.style.setProperty("--ad-h", `${px}px`);
  document.documentElement.toggleAttribute("data-ad", px > 0);
}

/** From the bottom of the page to the banner: the tab bar without the system bar's safe area (the plugin adds that). */
function bottomMargin(): number {
  const bar = document.querySelector<HTMLElement>(".tabbar");
  if (!bar) return GAP;
  return Math.round(bar.offsetHeight - (Number.parseFloat(getComputedStyle(bar).paddingBottom) || 0)) + GAP;
}

/** A failure: ask again later, waiting longer each time. */
function later(): void {
  failures += 1;
  const wait = retryDelay(failures);
  retryAt = Date.now() + wait;
  setTimeout(schedule, wait + 100);
}

/** Ask for consent (the form shows only where the law asks for it), then start the ads SDK. */
async function prepare(): Promise<void> {
  if (preparing || consent || Date.now() < retryAt) return;
  preparing = true;
  try {
    let info = await AdMob.requestConsentInfo();
    if (info.status === "REQUIRED") info = await AdMob.showConsentForm();
    setAdPrivacyForm(info.privacyOptionsRequirementStatus === "REQUIRED" ? () => void changeConsent() : null);
    if (info.canRequestAds) {
      await AdMob.initialize({ maxAdContentRating: MaxAdContentRating.Teen });
      consent = { status: info.status };
      failures = 0;
      retryAt = 0;
      await offerAdBreak();
    } else {
      later();
    }
  } catch {
    // Offline, or no consent message is set up for this app: no ad request.
    later();
  } finally {
    preparing = false;
  }
  if (consent) schedule();
}

/** Show the Settings button only when this build has a rewarded unit and nobody bought Remove ads. */
async function offerAdBreak(): Promise<void> {
  if (adsRemoved()) {
    setAdBreakWatcher(null);
    return;
  }
  try {
    const { rewardedUnit } = await AdConfig.get();
    setAdBreakWatcher(rewardedUnit ? () => watchRewarded(rewardedUnit) : null);
  } catch {
    setAdBreakWatcher(null);
  }
}

/** One rewarded video: true when Google says it was watched to the end, false when closed early; throws when none loads. */
async function watchRewarded(adId: string): Promise<boolean> {
  if (!consent) throw new Error("ads not ready");
  await AdMob.prepareRewardVideoAd({ adId, npa: nonPersonalized(consent.status) });
  let earned = false;
  const handles: { remove(): Promise<void> }[] = [];
  try {
    return await new Promise<boolean>((resolve, reject) => {
      void (async () => {
        handles.push(await AdMob.addListener(RewardAdPluginEvents.Rewarded, () => { earned = true; }));
        handles.push(await AdMob.addListener(RewardAdPluginEvents.Dismissed, () => resolve(earned)));
        handles.push(await AdMob.addListener(RewardAdPluginEvents.FailedToShow, () => reject(new Error("not shown"))));
        await AdMob.showRewardVideoAd();
      })().catch(reject);
    });
  } finally {
    await Promise.all(handles.map((h) => h.remove().catch(() => {})));
  }
}

/** "Ad privacy choices" in Settings: show Google's form again; the next banner follows the new answer. */
async function changeConsent(): Promise<void> {
  try {
    await AdMob.showPrivacyOptionsForm();
    const info = await AdMob.requestConsentInfo();
    await remove();
    consent = consent && info.canRequestAds ? { status: info.status } : null;
  } catch {
    // The form could not be shown: the earlier answer stands.
  }
  schedule();
}

async function remove(): Promise<void> {
  if (!exists) return;
  exists = visible = false;
  height = 0;
  reserve();
  await AdMob.removeBanner();
  // The plugin removes the view just after answering: a new banner asked for sooner would be lost with it.
  await pause(300);
}

/** Bring the native banner in line with the screen as it is now. */
async function apply(): Promise<void> {
  if (adsRemoved()) {
    // Bought: take the banner away for good, and drop Google's privacy choices and the video offer from Settings with it.
    setAdPrivacyForm(null);
    setAdBreakWatcher(null);
    await remove();
    return;
  }
  if (!wanted()) {
    if (exists && visible) {
      visible = false;
      reserve();
      await AdMob.hideBanner();
    }
    return;
  }
  if (!consent) {
    void prepare();
    return;
  }
  const margin = bottomMargin();
  const shape = `${window.innerWidth}:${margin}`;
  if (exists && shape !== builtFor) await remove();
  if (!exists) {
    if (Date.now() < retryAt) return;
    const { bannerUnit } = await AdConfig.get();
    if (!wanted()) return;
    builtFor = shape;
    exists = visible = true;
    await AdMob.showBanner({
      adId: bannerUnit,
      adSize: BannerAdSize.ADAPTIVE_BANNER,
      position: BannerAdPosition.BOTTOM_CENTER,
      margin,
      npa: nonPersonalized(consent.status),
    });
  } else if (!visible) {
    visible = true;
    await AdMob.resumeBanner();
  }
  reserve();
}

/** One change at a time. */
let queue: Promise<void> = Promise.resolve();
function schedule(): void {
  queue = queue.then(apply).catch(() => {});
}

export async function runBanner(): Promise<void> {
  // Ask Play first, so a supporter on a new phone is not shown an ad (or asked about ad consent) before the answer.
  // At most 2 seconds: ads do not wait for a slow Play.
  await Promise.race([startBilling(), pause(BILLING_WAIT_MS)]);
  onRemoveAds(schedule);
  onAdBreak(schedule);
  await AdMob.addListener(BannerAdPluginEvents.SizeChanged, (size) => {
    // Zero sizes come from hiding or removing the banner; a failed load has its own event.
    if (size.height > 0) {
      height = size.height;
      reserve();
    }
  });
  await AdMob.addListener(BannerAdPluginEvents.Loaded, () => {
    failures = 0;
  });
  await AdMob.addListener(BannerAdPluginEvents.FailedToLoad, () => {
    // The plugin has already destroyed the view: show nothing, and ask again later.
    exists = visible = false;
    height = 0;
    reserve();
    later();
  });
  new MutationObserver(schedule).observe(document.body, { childList: true, subtree: true });
  new MutationObserver(schedule).observe(document.documentElement, { attributeFilter: ["data-keyboard"] });
  subscribe(schedule);
  window.addEventListener("resize", schedule);
  schedule();
}
