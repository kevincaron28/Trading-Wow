# Releasing the ad banner (1.3.0)

Written 1 December 2026. The app code is merged; nothing below has been done. Do it in this order, at release.

## What 1.3.0 changes in the app

- One AdMob banner (full-width adaptive since 23 December 2026; standard 320x50 from 4 to 23 December) above the tab bar on Market, Lists, Chart, Explore and Alerts. None on Settings (so none on
  Help, the privacy policy or feedback), the welcome tour, search, bottom sheets, or while typing.
- Google's consent step (UMP) runs first; ads are requested only when it allows it, non-personalised until consent,
  content rated "Teen" at most. "Ad privacy choices" appears in Settings where Google requires it.
- Debug builds use Google's sample app and banner IDs; only release builds use Goblin Ledger's.
- The website build (`npm run build`) has no ad code; the app uses `npm run build:app`.
- Native change: `minNativeBuild` is 10300, so installed apps get the new APK or the Play update, not just a web bundle.

## 1. Before anything is published (owner)

1. **Play Console > Account details > trader status:** declare trader, with the public contact details Play will show.
2. **AdMob > Privacy & messaging:** create and publish the **European regulations** message for Goblin Ledger (a US
   states message is optional). Without a published message Google's consent step fails and the app requests no ads.
3. **AdMob > Payments:** payment profile and details.
4. **AdMob > Settings > Test devices:** add your phone. Never tap your own real ads.
5. **AdMob > Blocking controls:** maximum ad content rating T (the app asks for it too).
6. **Data licences** ([MONETIZATION_PLAN.md](../MONETIZATION_PLAN.md), section 6): the history merged from other
   sources was permitted for a free app. Confirm in writing that the permissions cover an app with ads.

## 2. Play Console, in the same submission as the bundle

**App content > Ads:** "Yes, my app contains ads".

**App content > Advertising ID:** "Yes". Purposes: Advertising or marketing; Analytics; Fraud prevention, security and
compliance.

**App content > Data safety** (from Google's disclosure for the Mobile Ads SDK,
<https://developers.google.com/admob/android/privacy/play-data-disclosure>):

| Question | Answer |
| --- | --- |
| Collects or shares user data | Yes |
| Encrypted in transit | Yes |
| Account creation | The app has no accounts |
| Way to request deletion | Optional question. The developer holds no user data; people delete or reset the advertising ID in Android |

| Data type | Collected and shared | Processed ephemerally | Required | Purposes (both for collection and sharing) |
| --- | --- | --- | --- | --- |
| Location > Approximate location (from the IP address) | Yes | No | Required | Advertising or marketing, Analytics, Fraud prevention |
| App activity > App interactions | Yes | No | Required | Advertising or marketing, Analytics, Fraud prevention |
| App info and performance > Crash logs | Yes | No | Required | Advertising or marketing, Analytics, Fraud prevention |
| App info and performance > Diagnostics | Yes | No | Required | Advertising or marketing, Analytics, Fraud prevention |
| Device or other IDs | Yes | No | Required | Advertising or marketing, Analytics, Fraud prevention |

**Store listing** (en-US, fr-CA, fr-FR): paste the new full descriptions from [PLAY_STORE.md](../PLAY_STORE.md) (the
"no ads, no tracking" lines are gone).

**Store settings > website:** `https://kcaron.top` (AdMob reads `https://kcaron.top/app-ads.txt` from it).

**Content rating:** retake the questionnaire only if Play asks; target audience stays 18 and over.

**Privacy policy:** copy `PRIVACY.md` from `main` to the `legal` branch (the address Play links to), and update the
copy on kcaron.top.

**Release notes:**

```text
<en-US>
• A small banner ad now appears above the tabs (never in Settings)
• Privacy policy updated for ads
</en-US>
<fr-CA>
• Une petite bannière publicitaire apparaît au-dessus des onglets (jamais dans les Réglages)
• Politique de confidentialité mise à jour pour la publicité
</fr-CA>
<fr-FR>
• Une petite bannière publicitaire apparaît au-dessus des onglets (jamais dans les Réglages)
• Politique de confidentialité mise à jour pour la publicité
</fr-FR>
```

## 3. After release

- Pushing tag `v1.3.0` publishes the GitHub release: the APK from kcaron.top / GitHub gets the banner too. The tag also
  builds its own Play bundle with the same version code: upload only one of the two.
- **AdMob:** link the app to its Play listing once the listing is public, then check that `app-ads.txt` is verified.
  New apps can show few or no ads for the first days.
- Website: sync the web app with `npm run build` (never `build:app`).

## Remove ads (1.4.0)

One-time Google Play purchase that removes the banner (`src/app/removeAds.ts`; owner decision 4 December 2026: no close
button on ads). Native plugin `@capgo/native-purchases` (Play Billing), so `minNativeBuild` is 10400: 1.4.0 reaches
phones through Play or a new APK, not as a web update. Nothing shows in Settings until Play offers the product.

Owner steps, in Play Console, after the trader switch:

1. **Setup > Payments profile**: merchant account with bank and tax details.
2. Upload the 1.4.0 bundle to a testing track first (Play only allows creating products once a bundle with billing is
   uploaded).
3. **Monetize with Play > Products > One-time products**: ID `remove_ads` (exactly), name "Remove ads" / "Retirer les
   publicités", price CA$3.99, then activate.
4. **Setup > License testing**: add your account, then test buying, restoring (after reinstalling) and refunding.
5. Review **Data safety**: Play handles the payment; the app itself sends no purchase data anywhere.
6. Merge the updated `PRIVACY.md` into the `legal` branch (the page Play links to) and update the Goblin Ledger privacy
   text on kcaron.top.

## No ads for 24 hours (rewarded video)

Built 16 December 2026 at the owner's request. Settings offers one opt-in rewarded video beside Remove ads; a video
watched to the end hides the banner for 24 hours (`src/app/adBreak.ts`). Nothing prompts for it anywhere else. Debug
builds use Google's sample rewarded unit. 21 December 2026: the unit exists ("No ads for 24 hours (rewarded)",
`ca-app-pub-6948243189424271/3119694640`) and release builds use it, so the button ships with the next app release.
How it was set up:

1. **AdMob > Apps > GoldCandle > Ad units > Add ad unit > Rewarded**: name it "No ads 24h", reward amount 1, item
   "no ads 24h". Leave server-side verification off.
2. Put the new unit ID (`ca-app-pub-6948243189424271/...`) in `android/app/build.gradle`, release block,
   `admob_rewarded_unit` (it is `""` until then), and ship it in the next app release.
3. Merge the updated `PRIVACY.md` into the `legal` branch with that release.

