import { useEffect, useMemo, useRef, useState } from "preact/hooks";
import type { Candle } from "../lib/candles";
import { candlesFor } from "../data/series";
import { t, type Lang, type MessageKey, loc, localeOf, colon, percentSign } from "../lib/i18n";
import { ALERT_PCT_STEPS, MAX_ALERT_PCT, newAlertId, pctTarget } from "../lib/alerts";
import { requestWebNotifications } from "../app/notify";
import { MAX_LINES, OPENING_RANGE, RANGES, addLine, alertOpFor, earliestPoint, removeLine, type ChartRange } from "../lib/ranges";
import { formatMoneyAxis } from "../lib/money";
import "./chart-tools.css";
import { changeOver, houseCut } from "../lib/quotes";
import { flipStats } from "../lib/flip";
import { PROFESSIONS, bestCost, craftProfit, materialSeries } from "../lib/crafting";
import { activeZone, formatDate } from "../lib/time";
import {
  REALM_GROUPS,
  activeWatchlist,
  houseId,
  setState,
  toggleInList,
  useStore,
  type ChartType,
  type Faction,
  type IndicatorKey,
  type Timeframe,
} from "../app/store";
import { ChartEngine } from "./chartEngine";
import { useCatalog, useHistories, useHistory, useMeta, useQuotes, useRecipes, useTip, useVariants, bumpRefresh } from "./data";
import { ItemTooltip, MarketActivity } from "./ItemDetails";
import { marketStats } from "../lib/marketStats";
import { variantViews } from "../lib/variants";
import { ChangePill, Icon, ItemIcon, Loading, Money, Sheet, formatPct , ErrorMsg } from "./parts";
import { SearchScreen } from "./SearchScreen";
import { HouseBadge } from "./WatchlistScreen";
import { shareChart } from "./share";
import { shareLink } from "../app/shareLink";
import { itemUrl } from "../lib/links";

/** Chart tool labels (in the app's messages since the 17 Dec 2026 languages). */
function chartLabels(lang: Lang) {
  const tr = (k: MessageKey) => t(lang, k);
  return {
    share: tr("chShare"), lines: tr("chLines"), placeLine: tr("chPlaceLine"), log: tr("chLog"), tapChart: tr("chTapChart"), alertHere: tr("chAlertHere"),
    del: tr("chDelete"), noLines: tr("chNoLines"), alertMade: tr("chAlertMade"), max: tr("chMax").replace("{n}", String(MAX_LINES)),
    ranges: { "1d": tr("range1d"), "3d": tr("range3d"), "1w": tr("range1w"), "1m": tr("range1m"), "3m": tr("range3m"), "1y": tr("range1y"), all: tr("rangeAll") } as Record<ChartRange, string>,
  };
}

const TIMEFRAMES: Timeframe[] = ["1h", "4h", "1d", "1w"];
const CHART_TYPES: ChartType[] = ["candles", "bars", "line", "area", "heikin"];
const INDICATOR_KEYS: IndicatorKey[] = ["volume", "sma20", "ema50", "bb", "rsi", "macd"];

export function tfLabel(tf: Timeframe, lang: Lang): string {
  return lang === "en" ? tf.toUpperCase() : t(lang, `tf${tf}` as MessageKey);
}

export function ChartScreen() {
  const s = useStore();
  const house = houseId(s);
  const catalog = useCatalog();
  const meta = useMeta();
  const quotes = useQuotes(house);
  const history = useHistory(house, s.chartItem);
  const daily = s.timeframe === "1d" || s.timeframe === "1w";
  const compareHistory = useHistory(house, s.compareItem);
  const item = catalog.data?.get(s.chartItem);
  const quote = quotes.data?.get(s.chartItem);
  const list = activeWatchlist(s);
  const [sheet, setSheet] = useState<null | "indicators" | "type" | "alert" | "compare" | "lines" | "share">(null);
  const [shareNote, setShareNote] = useState("");
  const [placing, setPlacing] = useState(false);
  const [lineMsg, setLineMsg] = useState("");
  const itemKey = String(s.chartItem);
  const lines = s.drawings[itemKey] ?? [];
  const lt = chartLabels(s.lang);
  const placeRef = useRef<(p: number) => void>(() => {});
  placeRef.current = (price) => {
    setState((st) => ({ drawings: { ...st.drawings, [itemKey]: addLine(st.drawings[itemKey] ?? [], price) } }));
    setPlacing(false);
  };
  const [hover, setHover] = useState<Candle | null>(null);
  const holder = useRef<HTMLDivElement>(null);
  const engine = useRef<ChartEngine | null>(null);

  const zone = activeZone();
  const candles = useMemo(() => (history.data ? candlesFor(history.data, s.timeframe, s.priceField, zone) : []), [history.data, s.timeframe, s.priceField, zone]);
  // Crafting (0.13): the cheapest recipe for this item, its material cost now and per candle.
  const recipes = useRecipes();
  const itemRecipes = recipes.data?.byItem.get(s.chartItem);
  const vendor = recipes.data?.vendor;
  const craft = useMemo(
    () => (vendor ? bestCost(itemRecipes, (id) => quotes.data?.get(id)?.[s.priceField], vendor) : null),
    [itemRecipes, vendor, quotes.data, s.priceField],
  );
  const reagentIds = useMemo(() => (craft ? craft.recipe.reagents.map((r) => r.id).filter((id) => !vendor?.has(id)) : []), [craft?.recipe.id, vendor]);
  const reagentHistories = useHistories(house, reagentIds);
  const material = useMemo(() => {
    if (!craft || !vendor || !s.showMaterials || !reagentHistories.data || !candles.length) return undefined;
    const byId = new Map([...reagentHistories.data].map(([id, h]) => [id, candlesFor(h, s.timeframe, s.priceField, zone)]));
    return materialSeries(candles.map((c) => c.time), craft.recipe, byId, vendor);
  }, [craft?.recipe.id, vendor, s.showMaterials, reagentHistories.data, candles, s.timeframe, s.priceField, zone]);
  const compareCandles = useMemo(() => (s.compareItem && compareHistory.data ? candlesFor(compareHistory.data, s.timeframe, s.priceField, zone) : null), [compareHistory.data, s.compareItem, s.timeframe, s.priceField, zone]);

  useEffect(() => {
    if (!holder.current) return;
    engine.current = new ChartEngine(holder.current, setHover, (p) => placeRef.current(p));
    return () => engine.current?.destroy();
  }, []);
  useEffect(() => {
    engine.current?.render({
      candles,
      compare: compareCandles && s.compareItem ? { candles: compareCandles, label: catalog.data?.get(s.compareItem)?.name[s.lang] ?? `#${s.compareItem}` } : null,
      chartType: s.chartType,
      indicators: s.indicators,
      lang: s.lang,
      lines,
      range: s.range,
      // The visible window is set again only when one of these changes, so a data refresh or a new line keeps the
      // user's zoom and pan.
      rangeKey: `${s.chartItem}|${s.compareItem ?? ""}|${s.timeframe}|${s.priceField}|${s.range}|${zone}`,
      logScale: s.logScale,
      material,
      materialLabel: t(s.lang, "materialsShort"),
    });
  }, [candles, compareCandles, s.chartType, s.indicators, s.lang, s.theme, lines.join(","), s.range, s.logScale, material]);
  useEffect(() => { engine.current?.setPlacing(placing); }, [placing]);
  useEffect(() => { setPlacing(false); setLineMsg(""); }, [s.chartItem]);

  const shown = hover ?? candles.at(-1) ?? null;
  const day = changeOver(quote, "1d");
  const hour = changeOver(quote, "1h");
  const shownChange = s.changeWindow === "1h" ? hour : day;
  const flip = flipStats(quote, houseCut(s.faction));
  const tip = useTip(s.chartItem, s.lang);
  const activity = useMemo(() => marketStats(history.data?.hourly, quote, tip.data?.vendorSell ?? 0), [history.data, quote, tip.data]);
  const headPrice = quote?.[s.priceField] ?? null;
  const pctCell = (n: number | null) => <dd class={n == null ? "" : n >= 0 ? "up" : "down"}>{formatPct(n, s.lang)}</dd>;
  const inList = list.items.includes(s.chartItem);
  const name = item?.name[s.lang] ?? `#${s.chartItem}`;
  const firstPoint = history.data?.hourly[0]?.time;
  // Earliest price in the item's history, for "History since <date>" (unix seconds).
  const earliest = earliestPoint([history.data?.early?.[0]?.time, history.data?.daily[0]?.time, firstPoint]);
  const earlierThanLive = earliest != null && firstPoint != null && earliest < firstPoint - 86_400;
  // Early history is stored per date (UTC); hourly prices are moments shown in the active time zone.
  const dateFmt = (t: number) => formatDate(t, s.lang, "UTC");
  const [sharing, setSharing] = useState(false);
  const onShareLink = () => {
    void shareLink({ title: `${name} - GoldCandle`, text: name, url: itemUrl(house, s.chartItem) }).then((r) => {
      if (r === "shared") setSheet(null);
      else setShareNote(t(s.lang, r === "copied" ? "linkCopied" : "shareFailed"));
    });
  };
  const onShare = () => {
    setSheet(null);
    if (sharing) return;
    const chart = engine.current?.screenshot();
    if (!chart) return;
    setSharing(true);
    const realm = REALM_GROUPS.find((r) => r.id === s.realm) ?? REALM_GROUPS[0]!;
    const faction = s.faction === "blackwater" ? t(s.lang, "blackwaterShort") : t(s.lang, s.faction);
    void shareChart({ itemId: s.chartItem, name, price: quote?.[s.priceField], houseLabel: `${s.region.toUpperCase()} · ${realm.label[s.lang]} · ${faction}`, lang: s.lang, chart, link: itemUrl(house, s.chartItem) }).catch(() => {}).finally(() => setSharing(false));
  };

  return (
    <section class="screen chart-screen">
      <header class="topbar">
        <div class="symbol">
          <ItemIcon item={item} meta={meta.data} size={30} />
          <div>
            <h1 class={`name q${item?.quality ?? 1}`}>{name}</h1>
            <div class="symbol-price">
              <Money copper={headPrice} lang={s.lang} />
              <button type="button" class="pill-btn" aria-label={`${t(s.lang, "sortChange")}${colon(s.lang)}${t(s.lang, s.changeWindow === "1h" ? "windowHour" : "windowDay")}`} onClick={() => setState({ changeWindow: s.changeWindow === "1h" ? "1d" : "1h" })}>
                <ChangePill pct={shownChange.pct} abs={shownChange.abs} mode={s.changeMode} lang={s.lang} />
                <span class="pill-window">{t(s.lang, s.changeWindow === "1h" ? "windowHour" : "windowDay")}</span>
              </button>
            </div>
          </div>
        </div>
        <div class="topbar-actions">
          <button type="button" class={`icon-btn ${inList ? "accent" : ""}`} aria-pressed={inList} aria-label={`${t(s.lang, "addTo")} ${loc(list.name, s.lang)}`} onClick={() => toggleInList(list.id, s.chartItem)}>
            <Icon name="star" filled={inList} />
          </button>
          <button type="button" class={`icon-btn ${sharing ? "busy" : ""}`} aria-busy={sharing} aria-label={sharing ? t(s.lang, "preparing") : lt.share} title={lt.share} onClick={() => { setShareNote(""); setSheet("share"); }}>
            <svg width="22" height="22" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M12 3v12M7 8l5-5 5 5" /><path d="M5 12v7a2 2 0 0 0 2 2h10a2 2 0 0 0 2-2v-7" /></svg>
          </button>
          <button type="button" class="icon-btn" aria-label={t(s.lang, "setAlert")} onClick={() => setSheet("alert")}>
            <Icon name="bell" />
          </button>
        </div>
      </header>

      <div class="chart-toolbar">
        <div class="seg compact" role="radiogroup">
          {TIMEFRAMES.map((tf) => (
            <button type="button" role="radio" aria-checked={tf === s.timeframe} class={tf === s.timeframe ? "on" : ""} onClick={() => setState({ timeframe: tf, range: OPENING_RANGE[tf] })}>{tfLabel(tf, s.lang)}</button>
          ))}
        </div>
        <button type="button" class="tool" onClick={() => setSheet("type")}>{t(s.lang, s.chartType)}</button>
        <button type="button" class="tool" onClick={() => setSheet("indicators")}><Icon name="layers" size={18} /> {s.indicators.length}</button>
        <button type="button" class={`tool icon-only ${placing ? "on" : ""}`} aria-pressed={placing} aria-label={lt.placeLine} title={lt.placeLine} onClick={() => setPlacing(!placing && lines.length < MAX_LINES)}>
          <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" aria-hidden="true"><path d="M3 12h18" stroke-dasharray="3 3" /><path d="M12 5v4M12 15v4" /></svg>
        </button>
        <button type="button" class="tool" aria-label={lt.lines} onClick={() => setSheet("lines")}>{lt.lines} <span class="count">{lines.length}</span></button>
        <button type="button" class={`tool ${s.logScale ? "on" : ""}`} aria-pressed={s.logScale} onClick={() => setState({ logScale: !s.logScale })}>{lt.log}</button>
        <button type="button" class={`tool ${s.compareItem ? "on" : ""}`} onClick={() => (s.compareItem ? setState({ compareItem: null }) : setSheet("compare"))} aria-label={t(s.lang, s.compareItem ? "removeCompare" : "compareWith")}>
          <Icon name="compare" size={18} />
        </button>
      </div>

      <div class="chart-wrap">
        {placing && <div class="place-hint">{lt.tapChart}</div>}
        <div class="legend">
          {shown ? (
            <>
              <span>{t(s.lang, "barStart")} <b><Money copper={shown.open} lang={s.lang} short /></b></span>
              <span>{t(s.lang, "barHigh")} <b><Money copper={shown.high} lang={s.lang} short /></b></span>
              <span>{t(s.lang, "barLow")} <b><Money copper={shown.low} lang={s.lang} short /></b></span>
              <span>{t(s.lang, "barEnd")} <b><Money copper={shown.close} lang={s.lang} short /></b></span>
              {s.indicators.includes("sma20") && !s.compareItem && <span class="ma-tag">{t(s.lang, "avgPrice")}</span>}
              <span>{t(s.lang, "volume")} <b>{shown.volume.toLocaleString(localeOf(s.lang))}</b></span>
            </>
          ) : null}
          {s.compareItem && <span class="compare-tag">vs {catalog.data?.get(s.compareItem)?.name[s.lang]}</span>}
          {!daily && earlierThanLive && <span class="seed-tag">{t(s.lang, "seedHint")}</span>}
          {material && material.length > 0 && !s.compareItem && <span class="material-tag">{t(s.lang, "materialLine")}</span>}
        </div>
        <div ref={holder} class={`chart ${placing ? "placing" : ""}`} role="img" aria-label={`${name}: ${candles.length} ${t(s.lang, "points")}`} />
        {history.loading && !history.data && <div class="chart-overlay"><Loading text={t(s.lang, "loading")} /></div>}
        {history.data && candles.length === 0 && <div class="chart-overlay"><p class="state-msg">{t(s.lang, "noHistory")}</p></div>}
        {history.error && !history.data && !history.loading && (
          <div class="chart-overlay interactive"><ErrorMsg text={t(s.lang, "loadError")} retry={bumpRefresh} retryLabel={t(s.lang, "retry")} /></div>
        )}
      </div>

      <div class="chart-toolbar ranges-bar">
        <div class="seg compact ranges" role="radiogroup">
          {RANGES.map((r) => (
            <button type="button" role="radio" aria-checked={r === s.range} class={r === s.range ? "on" : ""} onClick={() => setState({ range: r })}>{lt.ranges[r]}</button>
          ))}
        </div>
      </div>

      {(s.chartType === "candles" || s.chartType === "bars") && !s.compareItem && (
        <p class="small plain-note">{[t(s.lang, "plainBars"), s.indicators.includes("sma20") && t(s.lang, "plainAvg"), s.indicators.includes("volume") && t(s.lang, "plainListed")].filter(Boolean).join(" ")}</p>
      )}
      {(s.chartType === "candles" || s.chartType === "bars") && !s.compareItem && <p class="muted small wick-note">{t(s.lang, "wickNote")}</p>}
      <div class="details">
        <div class="subbar">
          <HouseBadge />
          {earliest != null ? (
            <span class="history-since small">
              <b>{t(s.lang, "historySince")} {dateFmt(earliest)}</b>
              {firstPoint ? <span class="muted">{t(s.lang, "hourlySince")} {formatDate(firstPoint, s.lang)}</span> : null}
            </span>
          ) : null}
        </div>
        <dl class="stats">
          <div><dt>{t(s.lang, "market")}</dt><dd><Money copper={quote?.market} lang={s.lang} /></dd></div>
          <div><dt>{t(s.lang, "minBuyout")}</dt><dd><Money copper={quote?.min} lang={s.lang} /></dd></div>
          <div><dt>{t(s.lang, "change24h")}</dt>{pctCell(day.pct)}</div>
          <div><dt>{t(s.lang, "change1h")}</dt>{pctCell(hour.pct)}</div>
          <div class="wide"><dt>{t(s.lang, "avg7d")}</dt><dd><Money copper={quote?.avg7d} lang={s.lang} /></dd></div>
        </dl>
        <ItemTooltip item={item} tip={tip.data} loading={tip.loading} lang={s.lang} />
        <MarketActivity quote={quote} flip={flip} stats={activity} lang={s.lang} />
        <div class="flip-card">
          <p class="sheet-label">{t(s.lang, "flipping")}</p>
          <dl class="stats">
            <div><dt>{t(s.lang, "flipMargin")}</dt><dd class={flip.margin == null ? "" : flip.margin >= 0 ? "up" : "down"}><Money copper={flip.margin} lang={s.lang} short />{flip.marginPct != null ? ` (${formatPct(flip.marginPct, s.lang)})` : ""}</dd></div>
            <div><dt>{t(s.lang, "spread")}</dt><dd>{formatPct(flip.spreadPct, s.lang, false)}</dd></div>
            <div><dt>{t(s.lang, "vsAvg7d")}</dt>{pctCell(flip.vsAvg7d)}</div>
            <div><dt>{t(s.lang, "auctions")}</dt><dd>{quote?.auctions ?? "–"}</dd></div>
          </dl>
          <p class="muted small">{t(s.lang, "flipNote")}</p>
        </div>
        {craft && <CraftCard craft={craft} sell={quote?.[s.priceField] ?? null} cut={houseCut(s.faction)} count={itemRecipes?.length ?? 1} />}
        <GearVariants house={house} itemId={s.chartItem} />
        <AcrossHouses itemId={s.chartItem} />
        <p class="muted small">{t(s.lang, "listedNote")}</p>
      </div>

      {sheet === "type" && (
        <Sheet title={t(s.lang, "line")} onClose={() => setSheet(null)}>
          <ul class="menu-list">
            {CHART_TYPES.map((ct) => (
              <li><button type="button" class={ct === s.chartType ? "on" : ""} onClick={() => { setState({ chartType: ct }); setSheet(null); }}>{t(s.lang, ct)}</button></li>
            ))}
          </ul>
          <p class="sheet-label">{t(s.lang, "priceField")}</p>
          <div class="seg">
            {(["market", "min"] as const).map((f) => (
              <button type="button" class={f === s.priceField ? "on" : ""} onClick={() => setState({ priceField: f })}>{t(s.lang, f === "market" ? "market" : "minBuyout")}</button>
            ))}
          </div>
        </Sheet>
      )}
      {sheet === "indicators" && (
        <Sheet title={t(s.lang, "indicators")} onClose={() => setSheet(null)}>
          <ul class="menu-list">
            {itemRecipes?.length ? (
              <li>
                <button type="button" class={s.showMaterials ? "on" : ""} aria-pressed={s.showMaterials} onClick={() => setState({ showMaterials: !s.showMaterials })}>
                  <span>{t(s.lang, "materialCost")}</span>
                  {s.showMaterials && <Icon name="check" size={18} />}
                </button>
              </li>
            ) : null}
            {INDICATOR_KEYS.map((k) => {
              const on = s.indicators.includes(k);
              return (
                <li>
                  <button type="button" class={on ? "on" : ""} aria-pressed={on} onClick={() => setState({ indicators: on ? s.indicators.filter((x) => x !== k) : [...s.indicators, k] })}>
                    <span>{t(s.lang, k)}</span>
                    {on && <Icon name="check" size={18} />}
                  </button>
                </li>
              );
            })}
          </ul>
        </Sheet>
      )}
      {sheet === "alert" && <AlertSheet itemId={s.chartItem} name={name} current={quote?.[s.priceField] ?? null} avg={quote?.avg7d ?? null} market={quote?.market ?? null} onClose={() => setSheet(null)} />}
      {sheet === "lines" && (
        <Sheet title={lt.lines} onClose={() => setSheet(null)}>
          {lines.length === 0 ? <p class="muted small">{lt.noLines}</p> : (
            <ul class="line-list">
              {lines.map((price) => (
                <li>
                  <b>{formatMoneyAxis(price, s.lang)}</b>
                  <span class="line-actions">
                    <button type="button" disabled={quote?.[s.priceField] == null} onClick={() => {
                      const cur = quote?.[s.priceField];
                      if (cur == null) return;
                      requestWebNotifications(); setState((st) => ({ alerts: [...st.alerts, { id: newAlertId(), itemId: st.chartItem, house: houseId(st), field: st.priceField, op: alertOpFor(price, cur), price, active: true, createdAt: Math.floor(Date.now() / 1000) }] }));
                      setLineMsg(`${lt.alertMade}${colon(s.lang)}${formatMoneyAxis(price, s.lang)}`);
                    }}>{lt.alertHere}</button>
                    <button type="button" onClick={() => setState((st) => ({ drawings: { ...st.drawings, [itemKey]: removeLine(st.drawings[itemKey] ?? [], price) } }))}>{lt.del}</button>
                  </span>
                </li>
              ))}
            </ul>
          )}
          {lineMsg && <p class="line-msg" role="status">{lineMsg}</p>}
          {lines.length >= MAX_LINES && <p class="muted small">{lt.max}</p>}
        </Sheet>
      )}
      {sheet === "share" && (
        <Sheet title={name} onClose={() => setSheet(null)}>
          <ul class="menu-list">
            <li><button type="button" onClick={onShareLink}>{t(s.lang, "shareLinkOnly")}</button></li>
            <li><button type="button" onClick={onShare}>{t(s.lang, "sharePicture")}</button></li>
          </ul>
          {shareNote && <p class="line-msg" role="status">{shareNote}</p>}
          <p class="muted small break">{itemUrl(house, s.chartItem)}</p>
        </Sheet>
      )}
      {sheet === "compare" && <SearchScreen onClose={() => setSheet(null)} onPick={(id) => setState({ compareItem: id === s.chartItem ? null : id })} />}
    </section>
  );
}

/** Random-suffix gear: each variant listed now with its own lowest buyout (the chart mixes them). */
function GearVariants({ house, itemId }: { house: number; itemId: number }) {
  const s = useStore();
  const variants = useVariants(house);
  const meta = useMeta();
  const snapshot = meta.data?.houses.find((h) => h.id === house)?.snapshot ?? null;
  const rows = variantViews(variants.data?.items.get(itemId), variants.data?.t ?? 0, snapshot);
  if (!rows.length) return null;
  return (
    <div class="flip-card variants-card">
      <p class="sheet-label">{t(s.lang, "variantsTitle").replace("{n}", String(rows.length))}</p>
      <ul class="variant-list">
        {rows.map((r) => (
          <li key={r.key}>
            <span>{t(s.lang, "variantLabel").replace("{n}", String(r.label))} <span class="muted small">#{r.code}</span></span>
            <span class="small muted">{t(s.lang, "variantListed").replace("{n}", String(r.quantity))}</span>
            <span class={r.cheapest ? "up" : ""}><Money copper={r.min} lang={s.lang} short /></span>
          </li>
        ))}
      </ul>
      <p class="muted small">{t(s.lang, "variantsNote")}</p>
    </div>
  );
}

/** The same item in the three houses of the realm group, with resale after the house cut. */
function AcrossHouses({ itemId }: { itemId: number }) {
  const s = useStore();
  const a = useQuotes(houseId(s, "alliance"));
  const h = useQuotes(houseId(s, "horde"));
  const b = useQuotes(houseId(s, "blackwater"));
  const rows: { faction: Faction; quote: ReturnType<NonNullable<typeof a.data>["get"]> }[] = [
    { faction: "alliance", quote: a.data?.get(itemId) },
    { faction: "horde", quote: h.data?.get(itemId) },
    { faction: "blackwater", quote: b.data?.get(itemId) },
  ];
  return (
    <div class="houses">
      <p class="section-label">{t(s.lang, "acrossHouses")}</p>
      <table>
        <thead>
          <tr><th>{t(s.lang, "house")}</th><th>{t(s.lang, "minBuyout")}</th><th>{t(s.lang, "market")}</th><th>{t(s.lang, "afterCut")}</th></tr>
        </thead>
        <tbody>
          {rows.map((r) => (
            <tr class={r.faction === s.faction ? "current" : ""} onClick={() => setState({ faction: r.faction })}>
              <td><span class={`dot ${r.faction}`} />{t(s.lang, r.faction === "blackwater" ? "blackwaterShort" : r.faction)}</td>
              <td><Money copper={r.quote?.min} lang={s.lang} short /></td>
              <td><Money copper={r.quote?.market} lang={s.lang} short /></td>
              <td><Money copper={r.quote ? Math.round(r.quote.market * (1 - houseCut(r.faction))) : null} lang={s.lang} short /></td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

function AlertSheet({ itemId, name, current, avg, market, onClose }: { itemId: number; name: string; current: number | null; avg: number | null; market: number | null; onClose: () => void }) {
  const s = useStore();
  // A fixed price, or (Dec 2026) a percent above or below the 7-day average.
  const [mode, setMode] = useState<"price" | "pct">("price");
  const [op, setOp] = useState<"above" | "below">("below");
  const [gold, setGold] = useState(current ? String(Math.round((current / 10_000) * 100) / 100) : "");
  const [pctText, setPctText] = useState("20");
  const price = Math.round(Number(gold.replace(",", ".")) * 10_000);
  const pct = Math.round(Number(pctText.replace(",", ".")));
  const pctOk = pct >= 1 && pct <= MAX_ALERT_PCT;
  const target = pctOk && avg ? pctTarget(op, pct, avg, market ?? 0) : null;
  const ready = mode === "price" ? price > 0 : pctOk;
  const create = () => {
    requestWebNotifications();
    setState((st) => ({
      alerts: [...st.alerts, { id: newAlertId(), itemId, house: houseId(st), field: st.priceField, op, price: mode === "price" ? price : 0, ...(mode === "pct" ? { pct } : {}), active: true, createdAt: Math.floor(Date.now() / 1000) }],
    }));
    onClose();
  };
  return (
    <Sheet title={`${t(s.lang, "setAlert")}${colon(s.lang)}${name}`} onClose={onClose}>
      <div class="seg alert-mode" role="group">
        {(["price", "pct"] as const).map((m) => (
          <button type="button" class={m === mode ? "on" : ""} aria-pressed={m === mode} onClick={() => setMode(m)}>{t(s.lang, m === "price" ? "alertByPrice" : "alertByAvg")}</button>
        ))}
      </div>
      <p class="sheet-label">{t(s.lang, s.priceField === "market" ? "market" : "minBuyout")} · {t(s.lang, "alertWhen")}</p>
      <div class="seg">
        {(["below", "above"] as const).map((o) => (
          <button type="button" class={o === op ? "on" : ""} onClick={() => setOp(o)}>{t(s.lang, o === "above" ? "alertAbove" : "alertBelow")}</button>
        ))}
      </div>
      {mode === "price" ? (
        <>
          <label class="field">
            <span>{t(s.lang, "alertPrice")}</span>
            <input type="text" inputMode="decimal" enterKeyHint="done" value={gold} onInput={(e) => setGold((e.target as HTMLInputElement).value)} onKeyDown={(e) => e.key === "Enter" && (e.target as HTMLInputElement).blur()} />
          </label>
          {current != null && <p class="muted small">{t(s.lang, "market")}: <Money copper={current} lang={s.lang} /></p>}
        </>
      ) : (
        <>
          <div class="seg alert-pcts" role="group">
            {ALERT_PCT_STEPS.map((n) => (
              <button type="button" class={n === pct ? "on" : ""} aria-pressed={n === pct} onClick={() => setPctText(String(n))}>{n}{percentSign(s.lang)}</button>
            ))}
          </div>
          <label class="field">
            <span>{t(s.lang, "alertPctLabel")}</span>
            <input type="text" inputMode="numeric" enterKeyHint="done" value={pctText} onInput={(e) => setPctText((e.target as HTMLInputElement).value)} onKeyDown={(e) => e.key === "Enter" && (e.target as HTMLInputElement).blur()} />
          </label>
          <p class="muted small">
            {pctOk ? t(s.lang, op === "above" ? "alertPctAbove" : "alertPctBelow").replace("{n}", String(pct)) : t(s.lang, "alertPctRange").replace("{n}", String(MAX_ALERT_PCT))}
          </p>
          {avg != null && avg > 0 && (
            <p class="muted small">
              {t(s.lang, "avg7d")}{colon(s.lang)}<Money copper={avg} lang={s.lang} />
              {target != null && <> · {t(s.lang, "alertAt")}{colon(s.lang)}<Money copper={target} lang={s.lang} /></>}
            </p>
          )}
          <p class="muted small">{t(s.lang, "alertPctNote")}</p>
        </>
      )}
      <button type="button" class="btn wide" disabled={!ready} onClick={create}>{t(s.lang, "alertCreate")}</button>
      <p class="muted small">{t(s.lang, "alertNote")}</p>
    </Sheet>
  );
}

/** Crafting card (0.13): reagents with their prices, the material cost per item and the profit of crafting to sell. */
function CraftCard({ craft, sell, cut, count }: { craft: import("../lib/crafting").CraftCost; sell: number | null; cut: number; count: number }) {
  const s = useStore();
  const catalog = useCatalog();
  const meta = useMeta();
  const { profit, pct } = craftProfit(craft.perItem, sell, cut);
  const prof = PROFESSIONS[craft.recipe.profession] ? loc(PROFESSIONS[craft.recipe.profession]!, s.lang) : "";
  const makes = craft.recipe.makes;
  return (
    <div class="craft-card">
      <p class="sheet-label">{t(s.lang, "crafting")}{prof ? ` · ${prof}` : ""}{count > 1 ? ` · ${t(s.lang, "cheapestOf").replace("{n}", String(count))}` : ""}</p>
      <ul class="reagents">
        {craft.reagents.map((r) => (
          <li key={r.id}>
            <button type="button" class="reagent" onClick={() => setState({ chartItem: r.id })}>
              <ItemIcon item={catalog.data?.get(r.id)} meta={meta.data} size={20} />
              <span class="reagent-name">{r.qty} × {catalog.data?.get(r.id)?.name[s.lang] ?? `#${r.id}`}{r.source === "vendor" ? <span class="tag">{t(s.lang, "vendorTag")}</span> : null}</span>
              <span class="reagent-price">{r.total == null ? <span class="muted">{t(s.lang, "noPrice")}</span> : <Money copper={r.total} lang={s.lang} short />}</span>
            </button>
          </li>
        ))}
      </ul>
      <dl class="stats">
        <div><dt>{t(s.lang, "materialCost")}{makes !== 1 ? ` (${t(s.lang, "perItem")})` : ""}</dt><dd><Money copper={craft.perItem} lang={s.lang} /></dd></div>
        <div><dt>{t(s.lang, "sellAfterCut")}</dt><dd><Money copper={sell == null ? null : Math.round(sell * (1 - cut))} lang={s.lang} /></dd></div>
        <div><dt>{t(s.lang, "craftProfit")}</dt><dd class={profit == null ? "" : profit >= 0 ? "up" : "down"}><Money copper={profit} lang={s.lang} short />{pct != null ? ` (${formatPct(pct, s.lang)})` : ""}</dd></div>
        {makes !== 1 && <div><dt>{t(s.lang, "makesPerCraft")}</dt><dd>{makes}</dd></div>}
      </dl>
      <p class="muted small">{craft.missing.length ? t(s.lang, "craftMissing") : t(s.lang, "craftNote")}</p>
    </div>
  );
}
