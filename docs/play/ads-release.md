# Releasing the ad banner (1.3.0)

Written 1 December 2026. The app code is merged; nothing below has been done. Do it in this order, at release.

## What 1.3.0 changes in the app

- One AdMob banner (standard 320x50 since 4 December 2026, was adaptive) above the tab bar on Market, Lists, Chart, Explore and Alerts. None on Settings (so none on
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
