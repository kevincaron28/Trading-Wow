# In-game addon: replace TSM for the owner's daily AH routine (roadmap, not started)

Owner request, 6 December 2026: the brand (today "Goblin Ledger", name under review because Utilia's
"Goblin Ledger - WoW AH Tracker" is already on Play) will also become a **WoW Forever addon**. Goal: replace
TradeSkillMaster for the owner's own gold making so the daily routine is done **quickly and efficiently**, with
**price graphs in game**.

## What it must cover

1. **Groups** – items organised in nested groups (import the owner's current TSM groups once, see "Migration").
2. **Operations** per group – posting (min / normal / max price, stack and post caps, undercut, duration),
   cancelling, shopping/sniping, crafting (queue by profit), mailing and vendoring.
3. **Custom prices** – a small price-source language: our own market value, sold rate, min buyout, regional
   values from the app's data, vendor price, crafting cost, plus `min()`, `max()`, `avg()`, percentages
   (e.g. `max(80% dbmarket, 120% crafting)`). Original implementation; never copy TSM code or data.
4. **Daily routine in one flow** – a checklist window: collect mail -> cancel scan -> post scan -> restock
   shopping list -> craft queue -> mail to alts -> vendor junk. One button per step, progress and gold totals.
5. **Graphs in game** – price history sparkline / candles on item tooltips and in a chart window, using the
   same history the phone app shows (1D / 1W / 1M).
6. **Ledger** – sales, purchases, expired and cancelled auctions, profit per group and per day.

## How data gets into the game

Addons cannot reach the internet. Price history and regional values must be written into the addon's
saved data by a desktop helper (the TSM AppHelper pattern), refreshed from our R2 data before the owner
logs in. Options to decide: a small Windows helper of its own, or a module of an existing companion.
The addon's own AH scans feed back into the collector only if the owner opts in.

## Constraints

- WoW Forever only (same as the app). Secure/protected actions (posting, buying, cancelling) need a hardware
  click per action, like every AH addon; design the routine around one key or button press per action.
- Original code, names and art; no TSM, Auctionator or Auctioneer code or data. Third-party data sources keep
  the rules in `docs/MONETIZATION_PLAN.md` and the owner's permissions record.
- Money always shown as g s c (never po/pa/pc), also in French.

## Migration

Read the owner's TSM groups and operations once (export string or SavedVariables) and convert them to
our format, so the switch is one evening, not a rebuild.

## Order (proposal)

1. Price data import + tooltip graphs (read-only, safest first win).
2. Groups + custom price sources.
3. Post / cancel scans with operations.
4. Shopping, crafting queue, mailing, vendoring.
5. Daily routine window and ledger.
6. TSM import.

Status: roadmap only. Name follows the rename decision for the app.
