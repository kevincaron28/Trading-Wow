# Legacy talents and supply: what GoldCandle's data shows (roadmap F9)

Research note, 23 Dec 2026. It covers gathered materials (herbs, ore, leather) and class-spell reagents on the WoW: Forever
auction house since launch. Every figure comes from GoldCandle's own history. **Nothing here says why a price moved.** The
two Legacy talents are named only for what Blizzard says they do.

## What Blizzard says the talents do

From Blizzard's own article "Get to Know the World of Warcraft: Forever Legacy System"
(https://news.blizzard.com/en-us/article/24307383/):

- **Bountiful Harvest** (Professions): "helps you find additional Scarce resources when mining, herbing, or skinning."
- **Reagent Economy** (Resourcefulness): "causes class abilities to no longer require purchasable reagents."

Blizzard's article doesn't list which reagents count as "purchasable". It also doesn't say how many players have either
talent, or what "Scarce resources" covers item by item. Our data can't see who has a talent. So the figures below can't be
split into players with and without them, and they can't be read as the talents' effect.

We also have no prices from before WoW: Forever, so there is no before and after comparison.

## Data used

- House: US PvP Horde (113), the house the shows read.
- Indexes: `index/113.json` (docs/INDEXES.md, method 4).
  - Herbs: up to 30 herbs.
  - Ores & Bars: ores, bars and stones.
  - Leather: leathers and hides.
  - For comparison: the GoldCandle 100 and the other sector indexes.
  - Every index starts at 100 on 5 Nov 2026 (Elementals on 7 Nov).
- **Our own hourly prices begin on 18 Nov 2026, 02:00 UTC.** The days before come from the merged early history, a rougher
  measure with no sales figures (docs/INDEXES.md, Limits). So the tables below start on 18 Nov. Launch week is shown
  separately and marked.
- Indexes exist for the US houses only. Europe, Korea and Taiwan have prices but no indexes yet
  (`collector/publish-region.sh`), so this note is US only.

## Gathered materials against the rest of the market

Index levels on house 113. "18 Nov" is the first hour of our own hourly prices (02:00 UTC). "23 Dec" is 10:00 UTC.

| Index | 5 Nov (early history) | 18 Nov | 23 Dec | 18 Nov to 23 Dec |
| --- | ---: | ---: | ---: | ---: |
| Herbs | 100 | 34.81 | 26.19 | −24.8% |
| Ores & Bars | 100 | 47.03 | 47.48 | +1.0% |
| Leather | 100 | 40.49 | 18.80 | −53.6% |
| GoldCandle 100 | 100 | 40.71 | 25.42 | −37.6% |
| Cloth | 100 | 39.24 | 40.18 | +2.4% |
| Enchanting mats | 100 | 42.83 | 40.37 | −5.7% |
| Elementals | 100 (7 Nov) | 70.62 | 49.00 | −30.6% |
| Consumables | 100 | 46.77 | 41.44 | −11.4% |
| Raid prep | 100 | 46.11 | 45.08 | −2.2% |

Lowest level since 18 Nov:
- Herbs: 24.10 (20 Dec, 12:00 UTC)
- Ores & Bars: 40.95 (29 Nov, 06:00 UTC)
- Leather: 18.16 (19 Dec, 10:00 UTC)

What the figures show, plainly:
- The three gathered materials did not move together. Since 18 Nov, Leather fell most, Herbs fell less than the GoldCandle
  100, and Ores & Bars ended about where it started.
- Cloth ended about where it started too.
- Every index had already fallen steeply in launch week (100 down to 35 to 71 by 18 Nov). Launch prices were extreme
  (docs/INDEXES.md), so that drop happened on every sector, gathered or not.

### Week by week (US weekly recaps, reset to reset)

Change of each index over each week, from `recap/113/weekly-<key>.json`. The weeks before 15 Dec end on Mondays at
13:00 UTC; the week of 15 to 22 Dec runs Tuesday 15:00 UTC to Tuesday 15:00 UTC.

| Week ending | Herbs | Ores & Bars | Leather | GoldCandle 100 |
| --- | ---: | ---: | ---: | ---: |
| 23 Nov | −0.9% | +19.3% | +44.7% | +10.7% |
| 30 Nov | +10.9% | −4.4% | −18.3% | −6.2% |
| 7 Dec | +41.6% | +9.7% | −3.9% | +6.9% |
| 14 Dec | +0.6% | −7.0% | −22.9% | −20.2% |
| 22 Dec | −44.4% | +8.3% | −18.7% | −12.7% |

In none of the five weeks did all three gathered materials move the same way. Over the same five weeks Leather fell in
four.

## Class-spell reagents

These are reagents that class spells used in the original game: portals and teleports, candles, Ankh, symbols, druid
seeds and herbs, powders and stones, shaman feathers and fish items. **The list is our pick, not a Blizzard list.** Blizzard doesn't list which
reagents Reagent Economy covers, so check each one in game before naming it on air.

Market price on house 113: our own daily close on 18 Nov against the one on 22 Dec. Listed and estimated sold a day are from
the 23 Dec 11:00 UTC snapshot (`latest/113.json`).

| Item | 18 Nov | 22 Dec | Change | Listed | Est. sold a day |
| --- | ---: | ---: | ---: | ---: | ---: |
| Arcane Powder | 10s | 9s 96c | 0% | 40 | 435 |
| Rune of Teleportation | 11s | 11s | 0% | 397 | 806 |
| Rune of Portals | 20s 98c | 17s 79c | −15% | 140 | 314 |
| Holy Candle | 14s | 7s 77c | −44% | 253 | 1,177 |
| Sacred Candle | 14s 98c | 9s 32c | −38% | 354 | 1,498 |
| Ankh | 24s 53c | 18s 98c | −23% | 76 | 525 |
| Symbol of Kings | 1s 60c | 3s 99c | +149% | 1,256 | 4,147 |
| Symbol of Divinity | 18s 69c | 8s 99c | −52% | 46 | 151 |
| Wild Berries | 11s 26c | 6s 99c | −38% | 60 | 418 |
| Wild Thornroot | 4s | 12s 65c | +216% | 387 | 513 |
| Maple Seed | 3s 38c | 2s 57c | −24% | 510 | 1,039 |
| Stranglethorn Seed | 6s 19c | 4s | −35% | 6 | 2,211 |
| Ashwood Seed | 10s 2c | 9s 2c | −10% | 10 | 337 |
| Hornbeam Seed | 12s 8c | 28s 95c | +140% | 379 | 213 |
| Ironwood Seed | 10s 97c | 14s 85c | +35% | 68 | 349 |
| Flash Powder | 35c | 42c | +20% | 4,307 | 9,023 |
| Infernal Stone | 45s 50c | 34s 98c | −23% | 5 | 32 |
| Demonic Figurine | 50s | 70s | +40% | 25 | 14 |
| Light Feather | 55c | 2s 3c | +269% | 5,229 | 13,344 |
| Shiny Fish Scales | 17c | 9c | −47% | 1,776 | 1,798 |
| Fish Oil | 28c | 41c | +46% | 9,736 | 12,056 |

What the figures show, plainly:
- These reagents still list and sell on the auction house: every one had listings on 23 Dec.
- Prices went both ways: 11 down, 8 up, 2 flat.
- All of them cost under 1 gold, so a percent move is a few silver or copper.
- The sales estimate is noisy on such thin, cheap markets. For example, Stranglethorn Seed shows 6 listed against 2,211
  estimated sold a day. Sales are counted from auctions that vanish, cancellations included (docs/DATA.md), so read these
  as rough.

## What the show uses, and what it doesn't

- **The daily's GATHERED MATS card** (`media/gathering.py`) uses the three gathered-material indexes only. It appears on a
  day when Herbs, Ores & Bars and Leather all moved the same way by 5% or more over seven days.
  - Checked at 12:00 UTC each day from 25 Nov to 23 Dec, that held on 6 of 29 days (25 and 28 Nov, 12 and 15 to 17 Dec),
    all falling.
  - The voice gives the three changes, and the change since 18 Nov of the one that moved most. Example from the real
    figures of 16 Dec: "Gathered materials all fell in seven days on our indexes: herbs 15 percent, ore 8.8 percent,
    leather 29 percent. Since our hourly prices began on November 18, leather is down 47 percent."
  - It never names the talents on air and never says why.
  - Fenwick reads it when he has no other segment that day; otherwise Grix does.
  - Switch: `GOLDCANDLE_GATHERING=off` (repository variable) turns it off.
- **The reagents get no segment.** The markets are thin and cheap, the sales estimates noisy, and Blizzard doesn't say
  which reagents the talent covers. No figure here is clean enough to say out loud.

## Reproduce

All from the public data (R2 `https://data.kcaron.top/`, or the `data` branch for the US):
- the index levels: `index/113.json` `indexes.<id>.hourly` ([hour since 1970, level]);
- the weekly changes: `recap/113/weekly-<key>.json` `indexes`;
- the reagent prices: `h2/113/<id % 256>.json` daily rows ([day, open, high, low, close, ...]) and `latest/113.json`
  (row[1] market, row[2] listed, row[6] estimated sold a day).
