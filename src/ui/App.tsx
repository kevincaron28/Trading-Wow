import { useEffect, useRef, useState } from "preact/hooks";
import { Capacitor, SystemBars, SystemBarsStyle } from "@capacitor/core";
import { dismissInstallTip, showInstallTip } from "../app/webApp";
import { houseUpdated, isOffline, loadCatalog, loadMeta, loadQuotes, onOfflineChange } from "../data/live";
import { nextUpdate, staleHours } from "../lib/live";
import { checkForUpdates, markAppReady } from "../app/updates";
import { UpdateBanner } from "./UpdateBanner";
import { evaluateAlerts, isPctAlert, runnerAlert, type PriceAlert } from "../lib/alerts";
import { dirOf, evaluateDealWatch, mergeReported, runnerWatch, type DealHit, type DealWatch } from "../lib/dealAlerts";
import { systemNotify } from "../app/notify";
import { t, type MessageKey, loc, colon, percentSign } from "../lib/i18n";
import { formatMoney } from "../lib/money";
import type { Quote } from "../lib/quotes";
import { activeWatchlist, getState, houseId, setState, useStore, type Tab } from "../app/store";
import { updateMoversWidget, updateWidget } from "../app/widget";
import { WIDGET_ROWS, moverCandidates, widgetMovers, widgetRows } from "../lib/widget";
import { overviewClass, type ClassOf } from "../lib/overview";
import { ensureNotificationPermission, popBackgroundFired, syncBackgroundAlerts } from "../app/background";
import { EXIT_WINDOW_MS, closeOnEscape, exitOnBack, handleBack } from "../app/back";
import { watchKeyboard } from "../app/keyboard";
import { askForReview, reviewDue } from "../app/rate";
import { startAds } from "../app/ads";
import { startBilling } from "../app/removeAds";
import { bumpRefresh, useMeta, useRefreshVersion } from "./data";
import { AlertsScreen, houseLabel } from "./AlertsScreen";
import { ExploreScreen } from "./ExploreScreen";
import { MenuScreen } from "./MenuScreen";
import { OverviewScreen } from "./OverviewScreen";
import { Icon } from "./parts";
import { SearchScreen } from "./SearchScreen";
import { ShowsScreen } from "./ShowsScreen";
import { WatchlistScreen } from "./WatchlistScreen";
import { Onboarding } from "./Onboarding";
import { lazyScreen } from "./lazy";

/** The chart screen and its library load on first use (or a moment after start), not with the first screen. */
const ChartScreen = lazyScreen(() => import("./ChartScreen").then((m) => m.ChartScreen));

const TABS: { id: Tab; icon: string; label: MessageKey }[] = [
  { id: "overview", icon: "pulse", label: "tabOverview" },
  { id: "watchlist", icon: "list", label: "tabWatchlist" },
  { id: "chart", icon: "chart", label: "tabChart" },
  { id: "explore", icon: "explore", label: "tabExplore" },
  { id: "alerts", icon: "bell", label: "tabAlerts" },
  { id: "menu", icon: "menu", label: "tabMenu" },
];

/** Check active alerts and deal watches against fresh quotes; notify for what fired. */
async function checkAlerts(): Promise<void> {
  const before = getState();
  const watched = (st: typeof before) => st.dealWatches.filter((w) => st.watchlists.some((l) => l.id === w.listId));
  const wanted = [...before.alerts.filter((a) => a.active), ...watched(before)];
  if (wanted.length === 0) return;
  const houses = [...new Set(wanted.map((a) => a.house))];
  const quoteMaps = new Map<number, Map<number, Quote>>();
  // A house whose prices are stale (or unknown) gets no alerts: an old lowest buyout is usually gone (audit S6).
  const meta = await loadMeta(true).catch(() => null);
  const fresh = houses.filter((h) => {
    const at = houseUpdated(meta?.houses.find((x) => x.id === h));
    return at != null && staleHours(at, Date.now() / 1000) == null;
  });
  await Promise.all(fresh.map(async (h) => quoteMaps.set(h, await loadQuotes(h, true).catch(() => new Map<number, Quote>()))));
  // From here to setState nothing waits, so two checks running at once cannot report the same thing twice.
  const state = getState();
  const now = Math.floor(Date.now() / 1000);
  const { alerts, fired } = evaluateAlerts(state.alerts, (h) => quoteMaps.get(h), now);
  const found: { watch: DealWatch; hits: DealHit[] }[] = [];
  let dealsChanged = false;
  const dealWatches = state.dealWatches.map((watch) => {
    const list = state.watchlists.find((l) => l.id === watch.listId);
    const quotes = quoteMaps.get(watch.house);
    if (!list || !quotes?.size) return watch;
    const result = evaluateDealWatch(watch, list.items, quotes, now);
    if (result.watch !== watch) dealsChanged = true;
    if (result.hits.length) found.push(result);
    return result.watch;
  });
  if (fired.length || dealsChanged) setState({ alerts, dealWatches });
  if (fired.length) await notify("alertFired", await alertLines(fired));
  // Deals (under the average) and price moves (jumps, or either way) are told apart in the title.
  const deals = found.filter((f) => dirOf(f.watch) === "below");
  const moves = found.filter((f) => dirOf(f.watch) !== "below");
  if (deals.length) await notify("dealFired", await dealLines(deals));
  if (moves.length) await notify("moveFired", await dealLines(moves));
}

/** "Prices are N hours old" under the top of every screen while the selected house's snapshot is stale. */
function StaleBar() {
  const s = useStore();
  const meta = useMeta();
  const [now, setNow] = useState(() => Date.now() / 1000);
  useEffect(() => {
    const id = setInterval(() => setNow(Date.now() / 1000), 60_000);
    return () => clearInterval(id);
  }, []);
  const hours = staleHours(houseUpdated(meta.data?.houses.find((h) => h.id === houseId(s))), now);
  if (hours == null) return null;
  return <p class="stale-bar" role="status">{t(s.lang, "stalePrices").replace("{n}", String(hours))}</p>;
}

/** iPhone or iPad in Safari: how to add GoldCandle to the home screen (once, until closed). */
function InstallTip() {
  const s = useStore();
  const [shown, setShown] = useState(showInstallTip);
  if (!shown) return null;
  return (
    <p class="stale-bar install-tip" role="note">
      <span>{t(s.lang, "installTip")}</span>
      <button type="button" class="install-tip-close" aria-label={t(s.lang, "close")} onClick={() => { dismissInstallTip(); setShown(false); }}>×</button>
    </p>
  );
}

/** What the background runner fired while the app was closed: mark it here too. */
async function collectBackgroundFired(): Promise<void> {
  const { fired, deals } = await popBackgroundFired();
  if (fired.length === 0 && Object.keys(deals).length === 0) return;
  const now = Math.floor(Date.now() / 1000);
  setState((st) => ({
    alerts: st.alerts.map((a) => (fired.includes(a.id) && a.active ? { ...a, active: false, triggeredAt: now } : a)),
    dealWatches: mergeReported(st.dealWatches, deals),
  }));
}

/** Checks run one after another, each collecting the runner's results first, so nothing is reported twice. */
let lastCheck: Promise<void> = Promise.resolve();
function runAlertCheck(): void {
  lastCheck = lastCheck.then(collectBackgroundFired).then(checkAlerts).catch(() => {});
}

async function alertLines(fired: PriceAlert[]): Promise<string[]> {
  const { lang } = getState();
  const catalog = await loadCatalog().catch(() => null);
  return fired.map((a) => {
    const name = catalog?.get(a.itemId)?.name[lang] ?? `#${a.itemId}`;
    if (isPctAlert(a)) return `${name} ${t(lang, a.op === "above" ? "alertPctAbove" : "alertPctBelow").replace("{n}", String(a.pct))}`;
    return `${name} ${t(lang, a.op === "above" ? "alertAbove" : "alertBelow")} ${formatMoney(a.price, lang)}`;
  });
}

/** One line per watch: its list, then the three best deals and how many more. */
async function dealLines(found: { watch: DealWatch; hits: DealHit[] }[]): Promise<string[]> {
  const { lang, watchlists } = getState();
  const catalog = await loadCatalog().catch(() => null);
  return found.map(({ watch, hits }) => {
    const list = ((n) => (n ? loc(n, lang) : ""))(watchlists.find((l) => l.id === watch.listId)?.name);
    const best = hits.slice(0, 3).map((h) => `${catalog?.get(h.itemId)?.name[lang] ?? `#${h.itemId}`} ${formatMoney(h.price, lang)} (${h.up ? "+" : "-"}${Math.floor(h.discount)}${percentSign(lang)})`);
    const more = hits.length > 3 ? ` ${t(lang, "andMore").replace("{n}", String(hits.length - 3))}` : "";
    return `${list}${colon(lang)}${best.join(", ")}${more}`;
  });
}

async function notify(title: "alertFired" | "dealFired" | "moveFired", lines: string[]): Promise<void> {
  const { lang } = getState();
  const shown = await systemNotify(t(lang, title), lines);
  // On the website the banner shows too: the browser may hide its notification (do not disturb).
  if (shown && Capacitor.isNativePlatform()) return;
  window.dispatchEvent(new CustomEvent("goldline:toast", { detail: { title: t(lang, title), text: lines.join("\n") } }));
}

export function App() {
  const s = useStore();
  const refreshVersion = useRefreshVersion();
  const [searching, setSearching] = useState(false);
  const [toast, setToast] = useState<{ title: string; text: string } | null>(null);
  const [offline, setOfflineState] = useState(isOffline());
  useEffect(() => onOfflineChange(setOfflineState), []);
  const [exitHint, setExitHint] = useState(0);
  useEffect(() => watchKeyboard(), []);
  useEffect(() => closeOnEscape(), []);
  useEffect(() => {
    const id = setTimeout(() => void ChartScreen.preload().catch(() => {}), 2_000);
    return () => clearTimeout(id);
  }, []);
  useEffect(() => {
    if (!exitHint) return;
    const id = setTimeout(() => setExitHint(0), EXIT_WINDOW_MS);
    return () => clearTimeout(id);
  }, [exitHint]);

  // The Android app's banner, with Google's consent question first: only once the welcome tour is done.
  useEffect(() => {
    if (s.onboarded) {
      void startBilling();
      startAds();
    }
  }, [s.onboarded]);

  // Google Play's rating window: only after an add made since the app opened (never at launch), once the search is closed.
  const addsAtStart = useRef(getState().itemsAdded);
  useEffect(() => {
    if (searching || !reviewDue(getState(), addsAtStart.current)) return;
    const id = setTimeout(() => {
      void askForReview().then((asked) => asked && setState({ reviewAsked: true }));
    }, 1_500);
    return () => clearTimeout(id);
  }, [s.itemsAdded, searching]);

  // Android back button: close the open search, sheet or page, else go to the market overview, else leave the app on a
  // second press.
  useEffect(() => {
    if (!Capacitor.isNativePlatform()) return;
    let remove: (() => void) | undefined;
    void import("@capacitor/app").then(({ App: NativeApp }) =>
      NativeApp.addListener("backButton", () => {
        if (handleBack()) return;
        if (getState().tab !== "overview") setState({ tab: "overview" });
        else if (exitOnBack(Date.now())) void NativeApp.exitApp();
        else setExitHint(Date.now());
      }).then((h) => (remove = () => void h.remove())),
    );
    return () => remove?.();
  }, []);

  // Keep the background runner (alerts while the app is closed) in step with the app's alerts.
  useEffect(() => {
    if (s.alerts.some((a) => a.active) || s.dealWatches.length > 0) void ensureNotificationPermission();
    const deals = s.dealWatches.flatMap((w) => {
      const list = s.watchlists.find((l) => l.id === w.listId);
      return list ? [{ ...w, listName: loc(list.name, s.lang), items: list.items }] : [];
    });
    const ids = [...s.alerts.map((a) => a.itemId), ...deals.flatMap((d) => d.items)];
    void loadCatalog()
      .then((catalog) => Object.fromEntries(ids.map((id) => [id, catalog.get(id)?.name[s.lang] ?? `#${id}`])))
      .catch(() => ({}))
      .then((names) => syncBackgroundAlerts(s.alerts.map(runnerAlert), s.lang, names, deals.map(runnerWatch)));
  }, [s.alerts, s.dealWatches, s.watchlists, s.lang]);

  // The home-screen widget (Android): the active watchlist's first items in the selected house.
  useEffect(() => {
    if (!Capacitor.isNativePlatform()) return;
    const list = activeWatchlist(s);
    const house = houseId(s);
    const items = list.items.slice(0, WIDGET_ROWS);
    void Promise.all([loadQuotes(house).catch(() => null), loadCatalog().catch(() => null)]).then(([quotes, catalog]) => {
      if (!quotes) return;
      const name = (id: number) => catalog?.get(id)?.name[s.lang] ?? `#${id}`;
      const names = Object.fromEntries(items.map((id) => [id, name(id)]));
      void updateWidget(
        { title: loc(list.name, s.lang), house: houseLabel(house, s.lang), updated: Math.floor(Date.now() / 1000), rows: widgetRows(items, quotes, name, s.lang) },
        { house, items, names, lang: s.lang },
      );
    });
  }, [s.activeList, s.watchlists, houseId(s), s.lang, refreshVersion]);

  // The "Market movers" widget (Android): the selected house's biggest 24-hour risers and fallers.
  useEffect(() => {
    if (!Capacitor.isNativePlatform()) return;
    const house = houseId(s);
    void Promise.all([loadQuotes(house).catch(() => null), loadCatalog().catch(() => null)]).then(([quotes, catalog]) => {
      if (!quotes || !catalog) return;
      const name = (id: number) => catalog.get(id)?.name[s.lang] ?? `#${id}`;
      const classOf: ClassOf = (id) => overviewClass(catalog.get(id));
      const names = Object.fromEntries(moverCandidates(quotes.values(), classOf).map((id) => [id, name(id)]));
      void updateMoversWidget(
        { title: t(s.lang, "biggestMovers"), house: houseLabel(house, s.lang), updated: Math.floor(Date.now() / 1000), ...widgetMovers(quotes.values(), classOf, name, s.lang) },
        { house, names, lang: s.lang },
      );
    });
  }, [houseId(s), s.lang, refreshVersion]);

  // A new or changed deal watch is checked right away.
  useEffect(() => {
    if (s.dealWatches.length > 0) runAlertCheck();
  }, [s.dealWatches.map((w) => `${w.id}:${w.pct}:${dirOf(w)}`).join()]);

  useEffect(() => {
    document.documentElement.lang = s.lang;
    const dark = s.theme === "dark" || (s.theme === "system" && matchMedia("(prefers-color-scheme: dark)").matches);
    document.documentElement.dataset.theme = dark ? "dark" : "light";
    // The window behind the status and navigation bars is always GoldCandle's dark background: keep their icons light.
    if (Capacitor.isNativePlatform()) void SystemBars.setStyle({ style: SystemBarsStyle.Dark }).catch(() => {});
  }, [s.lang, s.theme]);

  useEffect(() => {
    const onToast = (e: Event) => {
      setToast((e as CustomEvent<{ title: string; text: string }>).detail);
      setTimeout(() => setToast(null), 8000);
    };
    window.addEventListener("goldline:toast", onToast);
    // New snapshots arrive about hourly: refresh every 10 minutes while open, and when the app comes back.
    const tick = () => {
      bumpRefresh();
      runAlertCheck();
    };
    const timer = setInterval(tick, 10 * 60_000);
    const onVisible = () => document.visibilityState === "visible" && tick();
    document.addEventListener("visibilitychange", onVisible);
    runAlertCheck();
    return () => {
      clearInterval(timer);
      document.removeEventListener("visibilitychange", onVisible);
      window.removeEventListener("goldline:toast", onToast);
    };
  }, []);

  // Updates: confirm this bundle started (else the updater rolls back), then check on launch and every 6 hours.
  useEffect(() => {
    void markAppReady();
    void checkForUpdates();
    const id = setInterval(() => void checkForUpdates(), 6 * 3_600_000);
    return () => clearInterval(id);
  }, []);

  // Live prices: once the expected update time has passed, check meta.json every minute while the app is visible.
  // When newer prices are published, reload the screens and pulse the prices for a moment.
  useEffect(() => {
    let lastSeen: number | null = null;
    let stopped = false;
    const check = async () => {
      if (stopped || document.visibilityState !== "visible") return;
      try {
        const meta = await loadMeta(true);
        if (lastSeen != null && meta.updated > lastSeen) {
          bumpRefresh();
          runAlertCheck();
          document.body.classList.remove("fresh-data");
          void document.body.offsetWidth;
          document.body.classList.add("fresh-data");
          setTimeout(() => document.body.classList.remove("fresh-data"), 2_600);
        }
        lastSeen = meta.updated;
      } catch {
        // Offline or the data host is slow: try again next minute.
      }
    };
    void check();
    const id = setInterval(() => {
      const house = getState();
      void loadMeta().then((meta) => {
        const h = meta.houses.find((x) => x.id === houseId(house));
        const next = nextUpdate(houseUpdated(h), meta.updated, Date.now() / 1000);
        if (!next || next.due) void check();
      }).catch(() => void check());
    }, 60_000);
    return () => {
      stopped = true;
      clearInterval(id);
    };
  }, []);

  // A new tab or a newly opened chart starts at the top (the scroll position of the previous screen does not carry over).
  useEffect(() => { document.querySelector(".content")?.scrollTo({ top: 0 }); }, [s.tab, s.chartItem]);
  // Leaving the episode list stops the episode playing there (the player closes with it).
  useEffect(() => { if (s.tab !== "shows" && getState().showVideo) setState({ showVideo: null }); }, [s.tab]);

  return (
    <div class="app">
      {offline && <p class="offline-bar" role="status">{t(s.lang, "offline")}</p>}
      <StaleBar />
      <InstallTip />
      <UpdateBanner />
      {/* While the welcome screens are open, the app behind them is inert: Android's WebView ignores aria-modal, so
          TalkBack (and the emulator smoke test) would otherwise read and tap the hidden tabs. */}
      <main class="content" inert={!s.onboarded} aria-hidden={!s.onboarded || undefined}>
        {s.tab === "overview" && <OverviewScreen />}
        {s.tab === "watchlist" && <WatchlistScreen onSearch={() => setSearching(true)} />}
        {s.tab === "chart" && <ChartScreen />}
        {s.tab === "explore" && <ExploreScreen />}
        {s.tab === "shows" && <ShowsScreen />}
        {s.tab === "alerts" && <AlertsScreen />}
        {s.tab === "menu" && <MenuScreen />}
      </main>
      {/* Room for the native ad banner, which is drawn over it: no height unless an ad is on screen. */}
      <div class="ad-slot" aria-hidden="true" />
      <nav class="tabbar" aria-label="GoldCandle" inert={!s.onboarded} aria-hidden={!s.onboarded || undefined}>
        {TABS.map((tab) => (
          <button type="button" class={tab.id === s.tab ? "on" : ""} aria-current={tab.id === s.tab ? "page" : undefined} onClick={() => setState({ tab: tab.id })}>
            <Icon name={tab.icon} />
            <span>{t(s.lang, tab.label)}</span>
            {tab.id === "alerts" && (s.alerts.some((a) => !a.active && a.triggeredAt && a.triggeredAt > Date.now() / 1000 - 86_400) || s.dealWatches.some((w) => Object.values(w.reported).some((at) => at > Date.now() / 1000 - 86_400))) && <i class="badge" />}
          </button>
        ))}
      </nav>
      {searching && <SearchScreen onClose={() => setSearching(false)} />}
      {!s.onboarded && <Onboarding />}
      {exitHint > 0 && <p class="snackbar" role="status">{t(s.lang, "backToExit")}</p>}
      {toast && (
        <div class="toast" role="status" onClick={() => setToast(null)}>
          <b>{toast.title}</b>
          <span>{toast.text}</span>
        </div>
      )}
    </div>
  );
}
