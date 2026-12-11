import { useState } from "preact/hooks";
import { t, type Lang } from "../lib/i18n";
import type { CatalogItem, ItemTip } from "../data/live";
import type { Quote } from "../lib/quotes";
import type { FlipStats } from "../lib/flip";
import { volatilityLevel, type MarketStats } from "../lib/marketStats";
import { localeOf } from "../lib/time";
import { Money, Sheet, formatPct } from "./parts";

/** The item's in-game tooltip (1.6): name in its quality colour, then Blizzard's own lines, then vendor prices. */
export function ItemTooltip({ item, tip, loading, lang }: { item: CatalogItem | undefined; tip: ItemTip | null; loading: boolean; lang: Lang }) {
  const quality = item?.quality ?? 1;
  const lines = tip?.lines ?? [];
  return (
    <div class="tip-card" aria-label={t(lang, "itemInfo")}>
      <p class="sheet-label">{t(lang, "itemInfo")}</p>
      <div class="wow-tip">
        <p class={`tip-name q${quality}`}>{item?.name[lang] ?? "…"}</p>
        {tip?.itemLevel ? <p class="tip-y">{t(lang, "itemLevelLine")} {tip.itemLevel}</p> : null}
        {lines.map(([left, color, right]) => (
          <p class={`tip-line ${color ? (color === "q" ? `q${quality}` : `tip-${color}`) : ""} ${right ? "two" : ""}`}>
            <span>{left}</span>
            {right ? <span>{right}</span> : null}
          </p>
        ))}
        {tip?.requiredLevel ? <p>{t(lang, "requiresLevelLine")} {tip.requiredLevel}</p> : null}
        {tip && (tip.vendorSell > 0 || tip.vendorBuy > 0) ? (
          <div class="tip-vendor">
            {tip.vendorSell > 0 && <p><span>{t(lang, "vendorSell")}</span> <Money copper={tip.vendorSell} lang={lang} /></p>}
            {tip.vendorBuy > 0 && <p><span>{t(lang, "vendorBuy")}</span> <Money copper={tip.vendorBuy} lang={lang} /></p>}
          </div>
        ) : tip ? <p class="tip-d">{t(lang, "noVendor")}</p> : null}
        {!tip && !loading && <p class="tip-d small">{t(lang, "tipPending")}</p>}
      </div>
    </div>
  );
}

/** Listings, sales and their ratios in one card, with the method one tap away. */
export function MarketActivity({ quote, flip, stats, lang }: { quote: Quote | undefined; flip: FlipStats; stats: MarketStats; lang: Lang }) {
  const [sheet, setSheet] = useState<null | "how" | "glossary">(null);
  const loc = localeOf(lang);
  const num = (n: number | null, digits = 0) => (n == null ? "–" : n.toLocaleString(loc, { maximumFractionDigits: digits }));
  const pctCell = (n: number | null) => <dd class={n == null ? "" : n >= 0 ? "up" : "down"}>{formatPct(n, lang)}</dd>;
  const vol = volatilityLevel(stats.volatility);
  const volWord = vol ? t(lang, vol === "low" ? "volLow" : vol === "medium" ? "volMedium" : "volHigh") : "";
  return (
    <div class="flip-card market-card">
      <p class="sheet-label">{t(lang, "marketActivity")}</p>
      <dl class="stats">
        <div><dt>{t(lang, "listedNow")}</dt><dd>{!quote ? "–" : quote.listed > 0 ? num(quote.listed) : t(lang, "soldOut")}</dd></div>
        <div><dt>{t(lang, "avgListed7d")}</dt><dd>{num(stats.avgListed7d)}</dd></div>
        <div title={t(lang, "soldDayHint")}><dt>{t(lang, "sold24h")}</dt><dd>{num(flip.sold24h)}</dd></div>
        <div><dt>{t(lang, "soldAvg7d")}</dt><dd>{num(flip.soldAvg7d)}</dd></div>
        <div title={t(lang, "turnoverHint")}><dt>{t(lang, "turnover")}</dt><dd>{stats.turnover == null ? "–" : <>{num(stats.turnover, stats.turnover < 10 ? 2 : 0)} <span class="small muted">{t(lang, "turnoverPerDay")}</span></>}</dd></div>
        <div><dt>{t(lang, "sellThrough")}</dt><dd>{formatPct(flip.sellThrough, lang, false)}</dd></div>
        <div><dt>{t(lang, "daysSupply")}</dt><dd>{num(flip.daysSupply, 1)}</dd></div>
        <div><dt>{t(lang, "salesTrend")}</dt>{pctCell(flip.salesTrend)}</div>
        <div><dt>{t(lang, "goldPerDay")}</dt><dd><Money copper={stats.goldPerDay} lang={lang} short /></dd></div>
        <div><dt>{t(lang, "volatility")}</dt><dd>{stats.volatility == null ? "–" : <>{formatPct(stats.volatility, lang, false)} <span class="small muted">{volWord}</span></>}</dd></div>
        <div class="wide"><dt>{t(lang, "range7d")}</dt><dd>{stats.low7d == null ? "–" : <><Money copper={stats.low7d} lang={lang} short /> – <Money copper={stats.high7d} lang={lang} short /></>}</dd></div>
        {stats.vendorRatio != null && <div class="wide"><dt>{t(lang, "vsVendor")}</dt><dd>× {num(stats.vendorRatio, stats.vendorRatio < 10 ? 1 : 0)}</dd></div>}
      </dl>
      <p class="muted small">{t(lang, "salesBasis").replace("{h}", String(stats.salesHours))}</p>
      <div class="card-links">
        <button type="button" class="link-btn" onClick={() => setSheet("how")}>{t(lang, "salesHow")}</button>
        <button type="button" class="link-btn" onClick={() => setSheet("glossary")}>{t(lang, "howToRead")}</button>
      </div>
      {sheet && (
        <Sheet title={t(lang, sheet === "how" ? "salesHow" : "howToRead")} onClose={() => setSheet(null)}>
          <div class="prose">{t(lang, sheet === "how" ? "salesHowBody" : "statsGlossary").split("\n").map((p) => (p ? <p>{p}</p> : null))}</div>
        </Sheet>
      )}
    </div>
  );
}
