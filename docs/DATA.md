# Goblin Ledger live data

> **Data sources and permission (22 Nov 2026, owner decision).** The owner has permission to use TradeSkillMaster and
> AHledger price data as his own. Their series were already merged into Goblin Ledger's own public price history for the
> time before our Blizzard API collection started (`early/`, `early-h/`: one series per item, realm and faction; see
> "Early history" below), and the app presents that history as Goblin Ledger's. **Merge rule:** where days or hours
> overlap, our Blizzard API data wins (the app and `collector/merge-history.ts` only use the earlier data before our
> first own price). **Stopped:** from this date no collector or workflow fetches TSM, AHledger or ahprice.com; only the
> Blizzard API feeds new data. The fetch/backfill scripts and workflows were removed, the sections below on those
> services describe what was done before, and the already published early files stay as they are. Live TSM numbers
> (region sale rate, average sale price, TSM price fallback, the TSM credit line) are gone from the app. The old raw
> folders `tsm/`, `ext/`, `seed/`, `audit/` on the `data` branch are no longer updated or read by the app.

## Where the prices come from

Blizzard's Game Data API, namespace `dynamic-forever-us`. Verified with real calls on 17–18 November 2026:

| Route | Result |
| --- | --- |
| `/data/wow/realm/index`, `/data/wow/connected-realm/index` (the usual Retail/Classic routes) | **404**: Forever publishes no realms |
| `/data/wow/ruleset/index` | 200: rulesets 1 PvP, 2 Normal, 3 Roleplay, 15 Roleplay PvP |
| `/data/wow/ruleset/{id}/auctions/index` | 200: houses 110–125 (the same list for every ruleset) |
| `/data/wow/ruleset/{id}/auctions/{houseId}` | 200: item auctions (`item.id`, `buyout`, `quantity`) |
| `/data/wow/ruleset/{id}/auctions/{houseId}/commodities` | 200: commodity auctions (`unit_price`, `quantity`) |
| `/data/wow/item/{id}` and `/data/wow/media/item/{id}`, `static-forever-us` | 200 for most items; some vanilla items only in `static-classic1x-us` (used as fallback) |

The house ID chooses the auction house; the ruleset number in the path does not change the answer. Houses come
in groups of Alliance / Horde / Blackwater (neutral). House 113 matched TSM's "PvP-Horde" prices on all 5,186
shared items, so **110 / 113 / 116 is the PvP realm**. The other live groups (111/114/117, 119/120/121,
123/124/125) are not named by the API; the app calls them Realm B, C and D. 112/115/118 are empty.
Blizzard refreshes the snapshots hourly, around :25.

## Pipeline

`collector/collect.ts` (Node 24, no dependencies) fetches the 12 live houses, summarizes each item
(`summarizeSnapshot`: lowest buyout, market value, quantity listed, auctions, and the price at which 30% of the
quantity is reached) and updates the files below.

**Market value (since 0.8, 19 Nov 2026)** is the robust formula in `src/lib/market.ts`. It works by quantity, not by
number of auctions:
- take the cheapest 30% of the listed units (at least 3);
- find their quantity-weighted median m, and drop units below 0.5 m or above 1.5 m;
- average the cheaper half of what remains.

Until 0.7 it was the average of the cheapest 15% of units. `collector/backtest-formulas.ts` compared four formulas on
live snapshots of houses 113, 110, 120 and 116 (20,798 items):

| Formula | Fooled by one cheap unit | Fooled by one overpriced unit | Resample variation (median / p90) |
|---|---|---|---|
| Cheapest 15% (until 0.7) | 65.1% | 0.1% | 0.01% / 4.9% |
| TSM-style (15–30%, 1.5σ) | 48.5% | 0.2% | 0.09% / 6.1% |
| Median of cheapest 30% | 34.6% | 0.3% | 0.00% / 7.8% |
| **Robust (0.8)** | **11.8%** | 0.5% | 0.04% / 5.8% |

"Fooled" means one extra listing moved the value by more than 25% (cheap) or 33% (overpriced). Resample variation is
the spread when 20% of auctions are randomly removed. On mid-depth markets (6–99 units) the robust formula is fooled
0.7% of the time, against 58.4% before. On deep markets (100+ units) every formula held. A thin market (5 units or fewer)
can still be moved: 33.7% instead of 100%.

On today's snapshot of house 113 the robust value equals the old one for the median item at every depth: the ratio is
1.000, with a p90 of 1.015 on thin markets. So the history stays comparable; the switch date is 19 Nov 2026.

**Candle wicks.** Each hourly snapshot is one candle:
- the body runs from the previous close to this snapshot's market value;
- the wicks are the snapshot's own listing spread, from the lowest buyout up to the 30%-quantity price, kept within
  0.5–1.5× the market value.

Daily and 4-hour candles take their open, high, low and close from these hourly candles; the stored daily rows do the
same. Before 0.8 only the lowest buyout was stored, so older candles have lower wicks only. Points from ahprice.com and
the Auctionator scans are drawn as dots of the one price they have. `collector/publish.sh` runs it and force-pushes the result as a single
commit to the `data` branch. The app reads the files from
`https://raw.githubusercontent.com/kevincaron28/Trading-Wow/data/` (public, `Access-Control-Allow-Origin: *`,
5-minute cache). **The Battle.net secret never leaves the collector**: the app and the APK contain none.

Runs hourly via `.github/workflows/collect.yml` once the repo has the `BNET_CLIENT_ID` and
`BNET_CLIENT_SECRET` secrets, or on a PC with the same values in `.env` (`bash collector/publish.sh <data checkout>`).
Both start from the latest published data, so they can overlap safely.

## Files on the `data` branch

The app reads these from Cloudflare R2 first (`https://data.kcaron.top/`, same paths except item histories in
`h64/{house}/{itemId % 64}.json`, compacted early hours, gzip): [R2_DATA.md](R2_DATA.md). The branch is the fallback.

| File | Content |
| --- | --- |
| `meta.json` | `{ updated, iconBase, houses: [{ id, realm, faction, snapshot, lastModified, items }] }` |
| `items.json` | `{ [itemId]: [nameEn, nameFr, quality, itemClass, itemSubclass, iconFileId] }` (~7,400 items) |
| `status.json` | The collector's health, written every run (`collector/extras-status.ts`): `{ v, prices, indexes: { ok, failedRuns }, recaps: { ok, failedRuns, pending, oldestDue, ran }, run, snapshot }`. `run` (since 5 Dec 2026) is the heartbeat: when a collector run last finished collecting, published even when Blizzard had nothing new; `snapshot` the newest house snapshot. Unix seconds |
| `latest/{houseId}.json` | `{ t, items: { [itemId]: [minBuyout, market, listed, auctions, market24hAgo or 0, avg7d, soldLast24h or -1, market1hAgo or 0, soldPerDay7d or -1, market7dAgo or 0] } }`; items seen in the last 3 days. The 24h reference is the newest point at least 24 hours old, or (while less than a day exists) the oldest point if it is at least 12 hours old. The 7-day reference (10th value, Jan 2027) is the newest point 7 to 8 days old, and 0 without one: an item with less than a week of prices, or none around that day, has no weekly change. Older apps ignore values they do not know |
| `h2/{houseId}/{itemId % 256}.json` (since 0.3.0) | Same content as `history/`, split 256 ways so one chart downloads about 1/256 of a house. Hourly rows may have a 6th value: estimated quantity sold since the previous snapshot |
| `weekly/{houseId}.json` (1.1) | Weekly recap, written by `collector/recaps.ts` (with `buildWeekly` from `collector/weekly.ts`) after the indexes. Since 1.2 it also has `traded` and `raid` (see `recap/`). `{ v: 1, house, start, end, ownSince, indexes, risers, fallers, highs, lows, flips, crafts }`: the week is the 168 hours up to the latest snapshot (unix seconds). `indexes`: `[id, value a week ago, value now, change %]`. `risers`/`fallers`: `[item, price a week ago, price now, change %, sold per day]` (prices are 7-hour medians; since 1.4 items that sell 10+ a day, trade 500 g+ a day, priced 1 g+ at both ends; before, 5+ a day and 20 g+ a day). Records follow the same rule. `highs`/`lows`: `[item, record daily price, its day, previous record, earlier days compared, sold per day]` (at least 7 earlier days, early history included). `flips`: `{ found, paid, reached, rows: [item, found at, buy, target, profit then, market now, result now %, reached 0/1] }`. `crafts`: `{ found, stillProfitable, rows: [item, found at, best profit then, % then, profit now, % now] }`. A section is `null` when the history is too short for it (movers, flips and crafts need a full week of hourly prices) |
| `recap/{houseId}/list.json` (1.2) | Daily, weekly and monthly recaps written by `collector/recaps.ts`: `{ v: 1, daily, weekly, monthly }`, each a list of `[key, start, end]` (unix seconds), newest first. Kept: 60 daily, 52 weekly, 36 monthly |
| `recap/{houseId}/{kind}-{key}.json` (1.2) | One recap: the weekly recap's fields plus `kind` (`daily`, `weekly`, `monthly`), `key` (end day `2026-11-30`, or month `2026-11`; a weekly recap runs from one weekly reset of the region to the next and is keyed by the reset day, `2026-12-22` for the US week 15–22 Dec, Tuesday 15:00 UTC; older weekly recaps, until December 2026, ran to Monday 13:00 UTC and keep their Monday key), `traded` (`[item, gold a day, sold a day, market, change %]`), `raid` (`{ soldPerDay, prevSoldPerDay, change, rows: [item, sold a day, market, change %] }`, flasks, elixirs and potions) `rebalance` (`{ last, next, quarterly }`), `sparks` (1.3, 24 prices across the period per listed item) and `volume` (1.4, `{ perDay, prevPerDay, change }`: gold traded a day over every liquid item, copper, against the period before). Since 1.5, `salesKnown` (false: `traded`, `raid` and `volume` are null because too few sales were counted in the period). Since 1.6, `cooldowns` (`{ best, rows: [recipe, crafted item, cooldown seconds, shared group, profit per cooldown, material cost, output price, sold a day, worth 0/1, materials [[item, quantity, unit price]]] }`, the Cooldown Crafts index at the end of the period; `best` is the recipe most worth a cooldown by gold a day (profit per cooldown × 86,400 ÷ the cooldown in seconds), or null, and its output gets a sparkline). Sales per day are the counted sales divided by the hours the counts cover (each snapshot covers the hours since the one before, at most 12), times 24. Flip rows have a 9th value, sold a day. Periods: the 24 hours to 12:00 UTC, the week from reset to reset, the month from the 1st to the 1st at 12:00 UTC (the day and the month ended at 13:00 UTC until 21 Dec 2026; the 22 Dec day runs 23 hours, from 21 Dec 13:00 UTC). Written once, never rewritten |
| `recap/{houseId}/share/{kind}-{key}-{lang}.jpg` | The picture a shared link to that recap shows (1200 x 630, `en` and `fr`): its date, house, GoldCandle 100 and biggest riser and faller, drawn from the recap file by the Post recap workflow (`media/recap_share.py`). Read by the kcaron.top build, which keeps its general picture when one is missing |
| `tip/{itemId % 64}.json` (1.6) | Item tooltips, US run only (item texts are the same everywhere), written by `collector/tooltips.ts`: `{ v, items: { [itemId]: { s?, b?, il?, rl?, en, fr } } }`. `en`/`fr` are the tooltip lines as Blizzard's item API gives them (`preview_item` display strings, in game order, item name and sell price left out), each `[text, colour?, right text?]` with colour `g` green, `y` yellow, `r` red, `d` grey, `b` blue, `q` quality. `s`/`b`: vendor sell/buy price (copper). `il`/`rl`: item and required level, only for an item without a preview. New items get theirs with their catalog entry; older ones are filled `GOLDLINE_TIPS_PER_RUN` (700) at a time within `GOLDLINE_TIPS_MAX_S` (90 s) per run. A shard written with an older `TIP_VERSION` is read again |
| `history/{houseId}/{itemId % 32}.json` (0.2 layout, **frozen since 2 Dec 2026**: never written again, kept as is) | `{ v: 1, items: { [itemId]: { h: [[hourIndex, min, market, listed, auctions]], d: [[dayIndex, open, high, low, close, avgListed, lowestMin]] } } }` |

Hour index = unix seconds / 3600; day index = unix seconds / 86400 (UTC). Hourly rows are kept 14 days, daily
candles two years. Prices are copper per unit. Icons: `{iconBase}{iconFileId}.jpg` on Blizzard's render CDN.

## History before 18 November (seed)

Blizzard only serves the current snapshot, so nothing before collection started (18 Nov 2026, 02:00 UTC) can be fetched.
The earlier prices come from **Auctionator** scans (SavedVariables, realm "PvP", Horde characters only, so house 113):

| # | Source label | Days (items scanned) |
|---|---|---|
| 0 | Auctionator scans by the owner | 8 Nov (4,172), 10 Nov (332), 11 Nov (5,449) |
| 1 | guildmate Auctionator scan (sent to the owner 18 Nov 2026) | 5 Nov (1,669), 6 (808), 7 (400), 8 (262), 9 (4,893), 10 (4,410), 11 (302), 12 (6,100), 13 (311), 14 (6,211), 15 (6,653), 16 (6,827), 17 (6,814) |

`collector/import-auctionator.ts` decodes Auctionator's CBOR price database (nothing else in the file is read: no character
names) and writes `seed/113/{itemId % 256}.json` = `{ items: { [itemId]: [[dayIndex, lowestBuyoutLow, lowestBuyoutHigh, quantityAvailable or -1, sourceIndex]] } }`
plus `seed/113.meta.json` (`sources` with each source's label and days). Only days from WoW Forever's launch (4 Nov) to
17 Nov are kept. `--merge` dedupes: an item-day already present (the owner's scan) is never replaced; the guildmate's
file only adds days the owner did not scan. On the 9,878 item-days both scanned, the two agree (median ratio 1.00), which
confirms the same auction house. Nothing for 4 Nov; no values are interpolated. The raw SavedVariables files are not
committed. The app draws these on 1D/1W charts as separate grey points labelled "Earlier scans", never merged into the
live candles (they measure the lowest buyout, not the market price).

The guildmate's TradeSkillMaster file was checked too: its only price records are that player's own sales, purchases and
cancellations with character names (personal accounting), and its AuctionDB values come from TSM's servers (not ours to
republish), so nothing from it is used.

## ahprice.com history (separate series)

**ahprice.com** (not ahprices.com) collects auction scans from players running its free addon. The owner has the site's
permission to search and record its price history (owner, 18 Nov 2026). `collector/backfill-ahprice.ts` is a one-time,
resumable backfill through its public API only (`/api/v1/items/{id}/history`, never the HTML pages): one request every
7 seconds, a generic user agent, no personal data sent, and it stops when the site's daily allowance
(`X-Ratelimit-Remaining-Day`, 2,000 per day) gets under 60 or on any 429, then resumes from its cache the next day.
Order: every built-in watchlist item in every market first, then the most-listed items, then every other item ahprice.com
lists in that market.

Since 18 Nov 2026 it runs on GitHub Actions (`.github/workflows/ahprice-backfill.yml`, no secrets),
not on the owner's PC. Each run:
- resumes from the `backfill-state` branch: `cache.json`, plus `budget.json` with the requests per UTC day, so all
  runs share one allowance of at most 1,900 a day;
- fetches for up to 50 minutes with the same 7-second pacing and backoff;
- saves its progress;
- publishes `ext/ahprice` and `audit/coverage.json` with `collector/publish-ext.sh` (lease and retry, safe next to the
  hourly collector).

It starts from two hourly cron slots (:17 and :47) and after every finished collector run, because GitHub sometimes
skips scheduled runs. A quick `check` job starts the real job only when:
- the backfill is not done,
- today's budget is not used up,
- no progress was saved in the last 45 minutes (a manual dispatch always runs).

Only one fetch job runs at a time.

When every item is fetched it writes `done.json` and later runs do nothing.

**Pace (19 Nov 2026).** ahprice.com has no batch or multi-market history call: every call covers one item, one realm
and one faction. The cap is 2,000 calls a day per IP whatever the `days` window, so a shorter window saves nothing.
History over 30 days only lowers the per-minute limit to 10, and the 7-second pacing stays under that.

Requests never come from extra machines or IPs to get past the per-IP limit, and the backfill does not use the MCP
endpoint's separate allowance. Instead, the most useful requests go first:
- items listed on that market in Goldline's latest snapshot, most traded first;
- last, PvP Horde items the Auctionator scans already cover, and items not listed on our auction houses.

That puts the essential part at about 21 days from 19 Nov (40,264 requests), with about 9,300 deferred requests after
it. The owner decided not to ask ahprice.com for an export or a higher limit (19 Nov 2026).

ahprice groups realms into markets (US and AU together). They were matched to Goldline's houses on 18 Nov 2026 by
comparing current prices of 50 busy items (median gap 3–14%, RP Horde 29% but still the clear best):

| ahprice market | Alliance | Horde |
|---|---|---|
| us-pvp | 110 | 113 |
| us-normal | 111 | 114 |
| us-rp | 119 | 120 |
| us-rppvp | 123 | 124 |

Blackwater (neutral) houses have no match. Output on the data branch: `ext/ahprice/{house}/{itemId % 256}.json` =
`{ items: { [itemId]: [[dayIndex, lowestBuyout, quantity]] } }` (one row per day, the day's last scan, 4–17 Nov only)
and `ext/ahprice/meta.json` (label "ahprice.com (crowd-sourced addon scans)", permission, market map, coverage). The app
draws it on 1D/1W charts as purple points labelled "ahprice.com", separate from Goldline's own data and from the
Auctionator seed.

Not used: TSM's AppHelper data (TSM's own data, not ours to republish) and third-party sites such as timesaver.gg or
ahprices.com (would need their permission).

## Permissions on record

| Source | Permission | Date | Used for |
|---|---|---|---|
| Blizzard Game Data API | API terms | — | Goldline's own hourly snapshots (since 18 Nov 2026) |
| ahprice.com | Owner has the site's permission | 18 Nov 2026 | Daily lowest buyouts since launch (ext/ahprice) |
| AHledger (ahledger.com) | Owner has AHledger's permission to use the information under the Goldline brand | 19 Nov 2026 | Daily median and lowest buyout since launch (ext/ahledger) |
| AHledger API keys | AHledger allows the owner extra API keys (19 Nov 2026). Keys on one account share one limit, and the limit is 300 a minute per address, so the backfill uses at most one key and one runner | 19 Nov 2026 | Optional `AHLEDGER_API_KEY` secret (never printed) |
| wow.gg (Oves Group, LLC) | Owner has wow.gg's permission | 19 Nov 2026 | Not collected yet (see below) |
| Booty Bay Broker (bootybaybroker.com) | Owner has Booty Bay Broker's permission | 19 Nov 2026 | Not collected yet (see below) |
| TradeSkillMaster public files | Public data, credit required: "Pricing data from TradeSkillMaster" | — | Realm market values (tsm/), credited in the app |
| Auctionator scans (owner and a guildmate) | Their own scans | 18 Nov 2026 | PvP Horde, 5–17 Nov (seed/) |

**Owner decision (19 Nov 2026):** everything is shown under the Goldline brand as one price history, with no
per-source labels in the app or the store listing. The sources stay recorded here, and in the internal `sources` bit
mask of every merged row, so a permission change can be honoured: drop the source's folder, re-run
`merge-history.ts` and `indexes.ts`. TSM keeps its credit line, which its terms require.

**wow.gg and Booty Bay Broker are not collected yet.** Both serve their price history only from `/api/` paths that
their robots.txt disallows, and Booty Bay Broker also sits behind a Cloudflare bot check on some pages. The agent's
permission rules refused those requests even with the owner's word. To add them, either:
- the operators provide an export or an API key, which is best (Booty Bay Broker has the only Blackwater history); or
- the owner allows those hosts for the agent explicitly.

## AHledger history (ext/ahledger)

`collector/backfill-ahledger.ts` (GitHub Actions, `ahledger-backfill.yml`, twice an hour) asks
`GET api.ahledger.com/v1/prices/{market}/{item}?range=90d` for every item in each market's price table (8 US faction
markets, about 44,600 requests).
- **Rate:** one runner at a time and one shared pacer, at about 280 requests a minute with two in flight. That is under AHledger's 300 a minute per address, with or without a key. It honours 429/503 Retry-After.
- **What it asks for:** only what is missing (cached refs are never asked again), and only items with a price in AHledger's price table for that market.
- **State:** the cache lives on the `ahledger-state` branch, and nothing is asked twice.
- **Output:** `ext/ahledger/{house}/{item % 256}.json` = `{ items: { id: [[day, median, min, quantity]] } }`.
- **Coverage:** daily points start on 5 Nov 2026, and Blackwater has no AHledger market.
- **Deadline:** from 10 Dec 2026 the 90-day range needs AHledger's commercial licence, so the backfill must finish before then. It takes about 5 hours.

## Merged early history (early/)

`collector/merge-history.ts` writes one row per item, house and UTC day for the days before Goldline's own
collection covered the item: `early/{house}/{item % 256}.json` = `{ items: { id: [[day, market, min, quantity,
sources]] } }`.
- **Own data wins:** days the collector covers are left out.
- **Merging:** otherwise the value is the median of the sources that saw the item that day.
  - market: AHledger's median and TSM's market value, or the lowest buyouts when no source has a market value.
  - min: AHledger, ahprice.com, Auctionator and TSM lowest buyouts.
- **No gap filling:** nothing is interpolated.
- **Sources mask:** `sources` = 1 AHledger, 2 ahprice.com, 4 Auctionator scans, 8 TSM. Internal only.
- **When it runs:** after every backfill publish (AHledger and ahprice), with the indexes recomputed right after.

In the app, `loadHistory` reads `early/` with `h2/`, and `earlyCandles` turns the rows into daily candles:
- the body runs from the previous day's value to this day's;
- the low wick is the day's real lowest buyout;
- there is no invented high.

## Estimated sales

The collector keeps the previous snapshot's auction IDs in `state/` next to the data (gitignored, cached between GitHub
Actions runs, never published). An auction that disappears although its shortest possible remaining time was longer than the gap between snapshots
(`LONG` = 2+ h for the usual 1-hour gap, `VERY_LONG` = 12+ h after a missed hour) is counted as sold, and a commodity stack that shrank counts the missing quantity. Cancellations look the same, so this is an
estimate; auctions with less time left are ignored because they may simply have expired.

Since 3 December 2026 (audit W3, W4) sales are never invented or lost by a failed run:
- a house is stored only when both of Blizzard's lists (item auctions and commodities) answered; with one missing,
  every auction on it used to count as sold. The house is tried again at the next run;
- when a house's auction count falls under half of the previous snapshot's, its prices are stored with sales unknown;
- the new auction state waits in `state/pending/` and moves to `state/` only once the prices are published
  (`collector/publish.sh`). A retry, or the next run after a run that died, counts the snapshot's sales again from the
  old state; and storing the same hour again without a count keeps the count already stored.

## Filled hours (late November to 2 December 2026)

Hours the collector missed were filled from another source's hourly history (`collector/backfill-gaps.ts`,
`merge-gaps.ts`; which hours, privately in `state/provenance/filled.json`). Those rows have no sales and their market
value was the source's median, which runs well above ours: on 3 Dec, 28 to 30% of filled rows on the PvP and Normal
houses were more than 25% above our nearest own hour (2.4 to 2.6% between two of our own hours). Since 3 Dec
(`collector/rescale-filled.ts`, once) a filled hour's market value is its lowest buyout times the item's own usual ratio
of market to lowest buyout (median over our own hours, 1 to 1.25), never above the source's median and at most twice
our own median within 24 hours (`store.ts`, `filledMarket`). Its day candles, `latest/`, the recaps covering it and the
index reviews priced from it were rebuilt; `merge-gaps.ts` applies the same rule to any later fill.

## Known limits

- Goldline's own hourly history starts on 18 November 2026, 02:00 UTC (Blizzard publishes only the current snapshot);
  earlier days come only from the Auctionator scans and ahprice.com (below).
- Listings, not sales: "volume" is the quantity listed.
- Gear with random suffixes ("of the Eagle") shares one item ID, so its prices mix variants. Explore leaves gear
  out of deals and flips.

## Catalogue audit and coverage (18 Nov 2026)

`collector/audit-catalog.ts` compares items.json with every item ID Goldline can see. The sources are:
- the history of every house (h2/),
- the Auctionator seed,
- the ahprice.com series and its per-market price exports,
- the item IDs in the guildmate's TSM trade logs (IDs only).

Missing items are filled from Blizzard's static data, in this order: static-forever, static-classic1x, static-classic,
then retail. Some items are WoW Forever's own new ones (IDs above 200,000) that Blizzard does not list yet. They get:
- their English name from the ahprice.com export,
- no icon (the app shows a fallback glyph),
- class -1, so they appear under Browse > Other.

The summary is `audit/catalog.json` on the data branch.

`collector/coverage.ts` writes `audit/coverage.json`, refreshed with every ahprice.com publish. For every house and item
it holds:
- the first and last day with a real price since 4 Nov,
- the covered and missing days,
- the sources: 1 = Goldline, 2 = Auctionator scans, 4 = ahprice.com.

Not obtainable:
- anything before 5 Nov: no source has 4 Nov, launch day;
- the Blackwater (neutral) houses before 18 Nov: no source covers them;
- days nobody scanned.

The ahprice.com backfill covers every item it lists. That is about 50,000 item-market requests at 1,900 a day (the
site's limit is 2,000), so roughly four weeks from 18 Nov, most-listed items first.

**Collector watchdog (19 Nov 2026).** GitHub sometimes skips the collector's schedule for hours on this repository
(none ran from 03:52 to 10:22 UTC on 19 Nov). So the collector now has four hourly slots (:05, :20, :35, :50). The
ahprice.com backfill workflow's quick check job, which several triggers start, also starts a collector run when
`meta.json` on the data branch is more than 75 minutes old and no collector run is queued or running. An extra
collector run that finds an already stored snapshot skips it.

## TradeSkillMaster data (separate series)

The owner has permission to use TradeSkillMaster's online data for prices and markets (owner, 19 Nov 2026).
`collector/tsm.ts` reads TSM's **public pricing files** (https://tradeskillmaster.com/public-data). They are free, need
no API key and have no scraping. Their terms are followed:
- credit "Pricing data from TradeSkillMaster" with a link, shown in the app wherever TSM numbers appear;
- each file is downloaded at most once per update, so at most every 3 hours;
- the series is never presented as Goldline's own.

| File | Content | Updated |
|---|---|---|
| `forever/us/realm/<slug>/items.csv` | market value, min buyout, recent, historical (60-day) | every few hours |
| `forever/us/region/items.csv` | market value, historical, average sale price, sale rate, sold per day | daily |

The realm slugs map to our houses:

| TSM realm | Alliance | Horde |
|---|---|---|
| pvp | 110 | 113 |
| normal | 111 | 114 |
| roleplay | 119 | 120 |
| roleplay-pvp | 123 | 124 |

TSM has no Blackwater (neutral) houses, and its files hold only current values (plus the 60-day "historical"
average). So TSM cannot fill past gaps, and its daily history (`tsm/<house>/<shard>.json`) starts when Goldline began
recording it (19 Nov 2026). Region data is in `tsm/region/`.

The app shows a TradeSkillMaster card on each item page and TSM's daily market value as a dashed line on daily
charts.

Cross-check on 19 Nov (about 7,000 items per house): TSM's market value is about 10–14% higher than ours for the
median item (ratio p10 0.66–0.77, p90 1.93–2.06), and about half of items are within -20% to +25%. This is expected,
because TSM averages over 14 days of scans and a wider slice of listings, while ours is the current snapshot's robust
low. The two are shown side by side, never blended.

The indexes are described in `docs/INDEXES.md`.

**Collector relay (19 Nov 2026).** GitHub stopped firing this repository's scheduled runs for hours at a time: none
from 03:52 to 10:22 UTC, and again after 10:22. Each collector run now collects four times, 15 minutes apart (about 50
minutes), then starts the next run itself with `workflow_dispatch`, which a workflow's own token may do. The cron
slots and the backfill workflow's stale-data check only restart the relay if it ever breaks.

**Freshness note (19 Nov 2026).** raw.githubusercontent.com caches each file for up to 5 minutes and ignores the
`?t=` query, so the app can see new prices up to 5 minutes after they are published. The live countdown in the app
allows for that delay. Update manifests come from GitHub release downloads, which this cache does not affect.

## 0.12 (20 Nov 2026): one series, hourly change, flipper numbers, clean indexes

- **One price series per item.** Goldline's own hourly snapshots win. Before them the merged history (`early/`, `early-h/`)
  fills in, with no source labels in the app. AHLedger's "median" covers every listing (typically 1.5x the lowest buyout;
  ours is within 5% of it for 90% of items), so its market value is capped at 1.25x the day's lowest buyout
  (`AHL_MARKET_CAP`, merge-history.ts) and at 1.1x the hour's lowest buyout for early hourly prices (`EARLY_HOUR_CAP`,
  src/data/series.ts). TSM values feed the merged days and stand in for the current price when we have no snapshot. The
  TSM credit their terms require stays as one link: "Includes data from TradeSkillMaster".
- **`latest/{house}.json` rows** gain two fields: `[7]` the market at the previous snapshot (at most 3 h earlier, 0 =
  unknown), which drives the 1h change, and `[8]` the average estimated sold per day over 7 days (-1 = unknown).
- **Sold out (December 2026, audit M4):** an item listed at the previous snapshot with no auction left in this one gets
  one hourly row with nothing listed, `[hour, lastMin, lastMarket, 0, 0, sold]`: its last prices carried over and the
  sales counted for it (they used to be dropped). Only when that snapshot's sales are counted. Its `latest/` row then
  shows `listed` 0 (the app says "Sold out" and fires no alert or deal on it) until it is listed again or 3 days pass.

**Filled hours (since 2 December 2026, owner's request).**
- **What:** the hours our collector missed between 24 November and 2 December 2026 were filled from a permitted hourly price history.
- **How:** see `collector/backfill-gaps.ts` (only our missing hours, within that history's 7 days). It writes `fill/`, and `collector/merge-gaps.ts` adds those rows to `h2/` as ordinary rows: `[hour, min, market, quantity, auctions, null]`, with sales unknown.
- **Rules:**
  - only hours where the house has no snapshot of ours;
  - our own hours are never touched, and nothing is interpolated.
- **Provenance:** every recorded price is published as a Goblin Ledger price.
  - Where a row came from is kept only in the collector's private `state/provenance/` (never published): the filled hours per house, the source files, the earlier history's source bits, and the raw source folders.
  - This lets a source be removed if a permission changes. See `collector/private-provenance.ts`.

**`history/` (v1 layout) is frozen since 2 December 2026:** every app since 0.3.0 reads `h2/`; writing both doubled the collector's writes and push. Its files hold the prices as they were on 2 December and are kept exactly as they are: the owner's decision (5 December 2026) is that no price data is deleted, so the 3 December audit's S8 ("delete `history/`") is not done. Nothing writes to it (`collector/collect.ts`), the daily backup skips it (`collector/backup.sh`), R2 does not hold it, and the app only falls back to it when an `h2/` file cannot be read (`src/data/live.ts` `loadHistory`).

**Blizzard's refresh cadence (since 28 November 2026).** Blizzard stopped refreshing WoW Forever's auction houses every hour: refreshes now come every few hours, and some nights not at all. Sales are estimated between two snapshots up to 12 hours apart (before: 2 hours). Across a gap longer than 2 hours only auctions with 12+ hours left (VERY_LONG) count, so sales are undercounted rather than invented. `[6]` and `[8]` are scaled to 24 hours of coverage. Sales between 28 November and 1 December 2026 were never counted (the 2-hour limit) and cannot be recovered: the auction lists they would need are not kept.
- **Indexes, method 3** (`METHOD` in collector/indexes.ts). Base prices are the base day's median. One item counts as at most x3 or /3 of its base. Each item's hourly
  price is the median of its last 7 hours. Items without a catalog class (gear) are left out of Goldline 100. An index
  needs 5 liquid items in a house. Stored files from method 1 are rebuilt from h2/ on the next run.
- **Charts.** Estimated 1H/4H stretches are a faded straight line between the known prices. Days need at least half
  their hours covered for real early candles. More than ~140 bars in view draw as a line. Times and day boundaries use the
  device time zone, or the one picked in Settings.

## 0.13 (20 Nov 2026): crafting cost and profitable recipes

- **Recipes** come from Blizzard's Game Data API for WoW Forever (`static-forever` namespace: profession → skill tier →
  recipe). `collector/build-recipes.ts` writes `src/data/recipes.json` (2,310 recipes that make an item, 583 reagents),
  which ships with the app. Rerun it after a game patch. Enchantments (no crafted item) are left out.
- **Reagent prices**: the auction price in the chosen field (market or lowest buyout). Reagents sold by merchants
  (`VENDOR_REAGENTS`: vials, threads, dyes, flux, salt, spices, stocks, rods, drinks...) cost Blizzard's merchant price,
  or the auction price when that is lower. A reagent with no price makes the material cost unknown: it is never shown
  as a partial total.
- **Material cost per item** = sum of quantity × unit price / average number made. When several recipes make the item,
  the cheapest complete one is used.
- **Chart**: a dashed teal line (Mats) per candle, from each reagent's close at that candle (last close within 3 days).
  It can be switched off in the indicators sheet. **Crafting card**: reagents, material cost, sell price after the house
  cut, craft profit (copper and % of the material cost). Deposits are not included; cooldowns have their own list
  (Explore → Markets → Cooldowns, [INDEXES.md](INDEXES.md#cooldown-crafts-index)).
- **Explore → Markets → Crafts**: recipes ranked by profit per item in the current house (crafted item with at least 2
  auctions, every reagent priced, margins over 1,000% left out as thin markets), filterable by profession.

## 0.13.1 (20 Nov 2026): item and index audit

Checked against every house's snapshot of 20 Nov 19:00 UTC (7,697 items listed) and Blizzard's static-forever data:

- **Catalog**: every listed item is in items.json. 300 rows have no Blizzard class (WoW Forever drops and quest gear that
  Blizzard's API does not serve yet, 404 in static-forever and static-classic1x): they stay under "Other" and out of
  indexes, deals and flips until the API has them. The collector now also names every recipe reagent and crafted item
  (1,106 were missing), so the Crafting card and search show names before an item is first listed.
- **Watchlists** (list version 3, appended once to saved lists): WoW Forever goods (Fel Hide and Leather, Pristine Hide
  and Scale, Heavy Thorium Ore, Torbernite, Pyrite, Demonsage, Marefoil, Rosecap, Magenta Dye, Sulfuric Acid,
  Sandpaper, Mote of Magic, Luminous Residue, Forever elixirs, teas, steaks and healing potions) and the most traded
  classic goods no list had. New lists: **Crates & writs** (Waylaid Crates, Sealed Writs) and **Camp & stations**
  (campfire kits, tents, workstations). Every built-in item is listed and sold in at least one big house.
- **Indexes**: method 3 in all 12 houses, base 19 Nov (base 100 linked to launch), last value 20 Nov 19:00 UTC. Baskets
  already hold Forever items (Death Lotus, Frilled Lichen, Stranglevine, Legionite Bar, Pristine Scale, Fel Crystal,
  Sage's Tea). Small Blackwater houses 121 and 125 have no Enchanting/Elementals (and 121 no Raid prep) index: fewer than
  5 traded items. New items enter baskets at the monthly rebalance.

## Sales estimates and how they compare with TSM (11 Dec 2026)

Blizzard's API has no sales: `collector/store.ts` `estimateSold` compares each snapshot with the previous one.
- An auction gone while it still had time left counts as sold; one that could have expired does not; a smaller stack
  counts its missing units (a cancel always removes a whole auction, so a partial drop is a purchase).
- **Repost filter (1.6):** an auction gone while a new auction of the same item and quantity appeared is taken as
  cancelled and posted again (one new auction cancels out at most one gone one), not sold. The collector log prints the
  units filtered per house. Before it, cancel-and-repost churn showed Runecloth at ~84k "sold" a day against ~14k listed.
- Gaps over 12 hours and half-empty answers count no sales. All of this errs low rather than high.

TradeSkillMaster, checked 11 Dec 2026 against its support pages:
- **DBRegionSoldPerDay / DBRegionSaleRate** come from TSM users' own accounting of real sales, averaged per auction house
  across the region. Sale Rate is sales per posting (0.4 = 40% of postings sell). Sites such as Saddlebag Exchange reuse
  TSM's soldPerDay. We cannot use that data (the owner stopped all TSM fetching on 22 Nov 2026), so ours is a
  per-house snapshot estimate. Our "Sell-through" is sold / (sold + listed now), not TSM's Sale Rate.
- **DBMarket**: lowest 30% of auctions, cut at a 20% price jump past 15%, drop points beyond 1.5 standard deviations,
  average; then a 14-day weighted average with a half-life of about 2 days. Our market value is the robust formula
  above (backtested against a TSM-style formula, fooled far less by one cheap listing), per snapshot, by quantity; our
  "7-day avg" is a plain average of the hourly market values. Intentional differences.

## Item names, tooltips and recipes from the game's own tables (17 Dec 2026)

**Problem.** Item names, icons and tooltips came only from Blizzard's item API (`/data/wow/item`, static-forever,
classic1x as fallback). On 17 Dec 2026, of the 7,949 items listed on the US houses, 22 had no name at all and 297 had
only a name (filled from ahprice.com by `audit-catalog.ts --fill`): no icon, class, stats or tooltip. Nearly all are
WoW Forever's new items (ids 216xxx to 288xxx), which the API does not serve. Where the API does have an item it lags
the game's hotfixes: against an auction addon's item cache from the live client (build 71427, 4,618 items) the API had
11 wrong qualities and 4 wrong names (the tables none), and matched 4,244 vendor prices to the tables' 4,326; on 598
known recipes it had 34 wrong reagent lists (Forever lowered many counts) and one recipe missing.

**Source.** wago.tools exports every WoW Forever client table with Blizzard's hotfixes applied
(`https://wago.tools/db2/<Table>/csv?build=<build>&useHotfixes=1`, `&locale=frFR` for French). Those matched the live
client on 100% of names, qualities and recipe reagents (the cache's vendor prices disagree with both sources on about
6% of items, probably random-suffix gear). French hotfix rows are not exported, so a new item's French name
stays English until Blizzard's API has it.

**Steps (US run, collector/publish.sh).**
- `collector/game-items.ts` (about 20 s, once a day or when the build changes): downloads the tables and writes
  `state/game-items.json` (private) with each item's names, quality, class, icon, levels, vendor prices, stats (item
  level budget × the item's percentages), armour, melee damage and Use/Equip/Chance on hit texts.
- `collector/game-apply.ts` (under a second, every run): adds listed items Blizzard does not know, completes name-only
  rows, and corrects names, quality, vendor prices, required level, armour, stats, melee damage and changed effect texts
  in `items.json` and `tip/` (`correctCatalogRow`, `correctTip` in `collector/game-tables.ts`, where the rules are).
  Tooltips built from the tables carry `g: 1`; collect.ts asks Blizzard for 60 of them a run and keeps Blizzard's once it
  has one (it adds durability, sets and sockets). Other regions get the catalog part (`--catalog-only`).
- Checks before merging (17 Dec data): the stat formula gave Blizzard's numbers on 2,296 of 2,372 unchanged items (the
  rest within 1, where Blizzard's number is kept), armour on 4,087 of 4,175 and melee damage on 655 of 672.
- Recipes: `collector/build-recipes-wago.ts` rebuilds `src/data/recipes.json` from SkillLineAbility, SpellEffect and
  SpellReagents (run after a patch; it ships with the app). 17 Dec: 8 new recipes, 212 with other reagents, 639 of 639
  known recipes now match the game.
  Since 21 Dec it also reads SpellCooldowns, SpellCategories and SpellCategory and writes
  `cooldowns: { recipeId: [seconds, sharedGroup] }`: 14 recipes on build 1.60.1.71427 (ten transmutes sharing one
  cooldown of 23 or 47 hours, Iron to Gold and Mithril to Truesilver at 1 hour each, Mooncloth at 95 hours, Refined
  Scale of Onyxia at 2 hours in the transmute group). The run prints the list for review.

**New items** need no list: any item that appears on an auction house is in that run's catalog, from Blizzard's API or
from the tables.

## Level up calculator data (26 Dec 2026)

`src/data/leveling.json` (loaded only by Explore > Markets > Level up): one row per recipe that can still raise a skill,
`[id, profession, crafted item (0 = enchant), made, yellow, grey, skill to learn, source, reagents, recipe items, merchant pays, English name, French name]`.
`id` is the recipe id of `recipes.json`, or minus the spell id for an enchant. Sources: `A` with the profession, `T` trainer, `X` trainer
of one specialization, `V` merchant for gold, `F` merchant for Merchant's Favor, `Q` quest, `?` loot or not known. Recipe items:
`[item, skill it asks for, merchant price (0 = none known), flags: 1 binds when picked up, 2 one specialization only]`.

Rebuild after a patch, after `collector/build-recipes-wago.ts` (a test fails when the two files disagree):

```bash
node collector/build-leveling.ts --recipes ../Guilded/data/recipes/recipes.csv --data ../wow-trading-data
```

- `recipes.csv` is the Guilded repository's extract of the same game tables: it gives the yellow and grey skill and the enchants.
- `--data` is a checkout of the `data` branch: `items.json` and `tip/` hold the recipe items and the skill they ask for.
- `collector/recipe-sources.txt` says how recipes are learned (Warcraft Wiki, community data, CC BY-SA 4.0). A name that matches
  no recipe, or a skill at or above the recipe's grey skill, is printed and left out.
- Mining's rows are its smelts that still give points (copper to gold bars); the builder leaves out those that are grey as soon as
  they can be learned.
- `src/data/gathering.ts` (kept by hand) holds the guides for Mining, Herbalism, Skinning and Fishing: skills per vein and herb,
  zones, beasts and lures, each with its source in the file's head.
- The merchant price of a recipe is Blizzard's purchase price, used only where the source list says a merchant sells it.

Checks on 26 Dec 2026: 715 of 767 recipe items matched one recipe by name alone; the route's craft counts agree with
players' WoW Forever guides (Rough Sharpening Stone 1 to 30: about 32 there, 33 here).
