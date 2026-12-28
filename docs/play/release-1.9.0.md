# Releasing 1.9.0

Prepared 26 December 2026. Version 1.9.0, version code 10900, `minNativeBuild` stays 10800: nothing native changed since 1.8.0
(no file under `android/` or `public/`, no plugin), so phones on 1.8.0 can take 1.9.0 as a web bundle. Nothing below has been
published; each step waits for Kevin's yes.

## What 1.9.0 changes in the app

- Explore > Markets > Level up: the cheapest crafts to raise a profession, backup crafts, one buying list for the GoldCandle addon,
  and guides for Mining, Herbalism, Skinning and Fishing (PR 450, PR 455).
- Explore > Markets > Camp: every camp object with its cost, profit and Blueprint price (PR 364).
- Explore > Markets > Raid night: a basket per raid and its cheapest hour before the reset (PR 367).
- A ready-made watchlist, Collector looks: 57 pieces of gear that cost far more than gear just as good (PR 457).
- Overview: in-game events with the prices of what they move (PR 373).
- Ads (Android only): the banner fills the screen's width, comes back sooner and also shows on the episode list, hidden while an
  episode plays (PR 353, PR 356). Remove ads and the 24-hour video hide it as before.

## In this order

1. **The addon first.** "Copy for the GoldCandle addon" needs the paste box (Guilded PR 1973, merged on 26 December 2026). Before that version is on
   CurseForge, the app would tell players to paste a list where there is no box. Checked on 26 December 2026: all 2,060 different
   lists the calculator writes for the eight houses (nine professions with a list, English and French names) are read by the
   addon's own code in its main branch as they stand, and one becomes a list to buy.
2. **Merge the release pull request**, then **internal testing**: Actions > Android APK > Run workflow on `main`; upload
   `goldcandle-1.9.0.aab` to the internal track and try it on a phone.
3. **The website**: the same build at kcaron.top/goldcandle/app/ (`npm run build` here, then `node scripts/sync-goldcandle.mjs` in
   the kcaron repository).
4. **Google Play production**, with the notes below.
5. **After Play approves:** push tag `v1.9.0`. It publishes the APK and `update.json`, and phones on 1.8.0 then fetch the new
   version by themselves.

## Data safety and privacy

No change: no new data, no new SDK. The ads use the same AdMob SDK and the same unit.

## Release notes

```text
<en-US>
• New Level up calculator: the cheapest way to raise any profession at your auction house's prices, with backup crafts and a shopping list
• Mining, Herbalism, Skinning and Fishing: what to gather, from which skill and where
• New Camp list: what each camp object costs to make and sells for
• New Raid night list: a basket per raid and its cheapest hour of the week
• In-game events on the overview, with the prices they move
• New watchlist: Collector looks
• Fixes and small improvements
</en-US>
<fr-CA>
• Nouveau : Monter un métier, la façon la moins chère de monter chaque métier aux prix de votre hôtel des ventes, avec liste d’achats
• Minage, herboristerie, dépeçage et pêche : quoi récolter, dès quel niveau et où
• Nouvelle liste Camp : le coût et le prix de vente de chaque objet de camp
• Nouvelle liste Soir de raid : un panier par raid et son heure la moins chère
• Événements du jeu à l’accueil, avec leurs prix
• Nouvelle liste : Apparences de collection
• Corrections et améliorations
</fr-CA>
<fr-FR>
• Nouveau : Monter un métier, la façon la moins chère de monter chaque métier aux prix de votre hôtel des ventes, avec liste d’achats
• Minage, herboristerie, dépeçage et pêche : quoi récolter, dès quel niveau et où
• Nouvelle liste Camp : le coût et le prix de vente de chaque objet de camp
• Nouvelle liste Soir de raid : un panier par raid et son heure la moins chère
• Événements du jeu à l’accueil, avec leurs prix
• Nouvelle liste : Apparences de collection
• Corrections et améliorations
</fr-FR>
```
