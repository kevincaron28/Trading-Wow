/**
 * Keeps the Android home-screen widget filled (android/.../GoldCandleWidget.java): the app sends ready rows each time
 * the active watchlist, house or prices change, and gives the background runner what it needs to refresh them about
 * every 30 minutes while the app is closed (public/runners/alerts.js, "syncWidget"). Android only; nothing on the web.
 */
import { Capacitor, registerPlugin } from "@capacitor/core";
import type { WidgetData } from "../lib/widget";
import type { Lang } from "../lib/i18n";

interface WidgetPlugin { update(options: { rows: string }): Promise<void> }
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
