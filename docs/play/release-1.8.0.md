# Releasing 1.8.0

Prepared 22 December 2026. Version 1.8.0, version code 10800, `minNativeBuild` 10800. Nothing below has been uploaded.

## What 1.8.0 changes in the app

- Percent alerts on the chart's bell and ready-made alerts on the Alerts tab (PR 260). The background alerts runner
  (`public/runners/alerts.js`) ships inside the APK.
- Today's show card on the market overview, and the episode list, playing in YouTube's embedded player (PR 258).
- Explore > Markets > Cooldowns ranked by gold a day, and the ready-made "Cooldown crafts" watchlist (PR 263).
- Settings: "Watch a video, no ads for 24 h" with the real rewarded unit in release builds (PR 240; native, `build.gradle`).
- "20 %" no longer wraps in French, German, Spanish and Russian (PR 278).

Native changes (runner, rewarded unit), so `minNativeBuild` is 10800: phones on 1.7.1 get 1.8.0 through Play or a new
APK, not as a web bundle alone.

## Test first

Run the emulator test plan (kept in the GoldCandle channel's project files, `goldcandle-release-prep/emulator-test-plan.md`)
on the internal testing track. The GitHub "Android emulator smoke test (release build)" and the alerts, cooldowns and
shows screenshot runs (English, French, and French on a 320 x 568 phone) run on the release pull request.

## Play Console (owner)

1. **Build:** Actions > Android APK > Run workflow on `main`. The run's `goldcandle-play-bundle` artifact is
   `goldcandle-1.8.0.aab` (upload key). A manual run publishes nothing.
2. **Testing > Internal testing > Create new release:** upload that bundle, paste the release notes below, roll out to
   internal testers, then run the test plan on a phone and the emulators.
3. **App content > Data safety:** review with the section below, before or with the production release.
4. **Production > Create new release:** promote the same bundle from internal testing, same notes.
5. **After Play approves:** push tag `v1.8.0` for the GitHub release (APK, web bundle, `update.json`). The tag builds its
   own bundle with the same version code: upload only one of the two to Play. If update signing is on, sign
   `update.json` (docs/SIGNED_UPDATES.md).

## Data safety: what to check for 1.8.0

Google's rule (Play Console Help, "Provide information for Google Play's Data safety section"): data collected or shared
from a webview that the app opens and controls counts as the app's collection and sharing; a webview where people browse
the open web does not. The episode player is YouTube's embedded player inside the app's own screen, so treat what it
collects as collected and shared by the app.

YouTube's API Services Developer Policies (III.E.4.i) say the embedded player "collects and shares some basic user data
with YouTube". Google does not list the exact types for the player; the likely ones are the IP address (approximate
location), what is watched and tapped in the player (app interactions), diagnostics, and identifiers or cookies for ads and
measurement. Each of these types is already declared for the AdMob SDK since 1.3.0 (docs/play/ads-release.md):

| Data type | Already declared | Change for 1.8.0 |
| --- | --- | --- |
| Location > Approximate location | Yes, collected and shared | None; purposes already include Advertising, Analytics, Fraud prevention |
| App activity > App interactions | Yes, collected and shared | None |
| App info and performance > Diagnostics | Yes, collected and shared | None |
| Device or other IDs | Yes, collected and shared | None |
| App activity > Other actions / Web browsing | No | Not needed: the player plays only GoldCandle's own episodes, no browsing |

So the form most likely needs no new rows (an inference from the overlap, not something Google states). Open it, confirm the rows above are still there and save. If Play Console
asks, the answer to "Is all of the user data collected by your app encrypted in transit?" stays Yes (YouTube uses HTTPS).

The privacy policy names the YouTube player (main, 21 December 2026). The `legal` branch (the address Play links to) must
carry the same text; it is updated by its own pull request. YouTube's policies (III.A.2) also ask an app that uses the
player to say it uses YouTube API Services, link YouTube's Terms of Service and Google's privacy policy, and mention
cookies. The current text names the player and links Google's privacy policy, but does not name YouTube API Services
or link YouTube's Terms of Service: worth adding before production (owner's call; Claude can draft it).

## Release notes

```text
<en-US>
• Price alerts by percent: get told when an item moves 10, 20, 30 % or any amount from its 7-day average
• Ready-made alerts: one tap for big drops, big jumps or any big move on your watchlist
• Watch Grix's daily market show right in the app, with the full episode list
• New Cooldowns list: transmutes and other cooldown crafts ranked by gold a day, with their materials
• Optional: watch one short video to hide ads for 24 hours
• Fixes and small improvements
</en-US>
<fr-CA>
• Alertes en pourcentage : soyez averti quand un objet s’écarte de 10, 20, 30 % ou plus de sa moyenne sur 7 jours
• Alertes toutes prêtes : fortes baisses, fortes hausses ou gros mouvements de votre liste, en un toucher
• L’émission de marché de Grix dans l’app, avec tous les épisodes
• Nouvelle liste Recharges : créations à recharge classées par or par jour, avec leurs matériaux
• Au choix : une courte vidéo cache les pubs pendant 24 heures
• Corrections et petites améliorations
</fr-CA>
<fr-FR>
• Alertes en pourcentage : soyez averti quand un objet s’écarte de 10, 20, 30 % ou plus de sa moyenne sur 7 jours
• Alertes toutes prêtes : fortes baisses, fortes hausses ou gros mouvements de votre liste, en un toucher
• L’émission de marché de Grix dans l’app, avec tous les épisodes
• Nouvelle liste Recharges : créations à recharge classées par or par jour, avec leurs matériaux
• Au choix : une courte vidéo cache les pubs pendant 24 heures
• Corrections et petites améliorations
</fr-FR>
```
