import { t, type Lang } from "../lib/i18n";
import { DealAlerts, QuickAlerts } from "./DealAlerts";
import { isPctAlert } from "../lib/alerts";
import { REALM_GROUPS, houseSetting, openChart, setState, useStore } from "../app/store";
import { useCatalog, useMeta } from "./data";
import { Icon, ItemIcon, Money, EmptyState } from "./parts";

export function houseLabel(house: number, lang: Lang): string {
  const where = houseSetting(house);
  if (!where) return `#${house}`;
  const group = REALM_GROUPS.find((g) => g.id === where.realm)!;
  const region = where.region === "us" ? "" : `${where.region.toUpperCase()} · `;
  return `${region}${group.label[lang]} · ${t(lang, where.faction === "blackwater" ? "blackwaterShort" : where.faction)}`;
}

export function AlertsScreen() {
  const s = useStore();
  const catalog = useCatalog();
  const meta = useMeta();
  const alerts = [...s.alerts].sort((a, b) => Number(b.active) - Number(a.active) || b.createdAt - a.createdAt);
  return (
    <section class="screen">
      <header class="topbar"><h1 class="title">{t(s.lang, "alerts")}</h1></header>
      <QuickAlerts />
      {alerts.length > 0 && <p class="section-label">{t(s.lang, "itemAlerts")}</p>}
      {alerts.length === 0 ? (
        s.dealWatches.length === 0 && <EmptyState art="bell" text={t(s.lang, "alertsEmpty")} />
      ) : (
        <ul class="rows">
          {alerts.map((a) => {
            const item = catalog.data?.get(a.itemId);
            return (
              <li key={a.id} class={`row ${a.active ? "" : "inactive"}`}>
                <button type="button" class="row-main alert-row" onClick={() => openChart(a.itemId)}>
                  <ItemIcon item={item} meta={meta.data} />
                  <span class="row-name">
                    <span class={`name q${item?.quality ?? 1}`}>{item?.name[s.lang] ?? `#${a.itemId}`}</span>
                    <span class="sub">
                      {t(s.lang, a.field === "market" ? "market" : "minBuyout")}{" "}
                      {isPctAlert(a) ? t(s.lang, a.op === "above" ? "alertPctAbove" : "alertPctBelow").replace("{n}", String(a.pct)) : <>{t(s.lang, a.op === "above" ? "alertAbove" : "alertBelow")} <Money copper={a.price} lang={s.lang} short /></>} · {houseLabel(a.house, s.lang)}
                    </span>
                  </span>
                  <span class={`pill ${a.active ? "flat" : "up"}`}>{t(s.lang, a.active ? "alertActive" : "alertTriggered")}</span>
                </button>
                {!a.active && (
                  <button type="button" class="icon-btn" aria-label={t(s.lang, "alertActive")} onClick={() => setState((st) => ({ alerts: st.alerts.map((x) => (x.id === a.id ? { ...x, active: true, triggeredAt: undefined } : x)) }))}>
                    <Icon name="refresh" size={20} />
                  </button>
                )}
                <button type="button" class="icon-btn danger" aria-label={t(s.lang, "remove")} onClick={() => setState((st) => ({ alerts: st.alerts.filter((x) => x.id !== a.id) }))}>
                  <Icon name="trash" size={20} />
                </button>
              </li>
            );
          })}
        </ul>
      )}
      <DealAlerts />
      <p class="hint">{t(s.lang, "alertNote")}</p>
    </section>
  );
}
