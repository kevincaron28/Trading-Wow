import { useMemo, useState } from "preact/hooks";
import { deals, findFlips, mostListed, topMovers } from "../lib/explore";
import { t, type MessageKey, loc, localeOf, colon } from "../lib/i18n";
import { change24h, houseCut, salesPerDay, type Quote } from "../lib/quotes";
import { SALES_STEPS, loadFilters, saveFilters, type MoneyFilters } from "../app/filters";
import { houseId, openChart, setState, useStore, type Faction } from "../app/store";
import { clearCache } from "../data/live";
import { PullToRefresh } from "./PullToRefresh";
import { bumpRefresh, useCatalog, useHistories, useMeta, useQuotes, useRecipes } from "./data";
import { PROFESSIONS, craftGoldPerDay, profitableCrafts, type CraftSort } from "../lib/crafting";
import { bestCooldown, cooldownCrafts, cooldownHours, type CooldownRow } from "../lib/cooldowns";
import { RAIDS, basketGear, basketItems, basketPrice, cheapestHour, type Raid } from "../lib/raids";
import { BUILT_IN_WATCHLISTS } from "../data/watchlists";
import { activeZone } from "../lib/time";
import { campRows, type CampRow } from "../lib/camp";
import { CAMP } from "../data/camp";
import { ChangePill, ErrorMsg, ItemIcon, Loading, Money, formatPct } from "./parts";
import { HouseBadge } from "./WatchlistScreen";
import { BrowseView } from "./BrowseView";
import { lazyScreen } from "./lazy";

const IndexesView = lazyScreen(() => import("./IndexesView").then((m) => m.IndexesView));
const LevelUpView = lazyScreen(() => import("./LevelUpView").then((m) => m.LevelUpView));

type View = "gainers" | "losers" | "topSellers" | "mostListed" | "deals" | "flips" | "crafts" | "levelUp" | "cooldowns" | "camp" | "raids";
const VIEWS: View[] = ["gainers", "losers", "topSellers", "mostListed", "deals", "flips", "crafts", "levelUp", "cooldowns", "camp", "raids"];
/** The built-in Raid consumables list as shipped: every raid basket starts from it (ROADMAP F3). */
const RAID_LIST = BUILT_IN_WATCHLISTS.find((w) => w.id === "raid")?.items ?? [];
/** Professions offered as filters on Profitable crafts (the ones whose recipes make tradable items). */
const CRAFT_PROFESSIONS = [171, 164, 185, 333, 202, 129, 165, 186, 197];
/** Item class of recipes, patterns, plans, formulas and schematics. */
const RECIPE_CLASS = 9;
/** Browse (every item by category) or Markets (movers, deals, flips); kept while the app runs. */
let rememberedMode: "browse" | "markets" | "indexes" = "browse";
let rememberedView: View = "gainers";

/** Open Explore on one mode (and one Markets list), e.g. from the overview's "See all" links. */
export function openExplore(mode: "browse" | "markets" | "indexes", view?: View): void {
  rememberedMode = mode;
  if (view) rememberedView = view;
  setState({ tab: "explore" });
}

export function ExploreScreen() {
  const s = useStore();
  const [view, setViewState] = useState<View>(rememberedView);
  const setView = (v: View) => { rememberedView = v; setViewState(v); };
  const [mode, setModeState] = useState(rememberedMode);
  const setMode = (m: "browse" | "markets" | "indexes") => { rememberedMode = m; setModeState(m); };
  const house = houseId(s);
  const quotes = useQuotes(house);
  const catalog = useCatalog();
  const meta = useMeta();
  const [filters, setFiltersState] = useState(loadFilters);
  const setFilters = (patch: Partial<MoneyFilters>) => { const next = { ...filters, ...patch }; saveFilters(next); setFiltersState(next); };
  // Flip finder: your faction house <-> the neutral house (both reachable by one character).
  const [reverse, setReverse] = useState(false);
  const own: Faction = s.faction === "blackwater" ? "horde" : s.faction;
  const buyFaction: Faction = reverse ? "blackwater" : own;
  const sellFaction: Faction = reverse ? own : "blackwater";
  const buyQuotes = useQuotes(houseId(s, buyFaction));
  const sellQuotes = useQuotes(houseId(s, sellFaction));

  // Gear carries random stat suffixes ("of the Eagle") that share one item ID, so its prices mix
  // different items: keep it out of deals and flips.
  const isGear = (id: number) => {
    const c = catalog.data?.get(id)?.itemClass;
    return c === 2 || c === 4 || c == null || c < 0;
  };

  // Movers only among items that really trade: thin or relisted junk swings by thousands of percent.
  const movable = (q: Quote) => q.auctions >= 3 && (q.soldPerDay ?? 0) >= 1 && !isGear(q.id);

  const list = useMemo(() => {
    const all = quotes.data ? [...quotes.data.values()] : [];
    const withHistory = all.filter((q) => q.prev24h != null && !isGear(q.id));
    switch (view) {
      case "gainers":
        return topMovers(all.filter(movable), { direction: "up", minListed: 20, limit: 500 }).filter((m) => Math.abs(m.change) <= 500).slice(0, 50).map((m) => ({ id: m.quote.id, quote: m.quote, extra: null as number | null }));
      case "losers":
        return topMovers(all.filter(movable), { direction: "down", minListed: 20, limit: 500 }).filter((m) => Math.abs(m.change) <= 500).slice(0, 50).map((m) => ({ id: m.quote.id, quote: m.quote, extra: null }));
      case "topSellers":
        return all
          .filter((q) => (q.soldPerDay ?? 0) > 0 && !isGear(q.id))
          .sort((a, b) => b.soldPerDay! * b.market - a.soldPerDay! * a.market)
          .slice(0, 50)
          .map((q) => ({ id: q.id, quote: q, extra: null as number | null }));
      case "mostListed":
        return mostListed(all, 50).map((q) => ({ id: q.id, quote: q, extra: null }));
      case "deals":
        return deals(withHistory, { minListed: 3, maxRatio: 0.7, limit: 50, minSales: filters.minSales }).map((d) => ({ id: d.quote.id, quote: d.quote, extra: d.discount }));
      default:
        return [];
    }
  }, [quotes.data, catalog.data, view, filters.minSales]);

  const flips = useMemo(() => {
    if (view !== "flips" || !buyQuotes.data || !sellQuotes.data) return [];
    const skip = (id: number) => isGear(id) || (!filters.recipes && catalog.data?.get(id)?.itemClass === RECIPE_CLASS);
    return findFlips(buyQuotes.data, sellQuotes.data, { sellCut: houseCut(sellFaction), minSales: filters.minSales, skip });
  }, [view, buyQuotes.data, sellQuotes.data, sellFaction, catalog.data, filters]);

  // Profitable crafts (0.13): cheapest recipe per item, every reagent priced, the crafted item listed.
  const recipes = useRecipes();
  const [profession, setProfession] = useState<number | null>(null);
  const [craftSort, setCraftSort] = useState<CraftSort>("profit");
  const crafts = useMemo(() => {
    if (view !== "crafts" || !recipes.data || !quotes.data) return [];
    return profitableCrafts(recipes.data, quotes.data, s.priceField, houseCut(s.faction), { profession, minAuctions: 2, maxPct: 1000, limit: 100, minSales: filters.minSales, sort: craftSort });
  }, [view, recipes.data, quotes.data, s.priceField, s.faction, profession, filters.minSales, craftSort]);

  // Cooldown Crafts index (21 Dec 2026): every craft with a cooldown, most profit per cooldown first. Tapping a row opens its
  // materials, prices and a bar graph of materials against the sale (Kevin, Dec 21: "more details ... mats prices and sell price").
  const [openCd, setOpenCd] = useState<number | null>(null);
  const cooldowns = useMemo(() => {
    if (view !== "cooldowns" || !recipes.data || !quotes.data) return { rows: [], best: null };
    const rows = cooldownCrafts(recipes.data, quotes.data, s.priceField, houseCut(s.faction));
    return { rows, best: bestCooldown(rows, quotes.data) };
  }, [view, recipes.data, quotes.data, s.priceField, s.faction]);

  // Raid night (23 Dec 2026, ROADMAP F3): one basket per raid, priced now; opening one reads its hourly history.
  const [openRaid, setOpenRaid] = useState<Raid["id"] | null>(null);
  // Camp index (23 Dec 2026, ROADMAP F7): every camp object, most profit per craft first, with its Blueprint's price.
  const [openCamp, setOpenCamp] = useState<number | null>(null);
  const camp = useMemo(() => {
    if (view !== "camp" || !recipes.data || !quotes.data) return [];
    return campRows(recipes.data, CAMP, quotes.data, s.priceField, houseCut(s.faction));
  }, [view, recipes.data, quotes.data, s.priceField, s.faction]);

  const factionName = (f: Faction) => t(s.lang, f === "blackwater" ? "blackwaterShort" : f);
  const name = (id: number) => catalog.data?.get(id)?.name[s.lang] ?? `#${id}`;
  const num = (n: number) => n.toLocaleString(localeOf(s.lang));
  /** "~12/day · 40 listed": what makes a row worth acting on. */
  const demand = (q: Quote | undefined) => {
    if (!q) return "";
    const sold = salesPerDay(q);
    return `${sold == null ? "" : `~${num(sold)}${t(s.lang, "perDayShort")} · `}${num(q.listed)} ${t(s.lang, "listedShort")}`;
  };
  // Movers and deals need yesterday's prices; with them, an empty list just means nothing qualifies right now.
  const hasHistory = useMemo(() => !!quotes.data && [...quotes.data.values()].some((q) => q.prev24h != null), [quotes.data]);
  // An empty money list is usually the sales filter: say so.
  const emptyMoney = filters.minSales > 0 ? t(s.lang, "noSalesMatch") : t(s.lang, "noResults");
  const refresh = async () => {
    clearCache();
    bumpRefresh();
    await new Promise((r) => setTimeout(r, 700));
  };

  return (
    <section class="screen">
      <header class="topbar"><h1 class="title">{t(s.lang, "tabExplore")}</h1></header>
      <div class="subbar"><HouseBadge /></div>
      <div class="mode-switch">
        <div class="seg" role="tablist">
          {(["browse", "markets", "indexes"] as const).map((m) => (
            <button type="button" role="tab" aria-selected={mode === m} class={mode === m ? "on" : ""} onClick={() => setMode(m)}>{t(s.lang, m)}</button>
          ))}
        </div>
      </div>
      {mode === "browse" ? <BrowseView /> : mode === "indexes" ? <IndexesView /> : (<>
      <div class="chips wrap" role="tablist">
        {VIEWS.map((v) => (
          <button type="button" role="tab" aria-selected={v === view} class={v === view ? "chip on" : "chip"} onClick={() => setView(v)}>{t(s.lang, v as MessageKey)}</button>
        ))}
      </div>
      {view === "deals" && <p class="hint">{t(s.lang, "dealsHint")}</p>}
      {view === "crafts" && (
        <div class="hint">
          <p>{t(s.lang, "craftsHint")}</p>
          <div class="chips small" role="tablist">
            {[null, ...CRAFT_PROFESSIONS].map((p) => (
              <button type="button" role="tab" aria-selected={p === profession} class={p === profession ? "chip on" : "chip"} onClick={() => setProfession(p)}>{p == null ? t(s.lang, "allCategories") : loc(PROFESSIONS[p]!, s.lang)}</button>
            ))}
          </div>
          <div class="filter-row" role="group" aria-label={t(s.lang, "craftSort")}>
            <span class="filter-label">{t(s.lang, "craftSort")}</span>
            {(["profit", "perDay", "margin"] as const).map((k) => (
              <button type="button" class={k === craftSort ? "chip on" : "chip"} aria-pressed={k === craftSort} onClick={() => setCraftSort(k)}>{t(s.lang, k === "profit" ? "craftSortProfit" : k === "perDay" ? "craftSortPerDay" : "craftSortMargin")}</button>
            ))}
          </div>
        </div>
      )}
      {view === "cooldowns" && <p class="hint">{t(s.lang, "cooldownsHint")}</p>}
      {view === "raids" && <p class="hint">{t(s.lang, "raidsHint")}</p>}
      {view === "camp" && <p class="hint">{t(s.lang, "campHint")}</p>}
      {view === "flips" && (
        <div class="hint">
          <p>{t(s.lang, "flipsHint")}</p>
          <button type="button" class="btn ghost" onClick={() => setReverse(!reverse)}>
            {t(s.lang, "buyIn")} {factionName(buyFaction)} → {t(s.lang, "sellIn")} {factionName(sellFaction)} ⇄
          </button>
        </div>
      )}
      {(view === "deals" || view === "flips" || view === "crafts") && (
        <div class="money-filters">
          <div class="filter-row" role="group" aria-label={t(s.lang, "minSales")}>
            <span class="filter-label">{t(s.lang, "minSales")}</span>
            {SALES_STEPS.map((n) => (
              <button type="button" class={n === filters.minSales ? "chip on" : "chip"} aria-pressed={n === filters.minSales} onClick={() => setFilters({ minSales: n })}>{n === 0 ? t(s.lang, "anySales") : `${n}+`}</button>
            ))}
          </div>
          {view === "flips" && (
            <div class="filter-row">
              <button type="button" class={filters.recipes ? "chip on" : "chip"} aria-pressed={filters.recipes} onClick={() => setFilters({ recipes: !filters.recipes })}>{t(s.lang, filters.recipes ? "recipesShown" : "recipesHidden")}</button>
            </div>
          )}
        </div>
      )}
      <PullToRefresh onRefresh={refresh}>
      {quotes.error && !quotes.data ? (
        <ErrorMsg text={t(s.lang, "loadError")} retry={bumpRefresh} retryLabel={t(s.lang, "retry")} />
      ) : !quotes.data || !catalog.data ? (
        <Loading text={t(s.lang, "loading")} />
      ) : view === "levelUp" ? (
        <LevelUpView />
      ) : view === "crafts" ? (
        <ul class="rows">
          {crafts.map((c) => (
            <li key={c.item} class="row">
              <button type="button" class="row-main" onClick={() => openChart(c.item)}>
                <ItemIcon item={catalog.data!.get(c.item)} meta={meta.data} />
                <span class="row-name">
                  <span class={`name q${catalog.data!.get(c.item)?.quality ?? 1}`}>{name(c.item)}</span>
                  <span class="sub"><Money copper={c.cost.perItem} lang={s.lang} short /> → <Money copper={c.sell} lang={s.lang} short /></span>
                  <span class="sub">{demand(quotes.data!.get(c.item))}</span>
                  {craftSort === "perDay" && <span class="sub">≈ <Money copper={craftGoldPerDay(c)} lang={s.lang} short />{t(s.lang, "perDayShort")}</span>}
                </span>
                <span class={`row-price ${c.profit >= 0 ? "up" : "down"}`}><Money copper={c.profit} lang={s.lang} short /></span>
                <span class={`pill ${c.profit >= 0 ? "up" : "down"}`}>{formatPct(c.pct, s.lang)}</span>
              </button>
            </li>
          ))}
          {crafts.length === 0 && <p class="state-msg">{recipes.data ? emptyMoney : t(s.lang, "loading")}</p>}
        </ul>
      ) : view === "cooldowns" ? (
        <ul class="rows">
          {cooldowns.rows.map((c) => (
            <li key={c.recipe.id} class={`row${c.bestInGroup ? "" : " muted-row"}${openCd === c.recipe.id ? " cd-open" : ""}`}>
              <button type="button" class="row-main no-pill" aria-expanded={openCd === c.recipe.id} onClick={() => setOpenCd(openCd === c.recipe.id ? null : c.recipe.id)}>
                <ItemIcon item={catalog.data!.get(c.item)} meta={meta.data} />
                <span class="row-name">
                  <span class={`name q${catalog.data!.get(c.item)?.quality ?? 1}`}>{name(c.item)}</span>
                  <span class="sub"><Money copper={c.cost.perCraft} lang={s.lang} short /> → <Money copper={c.sell} lang={s.lang} short /></span>
                  <span class="sub"><Money copper={c.profit} lang={s.lang} short /> {t(s.lang, "perCooldown")} · {t(s.lang, "cooldownEvery").replace("{n}", String(cooldownHours(c.seconds)))}{c.group ? ` · ${t(s.lang, "cooldownShared")}` : ""}</span>
                  {cooldowns.best === c && <span class="sub up">{t(s.lang, "cooldownWorth")}</span>}
                </span>
                <span class={`row-price ${c.perDay == null ? "" : c.perDay >= 0 ? "up" : "down"}`}><Money copper={c.perDay == null ? null : Math.round(c.perDay / 100) * 100} lang={s.lang} short /><small class="per">{t(s.lang, "perDayShort")}</small></span>
              </button>
              {openCd === c.recipe.id && <CooldownDetail row={c} cut={houseCut(s.faction)} />}
            </li>
          ))}
          {cooldowns.rows.length === 0 && <p class="state-msg">{recipes.data ? t(s.lang, "noResults") : t(s.lang, "loading")}</p>}
        </ul>
      ) : view === "raids" ? (
        <ul class="rows">
          {RAIDS.map((r) => {
            const items = basketItems(r, RAID_LIST);
            const price = basketPrice(items, quotes.data!, s.priceField);
            return (
              <li key={r.id} class={`row${openRaid === r.id ? " cd-open" : ""}`}>
                <button type="button" class="row-main no-pill no-lead" aria-expanded={openRaid === r.id} onClick={() => setOpenRaid(openRaid === r.id ? null : r.id)}>
                  <span class="row-name">
                    <span class="name">{r.name}</span>
                    <span class="sub">{t(s.lang, "raidPlayers").replace("{n}", String(r.players))}{r.fire ? ` · ${t(s.lang, "raidFireAdded")}` : ""}</span>
                    <span class="sub">{t(s.lang, "raidBasketCount").replace("{n}", String(price.priced))}{price.missing ? ` · ${t(s.lang, "raidNotListed").replace("{n}", String(price.missing))}` : ""}</span>
                  </span>
                  <span class="row-price"><Money copper={price.priced ? price.total : null} lang={s.lang} short /></span>
                </button>
                {openRaid === r.id && <RaidDetail raid={r} items={items} house={house} />}
              </li>
            );
          })}
        </ul>
      ) : view === "camp" ? (
        <ul class="rows">
          {camp.map((c) => (
            <li key={c.item} class={`row${openCamp === c.item ? " cd-open" : ""}`}>
              <button type="button" class="row-main no-pill" aria-expanded={openCamp === c.item} onClick={() => setOpenCamp(openCamp === c.item ? null : c.item)}>
                <ItemIcon item={catalog.data!.get(c.item)} meta={meta.data} />
                <span class="row-name">
                  <span class={`name q${catalog.data!.get(c.item)?.quality ?? 1}`}>{name(c.item)}</span>
                  <span class="sub"><Money copper={c.cost?.perCraft ?? null} lang={s.lang} short /> → <Money copper={c.sell} lang={s.lang} short /></span>
                  <span class="sub">{c.blueprint == null ? t(s.lang, "campNoBlueprint") : <>{t(s.lang, "campBlueprint")}{colon(s.lang)}{c.blueprintPrice == null ? t(s.lang, "notListed") : <Money copper={c.blueprintPrice} lang={s.lang} short />}</>}</span>
                </span>
                <span class={`row-price ${c.profit == null ? "" : c.profit >= 0 ? "up" : "down"}`}><Money copper={c.profit} lang={s.lang} short /></span>
              </button>
              {openCamp === c.item && <CampDetail row={c} cut={houseCut(s.faction)} />}
            </li>
          ))}
          {camp.length === 0 && <p class="state-msg">{recipes.data ? t(s.lang, "noResults") : t(s.lang, "loading")}</p>}
        </ul>
      ) : view === "flips" ? (
        <ul class="rows">
          {flips.map((f) => (
            <li key={f.id} class="row">
              <button type="button" class="row-main" onClick={() => openChart(f.id)}>
                <ItemIcon item={catalog.data!.get(f.id)} meta={meta.data} />
                <span class="row-name">
                  <span class={`name q${catalog.data!.get(f.id)?.quality ?? 1}`}>{name(f.id)}</span>
                  <span class="sub"><Money copper={f.buyPrice} lang={s.lang} short /> → <Money copper={f.sellPrice} lang={s.lang} short /></span>
                  <span class="sub">{demand(sellQuotes.data?.get(f.id))}</span>
                </span>
                <span class="row-price up"><Money copper={f.profit} lang={s.lang} short /></span>
                <span class="pill up">{formatPct(f.profitPct, s.lang)}</span>
              </button>
            </li>
          ))}
          {flips.length === 0 && <p class="state-msg">{emptyMoney}</p>}
        </ul>
      ) : (
        <ul class="rows">
          {list.map(({ id, quote, extra }) => (
            <li key={id} class="row">
              <button type="button" class="row-main" onClick={() => openChart(id)}>
                <ItemIcon item={catalog.data!.get(id)} meta={meta.data} />
                <span class="row-name">
                  <span class={`name q${catalog.data!.get(id)?.quality ?? 1}`}>{name(id)}</span>
                  {view === "deals" ? (<>
                    <span class="sub">{t(s.lang, "avg7dShort")} <Money copper={quote.avg7d} lang={s.lang} short /></span>
                    <span class="sub">{demand(quote)}</span>
                  </>) : (
                    <span class="sub">{view === "topSellers" ? `${t(s.lang, "soldDay")}${colon(s.lang)}${num(quote.soldPerDay ?? 0)}` : `${num(quote.listed)} ${t(s.lang, "listedShort")} · ${quote.auctions} ${t(s.lang, "auctionsShort")}`}</span>
                  )}
                </span>
                <span class="row-price"><Money copper={view === "deals" ? quote.min : quote[s.priceField]} lang={s.lang} short /></span>
                {extra != null ? <span class="pill down">-{formatPct(extra, s.lang, false)}</span> : <ChangePill pct={change24h(quote)} abs={quote.prev24h ? quote.market - quote.prev24h : null} mode={s.changeMode} lang={s.lang} />}
              </button>
            </li>
          ))}
          {list.length === 0 && <p class="state-msg">{view === "deals" && filters.minSales > 0 ? emptyMoney : view === "gainers" || view === "losers" || view === "deals" || view === "topSellers" ? t(s.lang, hasHistory ? "nothingNow" : "needsHistory") : t(s.lang, "noResults")}</p>}
        </ul>
      )}
      </PullToRefresh>
      </>)}
    </section>
  );
}

/**
 * One cooldown craft opened in the Cooldowns list: each material with its unit price and total, a bar graph of the
 * material cost against what the output sells for after the house cut, the profit, and a link to the price chart (which
 * draws the material cost as its dashed Mats line).
 */
function CooldownDetail({ row, cut }: { row: CooldownRow; cut: number }) {
  const s = useStore();
  const catalog = useCatalog();
  const meta = useMeta();
  const cost = row.cost.perCraft;
  const out = row.sell == null ? null : Math.round(row.sell * row.recipe.makes * (1 - cut));
  const top = Math.max(cost ?? 0, out ?? 0, 1);
  const bar = (v: number | null, cls: string, label: string) => (
    <div class="cd-bar">
      <span class="cd-bar-label">{label}</span>
      <span class="cd-bar-track"><span class={`cd-bar-fill ${cls}`} style={{ width: `${v == null ? 0 : Math.max(2, (v / top) * 100)}%` }} /></span>
      <span class="cd-bar-value"><Money copper={v} lang={s.lang} short /></span>
    </div>
  );
  return (
    <div class="craft-card cd-detail">
      <p class="sheet-label">{t(s.lang, "cooldownEvery").replace("{n}", String(cooldownHours(row.seconds)))}{row.group ? ` · ${t(s.lang, "cooldownShared")}` : ""}</p>
      <ul class="reagents">
        {row.cost.reagents.map((r) => (
          <li key={r.id}>
            <button type="button" class="reagent" onClick={() => openChart(r.id)}>
              <ItemIcon item={catalog.data?.get(r.id)} meta={meta.data} size={20} />
              <span class="reagent-name">{r.qty} × {catalog.data?.get(r.id)?.name[s.lang] ?? `#${r.id}`}{r.source === "vendor" ? <span class="tag">{t(s.lang, "vendorTag")}</span> : null}</span>
              <span class="reagent-price">{r.unit == null ? <span class="muted">{t(s.lang, "noPrice")}</span> : <>{r.qty > 1 ? <span class="muted"><Money copper={r.unit} lang={s.lang} short /> · </span> : null}<Money copper={r.total} lang={s.lang} short /></>}</span>
            </button>
          </li>
        ))}
      </ul>
      <div class="cd-bars" role="img" aria-label={`${t(s.lang, "materialCost")} / ${t(s.lang, "sellAfterCut")}`}>
        {bar(cost, "mats", t(s.lang, "materialCost"))}
        {bar(out, "sell", t(s.lang, "sellAfterCut"))}
      </div>
      <dl class="stats">
        <div><dt>{t(s.lang, "cooldownSells")}</dt><dd><Money copper={row.sell} lang={s.lang} /></dd></div>
        <div><dt>{t(s.lang, "craftProfit")} ({t(s.lang, "perCooldown")})</dt><dd class={row.profit == null ? "" : row.profit >= 0 ? "up" : "down"}><Money copper={row.profit} lang={s.lang} short />{row.pct != null ? ` (${formatPct(row.pct, s.lang)})` : ""}</dd></div>
        <div><dt>{t(s.lang, "craftSortPerDay")}</dt><dd class={row.perDay == null ? "" : row.perDay >= 0 ? "up" : "down"}><Money copper={row.perDay} lang={s.lang} short /></dd></div>
        <div><dt>{t(s.lang, "soldDay")}</dt><dd>{row.soldPerDay == null ? "–" : `~${Math.round(row.soldPerDay).toLocaleString(localeOf(s.lang))}`}</dd></div>
      </dl>
      <button type="button" class="btn ghost" onClick={() => openChart(row.item)}>{t(s.lang, "cooldownChart")}</button>
    </div>
  );
}

/**
 * One raid basket opened in Raid night: the cheapest hour of the raid week before reset (from the items' hourly
 * history), the basket's items, and for Onyxia's Lair the fire resistance gear listed now.
 */
function RaidDetail({ raid, items, house }: { raid: Raid; items: number[]; house: number }) {
  const s = useStore();
  const catalog = useCatalog();
  const meta = useMeta();
  const quotes = useQuotes(house);
  const histories = useHistories(house, items);
  const cheapest = useMemo(() => {
    if (!histories.data) return undefined;
    const field = s.priceField === "min" ? "minBuyout" : "market";
    const series = new Map([...histories.data].map(([id, h]) => [id, h.hourly.map((p) => ({ time: p.time, price: p[field] }))]));
    return cheapestHour(series, Math.floor(Date.now() / 1000), s.region);
  }, [histories.data, s.priceField, s.region]);
  const when = (t0: number) => new Date(t0 * 1000).toLocaleString(localeOf(s.lang), { weekday: "long", hour: "numeric", timeZone: activeZone() });
  const gear = basketGear(raid).filter(([id]) => (quotes.data?.get(id)?.auctions ?? 0) > 0);
  const row = (id: number, extra?: string) => {
    const q = quotes.data?.get(id);
    const price = q && q.auctions > 0 ? q[s.priceField] : null;
    return (
      <li key={id}>
        <button type="button" class="reagent" onClick={() => openChart(id)}>
          <ItemIcon item={catalog.data?.get(id)} meta={meta.data} size={20} />
          <span class="reagent-name">{catalog.data?.get(id)?.name[s.lang] ?? `#${id}`}{extra ? <span class="tag">{extra}</span> : null}</span>
          <span class="reagent-price">{price == null ? <span class="muted">{t(s.lang, "notListed")}</span> : <Money copper={price} lang={s.lang} short />}</span>
        </button>
      </li>
    );
  };
  return (
    <div class="craft-card cd-detail">
      <p class="sheet-label">
        {cheapest === undefined ? t(s.lang, "loading") : cheapest == null ? t(s.lang, "raidCheapestNone") : t(s.lang, "raidCheapest").replace("{when}", when(cheapest.next)).replace("{pct}", formatPct(cheapest.pct, s.lang)).replace("{n}", String(cheapest.weeks))}
      </p>
      <ul class="reagents">{items.map((id) => row(id))}</ul>
      {gear.length > 0 && (<>
        <p class="sheet-label">{t(s.lang, "raidFireGear")}</p>
        <ul class="reagents">{gear.map(([id, fr]) => row(id, `+${fr}`))}</ul>
      </>)}
      <p class="muted">{t(s.lang, "raidInGameCheck")}</p>
    </div>
  );
}

/** One camp object opened in the Camp list: its materials, the material cost against the sale, and its Blueprint. */
function CampDetail({ row, cut }: { row: CampRow; cut: number }) {
  const s = useStore();
  const catalog = useCatalog();
  const meta = useMeta();
  const cost = row.cost?.perCraft ?? null;
  const out = row.sell == null || !row.recipe ? null : Math.round(row.sell * row.recipe.makes * (1 - cut));
  const top = Math.max(cost ?? 0, out ?? 0, 1);
  const bar = (v: number | null, cls: string, label: string) => (
    <div class="cd-bar">
      <span class="cd-bar-label">{label}</span>
      <span class="cd-bar-track"><span class={`cd-bar-fill ${cls}`} style={{ width: `${v == null ? 0 : Math.max(2, (v / top) * 100)}%` }} /></span>
      <span class="cd-bar-value"><Money copper={v} lang={s.lang} short /></span>
    </div>
  );
  return (
    <div class="craft-card cd-detail">
      {row.cost ? (
        <ul class="reagents">
          {row.cost.reagents.map((r) => (
            <li key={r.id}>
              <button type="button" class="reagent" onClick={() => openChart(r.id)}>
                <ItemIcon item={catalog.data?.get(r.id)} meta={meta.data} size={20} />
                <span class="reagent-name">{r.qty} × {catalog.data?.get(r.id)?.name[s.lang] ?? `#${r.id}`}{r.source === "vendor" ? <span class="tag">{t(s.lang, "vendorTag")}</span> : null}</span>
                <span class="reagent-price">{r.unit == null ? <span class="muted">{t(s.lang, "noPrice")}</span> : <>{r.qty > 1 ? <span class="muted"><Money copper={r.unit} lang={s.lang} short /> · </span> : null}<Money copper={r.total} lang={s.lang} short /></>}</span>
              </button>
            </li>
          ))}
        </ul>
      ) : <p class="muted">{t(s.lang, "campNoRecipe")}</p>}
      <div class="cd-bars" role="img" aria-label={`${t(s.lang, "materialCost")} / ${t(s.lang, "sellAfterCut")}`}>
        {bar(cost, "mats", t(s.lang, "materialCost"))}
        {bar(out, "sell", t(s.lang, "sellAfterCut"))}
      </div>
      <dl class="stats">
        <div><dt>{t(s.lang, "cooldownSells")}</dt><dd><Money copper={row.sell} lang={s.lang} /></dd></div>
        <div><dt>{t(s.lang, "craftProfit")}</dt><dd class={row.profit == null ? "" : row.profit >= 0 ? "up" : "down"}><Money copper={row.profit} lang={s.lang} short />{row.pct != null ? ` (${formatPct(row.pct, s.lang)})` : ""}</dd></div>
        <div><dt>{t(s.lang, "soldDay")}</dt><dd>{row.soldPerDay == null ? "–" : `~${Math.round(row.soldPerDay).toLocaleString(localeOf(s.lang))}`}</dd></div>
        {row.blueprint != null && <div><dt>{t(s.lang, "campBlueprint")}</dt><dd>{row.blueprintPrice == null ? t(s.lang, "notListed") : <Money copper={row.blueprintPrice} lang={s.lang} />}{row.blueprintSoldPerDay != null ? ` · ~${Math.round(row.blueprintSoldPerDay).toLocaleString(localeOf(s.lang))}${t(s.lang, "perDayShort")}` : ""}</dd></div>}
      </dl>
      <button type="button" class="btn ghost" onClick={() => openChart(row.item)}>{t(s.lang, "cooldownChart")}</button>
      {row.blueprint != null && <button type="button" class="btn ghost" onClick={() => openChart(row.blueprint!)}>{t(s.lang, "campBlueprintChart")}</button>}
    </div>
  );
}
