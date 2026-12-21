import { useState } from "preact/hooks";
import { activeWatchlist, houseSetting, houseId, openChart, setState, useStore } from "../app/store";
import { requestWebNotifications } from "../app/notify";
import { newAlertId } from "../lib/alerts";
import { DEAL_STEPS, QUICK_ALERTS, dirOf, type MoveDir } from "../lib/dealAlerts";
import { t, loc, type Lang, type MessageKey } from "../lib/i18n";
import { useCatalog, useMeta, useQuotes } from "./data";
import { houseLabel } from "./AlertsScreen";
import { Icon, ItemIcon, Money } from "./parts";

/** The region, realm and faction of an auction house. */
const realmOf = houseSetting;

const DIR_LABEL: Record<MoveDir, MessageKey> = { below: "dirBelow", above: "dirAbove", both: "dirBoth" };
const DIR_TEXT: Record<MoveDir, MessageKey> = { below: "dealUnder", above: "dealOver", both: "dealEither" };

/** "30% or more under the 7-day average" (or over it, or either way). */
export function watchRule(dir: MoveDir, pct: number, lang: Lang): string {
  return t(lang, DIR_TEXT[dir]).replace("{n}", String(pct));
}

/** Start watching a list in a house. One watch per list, house and direction: choosing it again changes the percent and starts afresh. */
function startWatch(listId: string, dir: MoveDir, pct: number): void {
  requestWebNotifications();
  setState((st) => {
    const house = houseId(st);
    const others = st.dealWatches.filter((w) => w.listId !== listId || w.house !== house || dirOf(w) !== dir);
    return { dealWatches: [...others, { id: newAlertId(), listId, house, dir, pct, reported: {}, createdAt: Math.floor(Date.now() / 1000) }] };
  });
}

const QUICK_TEXT: Record<(typeof QUICK_ALERTS)[number]["id"], { name: MessageKey; hint: MessageKey }> = {
  drop: { name: "quickDrop", hint: "quickDropHint" },
  jump: { name: "quickJump", hint: "quickJumpHint" },
  move: { name: "quickMove", hint: "quickMoveHint" },
};

/**
 * Ready-made alerts (Dec 2026), on top of the Alerts tab: one tap turns each on for the open watchlist in the selected
 * auction house, a second tap turns it off. Players who want their own numbers use the item alerts and the list
 * watch below.
 */
export function QuickAlerts() {
  const s = useStore();
  const list = activeWatchlist(s);
  const house = houseId(s);
  const on = (dir: MoveDir, pct: number) => s.dealWatches.find((w) => w.listId === list.id && w.house === house && dirOf(w) === dir && w.pct === pct);
  return (
    <div class="quick-alerts">
      <p class="section-label">{t(s.lang, "quickAlerts")}</p>
      <p class="small muted quick-for">{t(s.lang, "quickFor").replace("{list}", loc(list.name, s.lang)).replace("{house}", houseLabel(house, s.lang))}</p>
      <ul class="rows">
        {QUICK_ALERTS.map((q) => {
          const watch = on(q.dir, q.pct);
          const text = QUICK_TEXT[q.id];
          return (
            <li key={q.id} class="row">
              <button
                type="button"
                class="row-main quick-alert"
                aria-pressed={!!watch}
                onClick={() => (watch ? setState((st) => ({ dealWatches: st.dealWatches.filter((x) => x.id !== watch.id) })) : startWatch(list.id, q.dir, q.pct))}
              >
                <span class={`quick-icon ${q.id}`} aria-hidden="true">{q.id === "drop" ? "▼" : q.id === "jump" ? "▲" : "▲▼"}</span>
                <span class="row-name">
                  <span class="name">{t(s.lang, text.name)}</span>
                  <span class="sub">{t(s.lang, text.hint).replace("{n}", String(q.pct))}</span>
                </span>
                <span class={`pill ${watch ? "up" : "flat"}`}>{t(s.lang, watch ? "quickOn" : "quickOff")}</span>
              </button>
            </li>
          );
        })}
      </ul>
    </div>
  );
}

/** The Alerts tab's second half: watch a whole watchlist for deals or price moves, and what each watch found lately. */
export function DealAlerts() {
  const s = useStore();
  const [listId, setListId] = useState(() => activeWatchlist(s).id);
  const [pct, setPct] = useState(30);
  const [dir, setDir] = useState<MoveDir>("below");
  const watches = s.dealWatches.filter((w) => s.watchlists.some((l) => l.id === w.listId));

  const add = () => startWatch(listId, dir, pct);

  return (
    <div class="deals">
      <p class="section-label">{t(s.lang, "dealAlerts")}</p>
      <div class="deals-form">
        <p class="small muted">{t(s.lang, "dealAlertsHint")}</p>
        <label class="field">
          <span>{t(s.lang, "dealList")}</span>
          <select value={listId} onChange={(e) => setListId((e.target as HTMLSelectElement).value)}>
            {s.watchlists.map((l) => <option value={l.id}>{loc(l.name, s.lang)}</option>)}
          </select>
        </label>
        <p class="sheet-label">{t(s.lang, "dealDirection")}</p>
        <div class="seg" role="group">
          {(["below", "above", "both"] as const).map((d) => (
            <button type="button" class={d === dir ? "on" : ""} aria-pressed={d === dir} onClick={() => setDir(d)}>{t(s.lang, DIR_LABEL[d])}</button>
          ))}
        </div>
        <p class="sheet-label">{t(s.lang, dir === "below" ? "dealThreshold" : "dealBy")}</p>
        <div class="seg" role="group">
          {DEAL_STEPS.map((n) => (
            <button type="button" class={n === pct ? "on" : ""} aria-pressed={n === pct} onClick={() => setPct(n)}>{n}%</button>
          ))}
        </div>
        <button type="button" class="btn wide" onClick={add}>{t(s.lang, "dealWatch")} · {houseLabel(houseId(s), s.lang)}</button>
      </div>
      {watches.map((w) => <Watch key={w.id} id={w.id} />)}
    </div>
  );
}

function Watch({ id }: { id: string }) {
  const s = useStore();
  const watch = s.dealWatches.find((w) => w.id === id)!;
  const catalog = useCatalog();
  const meta = useMeta();
  const quotes = useQuotes(watch.house);
  const list = s.watchlists.find((l) => l.id === watch.listId)!;
  const since = Date.now() / 1000 - 86_400;
  const hits = Object.entries(watch.reported).filter(([, at]) => at > since).sort((a, b) => b[1] - a[1]).map(([itemId]) => Number(itemId));

  /** Open an item in the watch's auction house, so the chart shows the price that was reported. */
  const open = (itemId: number) => {
    setState(realmOf(watch.house) ?? {});
    openChart(itemId);
  };

  return (
    <div class="deal-watch">
      <div class="row">
        <div class="row-main">
          <span class="row-name">
            <span class="name">{loc(list.name, s.lang)}</span>
            <span class="sub">{houseLabel(watch.house, s.lang)} · {watchRule(dirOf(watch), watch.pct, s.lang)}</span>
          </span>
        </div>
        <button type="button" class="icon-btn danger" aria-label={`${t(s.lang, "remove")} ${loc(list.name, s.lang)}`} onClick={() => setState((st) => ({ dealWatches: st.dealWatches.filter((x) => x.id !== id) }))}>
          <Icon name="trash" size={20} />
        </button>
      </div>
      {hits.length === 0 ? (
        <p class="hint">{t(s.lang, "dealNone")}</p>
      ) : (
        <>
          <p class="hint">{t(s.lang, "dealRecent")}</p>
          <ul class="rows deal-hits">
            {hits.map((itemId) => {
              const item = catalog.data?.get(itemId);
              const quote = quotes.data?.get(itemId);
              return (
                <li key={itemId} class="row">
                  <button type="button" class="row-main no-pill" onClick={() => open(itemId)}>
                    <ItemIcon item={item} meta={meta.data} />
                    <span class="row-name">
                      <span class={`name q${item?.quality ?? 1}`}>{item?.name[s.lang] ?? `#${itemId}`}</span>
                      <span class="sub">{t(s.lang, "avg7dShort")} <Money copper={quote?.avg7d} lang={s.lang} short /></span>
                    </span>
                    <span class="row-price"><Money copper={quote?.min} lang={s.lang} short /></span>
                  </button>
                </li>
              );
            })}
          </ul>
        </>
      )}
    </div>
  );
}
