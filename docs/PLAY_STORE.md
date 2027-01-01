# GoldCandle on Google Play

Prepared 18 November 2026; listing text updated 26 November 2026. Package `top.kcaron.goldline`, developer account "KCaron".

## Files (outside the repo)

| What | Where |
| --- | --- |
| Upload key (PKCS12, alias `goldline`, password in README.txt) | `C:\Users\Kev\Desktop\wow-trading-signing\goldline-release.p12`: private, back it up; use **Play App Signing** so Google holds the app signing key and this is only the upload key |
| Signed App Bundle 0.2.0 (version code 200) | `C:\Users\Kev\Desktop\wow-trading-play\goldline-0.2.0.aab` |
| Icon 512×512 (in the repo, painted 26 November 2026) | `assets/play/icon-512.png` |
| Feature graphic 1024×500, no text (in the repo, painted 26 November 2026) | `assets/play/feature-1024x500.png` |
| Phone screenshots 810×1440 | `C:\Users\Kev\Desktop\wow-trading-play\phone-1-watchlist.png` … `phone-4-search.png` |

**Since 1.0.1 the bundle is built by CI.** Pushing a `v*` tag runs `.github/workflows/android.yml`, which builds
`goldcandle-<version>.aab` (flavour `play`, version code major*10000 + minor*100 + patch, signed with the upload key
from the `GOLDLINE_KEYSTORE_BASE64` / `GOLDLINE_KEYSTORE_PASSWORD` secrets) and attaches it to the GitHub release next to
the APK. Download it from the release (or from the run's "goldcandle-play-bundle" artifact after a manual run) and
upload it in Play Console. The run summary prints the signing certificate's SHA-256: it must match Play Console >
App integrity > Upload key certificate. Backing up the upload key: [KEY_BACKUP.md](KEY_BACKUP.md).

Fallback, building by hand on this PC (JDK and SDK from `D:\GuildedAndroidLab`):

```bash
npm run build:app && npx cap sync android
cd android && JAVA_HOME="D:/GuildedAndroidLab/jdk/jdk-21.0.13+9" ANDROID_HOME="D:/GuildedAndroidLab/sdk" \
  GOLDLINE_KEYSTORE="C:/Users/Kev/Desktop/wow-trading-signing/goldline-release.p12" GOLDLINE_KEYSTORE_PASSWORD=... \
  GOLDLINE_VERSION_CODE=<major*10000+minor*100+patch> ./gradlew bundlePlayRelease   # app/build/outputs/bundle/playRelease/app-play-release.aab
```

## Store listing

Rewritten 27 November 2026 for search and conversion; the research behind it is in [play/aso.md](play/aso.md). It
describes the app from 1.1.2 plus `main`: send it for review together with the 1.2.0 release. 20 December 2026: the "In beta" section of 16 December was removed (Kevin: the addon is a beta, the app is not); paste every language into Play Console to take it off the store. On 16 December the ad line gained Remove ads: paste it once `remove_ads` is live in production (the in-app products answer changes to Yes then), not before.

1 December 2026: the "no ads, no tracking" lines were replaced for 1.3.0, which adds a banner ad. Change the Play
listing and the App content answers only when 1.3.0 is released: [play/ads-release.md](play/ads-release.md).

**The texts, nine languages in eleven Play slots, are in [play/listing-translations.json](play/listing-translations.json)** (title up to 30 characters, short description up to 80, full description up to 4,000; `tests/store-listing.test.ts` checks the lengths and the facts that change with the app). `fr-CA / fr-FR` and `es-ES / es-419` are one text for two Play languages each.

**1 January 2027, 11:33 AM (Kevin: "Yes, both groups"):** the nine texts are saved in all eleven Play languages and sent to Google for review (13 changes, nothing else in them). Managed publishing is off, so they go live by themselves once approved. Left: read the French page on the store afterwards.

Seen on the store on 1 January 2027: English, German, Spanish and Traditional Chinese carry the 17 December texts (the "In beta" section is off), and the French page still had the older US-only text that names two languages. The texts in the file were brought up to app 1.9.0 the same day: Level up, Raid night, Cooldowns, Camp, percent alerts, fourteen watchlists, the shows, the 24-hour video, and recaps in every region (indexes are still for the Americas only). **Not on the store until they are pasted in Play Console, on Kevin's yes.**

The app, the website and the texts use the brand name, GoldCandle (renamed from Goblin Ledger on 6 December 2026: another Play app is named Goblin Ledger). Mascot: an original kobold miner with a gold candle on his helmet (assets/brand/); never Blizzard art, names or quotes. The package stays `top.kcaron.goldline`.

The ad line leaves out Remove ads until `remove_ads` is live in production.

**Category:** Tools. **Tags:** finance-free. **Contact:** the developer account's email; website <https://kcaron.top>.

**Privacy policy URL:** https://github.com/kevincaron28/Trading-Wow/blob/legal/PRIVACY.md

## App content answers

| Section | Answer |
| --- | --- |
| Privacy policy | URL above |
| App access | All functionality is available without special access (no login) |
| Ads | Yes, from 1.3.0 (one AdMob banner). Up to 1.2.0: no |
| Content rating (IARC) | Category "Utility, productivity, communication or other" (not a game). No violence, sexuality, language, controlled substances or gambling; no user interaction or chat; no sharing of location; no purchases of digital goods. Expected rating: Everyone / PEGI 3 |
| Target audience | 18 and over (not designed for children; avoids the Families programme) |
| News app | No |
| Data safety | From 1.3.0: approximate location, app interactions, crash logs, diagnostics and device IDs, collected and shared by Google's ads SDK; encrypted in transit; table in [play/ads-release.md](play/ads-release.md). Up to 1.2.0: no data. No account, so no account-deletion URL needed |
| Government app | No |
| Financial features | None (in-game gold only, no real money) |
| Health | None |
| Advertising ID | Used from 1.3.0 (advertising, analytics, fraud prevention). Up to 1.2.0: not used |

## Testing

- **Internal testing:** list "Goldline internal" with the owner's Gmail; roll out the 0.2.0 bundle; share the opt-in link.
- **Closed testing (Alpha):** list "Goldline closed testers", countries: all; same bundle. Add the tester community's emails (12+), then start the test. Personal accounts need 12+ testers opted in for 14 continuous days before applying for production.

The Play-installed app is signed by Google (Play App Signing), so the GitHub APK (debug-signed) must be uninstalled once before installing from Play.

## Two builds and updates (0.8)

`android/app/build.gradle` has two flavors:
- **play:** the Google Play bundle (`bundlePlayRelease`). It never installs APKs; native updates come from Play's
  in-app update prompt (`@capawesome/capacitor-app-update`).
- **sideload:** the GitHub / kcaron.top APK (`assembleSideloadRelease`, built by the tag workflow). Only this build
  declares REQUEST_INSTALL_PACKAGES (`src/sideload/AndroidManifest.xml`). It downloads a newer APK from the release
  and opens Android's installer; Android asks once to allow installs from GoldCandle.

Both get JS/CSS updates over the air, which Play allows for WebView code:
- each tag release publishes `web-bundle.zip` and `update.json` (version, version code, minNativeBuild, SHA-256);
- the app checks on launch and every 6 hours, downloads with Capgo's open-source updater (self-hosted, no Capgo cloud
  or statistics), applies it at the next start or right away with "Update now", and rolls back if the bundle does not
  start.

Raise `goldline.minNativeBuild` in package.json to the new version code whenever a release changes native code
(plugins, Android files). Older apps are then sent the APK or Play update instead of the bundle.
