# Releasing 1.10.0

Prepared 2 January 2027. Version 1.10.0, version code 11000, `minNativeBuild` stays 10800: nothing native changed since 1.8.0 (no
file under `android/`, no plugin), so phones on 1.8.0 and 1.9.0 take it over the air as a web bundle. Nothing below has been
published; each step waits for Kevin's yes.

## What 1.10.0 changes in the app

- Price changes over 7 days, beside 1h and 24h: watchlists, the chart's price, the indexes and Settings (PR 512). The weekly price
  comes from the collector, which runs the newest `main`, so it is published before the app asks for it.
- "Whole list": one change for a whole watchlist, counted by daily trade like the market indexes, with what each item counts for
  (PR 513).
- Grix in the app: his take on every recap, and the welcome and empty screens (PR 498).
- Level up: rank prices for every profession and the lowered enchant reagents (PR 460); "Copied" shows under its button (PR 466).
- Market page: the past raid date is gone (PR 466). Help: what 1.9.0 brought, and recaps in every region (PR 496).

## In this order

1. **Merge the release pull request**, then try it on a phone: Actions > Android APK > Run workflow on `main` gives an APK without
   publishing anything.
2. **Push tag `v1.10.0`.** It publishes the APK and `update.json` on GitHub, and phones on 1.8.0 or later fetch the new version by
   themselves: it starts the next time the app opens. No Google review.
3. **The website**: the same build at kcaron.top/goldcandle/app/ (`npm run build` here, then `node scripts/sync-goldcandle.mjs` in
   the kcaron repository).
4. **Google Play, when convenient.** People installing from Play get 1.9.0 and then the over-the-air update. Uploading
   `goldcandle-1.10.0.aab` only spares them that step; it does need Google's review.

**Way back:** phones only move to a higher version, so a fault is undone with a 1.10.1 that puts the old code back. A version that
does not start goes back to the one before by itself (`src/app/updates.ts`).

## Data safety and privacy

No change: no new data, no new SDK, no new request (the weekly price is in a file the app already reads).

## Release notes

```text
<en-US>
• Price changes over 7 days, beside 1 hour and 24 hours
• Watchlists now show one change for the whole list, and what each item counts for
• Grix gives his take on every recap
• Level up: what each rank costs to learn, for every profession
• Fixes and small improvements
</en-US>
<fr-CA>
• Variation des prix sur 7 jours, en plus de 1 heure et 24 heures
• Les listes de suivi affichent une variation pour toute la liste, avec le poids de chaque objet
• Grix donne son avis sur chaque récap
• Monter un métier : le prix de chaque rang, pour tous les métiers
• Corrections et améliorations
</fr-CA>
<fr-FR>
• Variation des prix sur 7 jours, en plus de 1 heure et 24 heures
• Les listes de suivi affichent une variation pour toute la liste, avec le poids de chaque objet
• Grix donne son avis sur chaque récap
• Monter un métier : le prix de chaque rang, pour tous les métiers
• Corrections et améliorations
</fr-FR>
```
