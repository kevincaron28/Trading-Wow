import { useState } from "preact/hooks";
import { t } from "../lib/i18n";
import { fetchLedger, ledgerKeyFrom, ledgerTotals, sortLedgerItems, type LedgerSort } from "../lib/ledger";
import { openChart, setState, useStore } from "../app/store";
import { bumpRefresh, useAsync, useCatalog, useMeta, useRefreshVersion } from "./data";
import { ErrorMsg, ItemIcon, Loading, Money, relativeTime } from "./parts";
import { Page } from "./Page";

/**
 * "My trading": the player's Guilded Market ledger (buys, sales, profit per item, gold over time), sent by the Guilded
 * companion. The private link comes from Discord's /craft market ledger; it can also be pasted here.
 */
export function LedgerPage({ onClose }: { onClose: () => void }) {
  const s = useStore();
  const v = useRefreshVersion();
  const [sort, setSort] = useState<LedgerSort>("profit");
  const [pasted, setPasted] = useState("");
  const [pasteError, setPasteError] = useState(false);
  const key = s.ledgerKey;
  const answer = useAsync(() => (key ? fetchLedger(key) : Promise.resolve(null)), `ledger:${key ?? ""}:${v}`);
  const catalog = useCatalog();
  const meta = useMeta();
  const name = (id: number, fallback?: string) => catalog.data?.get(id)?.name[s.lang] ?? fallback ?? `#${id}`;
  const useKey = () => {
    const found = ledgerKeyFrom(pasted);
    setPasteError(!found);
    if (found) setState({ ledgerKey: found });
  };

  const connect = (
    <div class="menu-section">
      <p class="small">{t(s.lang, "ledgerHow")}</p>
      <label class="field">
        <span class="sheet-label">{t(s.lang, "ledgerPaste")}</span>
        <input type="url" value={pasted} placeholder="https://kcaron.top/goldcandle/app/?ledger=…" onInput={(e) => setPasted((e.target as HTMLInputElement).value)} />
      </label>
      {pasteError && <p class="small down-text" role="alert">{t(s.lang, "ledgerBadLink")}</p>}
      <button type="button" class="btn" onClick={useKey}>{t(s.lang, "ledgerConnect")}</button>
    </div>
  );

  let body;
  if (!key) body = connect;
  else if (answer.loading && !answer.data) body = <Loading text={t(s.lang, "loading")} />;
  else if (answer.error && !answer.data) body = <ErrorMsg text={t(s.lang, "loadError")} retry={bumpRefresh} retryLabel={t(s.lang, "retry")} />;
  else if (answer.data?.kind === "unknown") body = <>{<p class="state-msg">{t(s.lang, "ledgerUnknown")}</p>}{connect}</>;
  else if (answer.data?.kind === "empty") body = <p class="state-msg">{t(s.lang, "ledgerEmpty")}</p>;
  else if (answer.data?.kind === "ledger") {
    const ledger = answer.data.ledger;
    const totals = ledgerTotals(ledger);
    const items = sortLedgerItems(ledger.items, sort).slice(0, 200);
    body = (
      <>
        <p class="small muted ledger-sent">{t(s.lang, "ledgerSent").replace("{when}", relativeTime(ledger.at, s.lang)).replace("{days}", String(ledger.days))}</p>
        <dl class="stats">
          <div><dt>{t(s.lang, "ledgerProfit")}</dt><dd class={totals.profit >= 0 ? "up" : "down"}><Money copper={totals.profit} lang={s.lang} short /></dd></div>
          <div><dt>{t(s.lang, "ledgerGoldNow")}</dt><dd><Money copper={totals.goldNow} lang={s.lang} short />{totals.goldChange != null && <span class={`small ${totals.goldChange >= 0 ? "up" : "down"}`}> {totals.goldChange >= 0 ? "+" : ""}<Money copper={totals.goldChange} lang={s.lang} short /></span>}</dd></div>
          <div><dt>{t(s.lang, "ledgerSpent")}</dt><dd><Money copper={totals.spent} lang={s.lang} short /></dd></div>
          <div><dt>{t(s.lang, "ledgerEarned")}</dt><dd><Money copper={totals.earned} lang={s.lang} short /></dd></div>
        </dl>
        <div class="seg ledger-sort">
          {(["profit", "loss", "recent"] as const).map((k) => (
            <button type="button" class={k === sort ? "on" : ""} aria-pressed={k === sort} onClick={() => setSort(k)}>
              {t(s.lang, k === "profit" ? "ledgerBest" : k === "loss" ? "ledgerWorst" : "ledgerRecent")}
            </button>
          ))}
        </div>
        <ul class="rows">
          {items.map((item) => (
            <li key={item.i} class="row">
              <button type="button" class="row-main no-pill" onClick={() => { openChart(item.i); onClose(); }}>
                <ItemIcon item={catalog.data?.get(item.i)} meta={meta.data} />
                <span class="row-name">
                  <span class={`name q${catalog.data?.get(item.i)?.quality ?? 1}`}>{name(item.i, item.n)}</span>
                  <span class="sub">{t(s.lang, "ledgerBoughtSold").replace("{b}", String(item.bq)).replace("{s}", String(item.sq))}{item.cost != null && <> · {t(s.lang, "ledgerCost")} <Money copper={item.cost} lang={s.lang} short /></>}</span>
                </span>
                <span class={`row-price ${item.profit >= 0 ? "up" : "down"}`}><Money copper={item.profit} lang={s.lang} short /></span>
              </button>
            </li>
          ))}
          {items.length === 0 && <p class="state-msg">{t(s.lang, "ledgerNoTrades")}</p>}
        </ul>
        {ledger.characters.length > 0 && <p class="small muted ledger-sent">{ledger.characters.join(", ")}</p>}
        <div class="menu-section">
          <button type="button" class="btn small" onClick={() => setState({ ledgerKey: null })}>{t(s.lang, "ledgerForget")}</button>
        </div>
      </>
    );
  }
  return <Page title={t(s.lang, "ledgerTitle")} onClose={onClose}>{body}</Page>;
}
