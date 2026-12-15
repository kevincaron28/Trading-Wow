/**
 * Keeps the Android home-screen widget filled (android/.../GoldCandleWidget.java): the app sends ready rows each time
 * the active watchlist, house or prices change, and gives the background runner what it needs to refresh them about
 * every 30 minutes while the app is closed (public/runners/alerts.js, "syncWidget"). Android only; nothing on the web.
 */
import { Capacitor, registerPlugin } from "@capacitor/core";
import type { MoversData, WidgetData } from "../lib/widget";
import type { Lang } from "../lib/i18n";

interface WidgetPlugin {
  update(options: { rows: string }): Promise<void>;
  /** Since the movers widget (native build of 15 Dec 2026); older builds reject it. */
  updateMovers(options: { movers: string }): Promise<void>;
}
const Widget = registerPlugin<WidgetPlugin>("GoldCandleWidget");
/** Must match capacitor.config.ts > plugins.BackgroundRunner.label. */
const LABEL = "top.kcaron.goldline.alerts";

let last = "";
export async function updateWidget(data: WidgetData, config: { house: number; items: number[]; names: Record<number, string>; lang: Lang }): Promise<void> {
  if (!Capacitor.isNativePlatform()) return;
  const text = JSON.stringify({ ...data, updated: 0 });
  if (text === last) return;
  last = text;
  try {
    await Widget.update({ rows: JSON.stringify(data) });
  } catch {
    // An app built before the widget (the web bundle can be newer than the native build): nothing to update.
  }
  try {
    const { BackgroundRunner } = await import("@capacitor/background-runner");
    await BackgroundRunner.dispatchEvent({ label: LABEL, event: "syncWidget", details: { title: data.title, houseLabel: data.house, ...config } });
  } catch {
    // The widget still shows the app's last rows.
  }
}

let lastMovers = "";
/** Same for the "Market movers" widget: ready rows now, and the house plus candidate names for the runner. */
export async function updateMoversWidget(data: MoversData, config: { house: number; names: Record<number, string>; lang: Lang }): Promise<void> {
  if (!Capacitor.isNativePlatform()) return;
  const text = JSON.stringify({ ...data, updated: 0, names: config.names });
  if (text === lastMovers) return;
  lastMovers = text;
  try {
    await Widget.updateMovers({ movers: JSON.stringify(data) });
  } catch {
    // A native build without the movers widget.
  }
  try {
    const { BackgroundRunner } = await import("@capacitor/background-runner");
    await BackgroundRunner.dispatchEvent({ label: LABEL, event: "syncMovers", details: { title: data.title, houseLabel: data.house, ...config } });
  } catch {
    // The widget still shows the app's last rows.
  }
}
