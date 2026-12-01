// Checks the ad banner of the debug app (Google's sample ad IDs) on a CI emulator:
//   node android-smoke.mjs <apk as released> <apk with consent failures ignored> <out folder>
// The page is read over the WebView's debugging port; the native ad view is found in the screen's view tree.
import { execFileSync } from "node:child_process";
import { mkdirSync, writeFileSync } from "node:fs";
import { join } from "node:path";

const [asIs, forced, out] = process.argv.slice(2);
const APP = "top.kcaron.goldline";
mkdirSync(out, { recursive: true });
const lines = [];
let failed = 0;
const note = (text) => { lines.push(text); console.log(text); writeFileSync(join(out, "results.txt"), lines.join("\n") + "\n"); };
const check = (ok, what) => { if (!ok) failed++; note(`${ok ? "PASS" : "FAIL"} ${what}`); };
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
const adb = (...args) => execFileSync("adb", args, { encoding: "utf8", maxBuffer: 64 * 1024 * 1024 });
const shell = (cmd) => adb("shell", cmd);
const shot = (name) => writeFileSync(join(out, `${name}.png`), execFileSync("adb", ["exec-out", "screencap", "-p"], { maxBuffer: 64 * 1024 * 1024 }));
const top = () => (shell("dumpsys activity activities").match(/(?:topResumedActivity|mResumedActivity)[=:].*?\s([\w.]+\/[\w.$]+)/) ?? [])[1] ?? "";
const inApp = () => top().startsWith(`${APP}/`);
const back = async (wait = 900) => { shell("input keyevent 4"); await sleep(wait); };

let socket;
let nextId = 0;
const waiting = new Map();
const send = (method, params = {}) => new Promise((resolve, reject) => {
  const id = ++nextId;
  const timer = setTimeout(() => { waiting.delete(id); reject(new Error(`${method} timed out`)); }, 20_000);
  waiting.set(id, (message) => { clearTimeout(timer); message.error ? reject(new Error(message.error.message)) : resolve(message.result); });
  socket.send(JSON.stringify({ id, method, params }));
});
const js = async (expression) => {
  const r = await send("Runtime.evaluate", { expression, returnByValue: true, awaitPromise: true });
  if (r.exceptionDetails) throw new Error(r.exceptionDetails.exception?.description ?? r.exceptionDetails.text);
  return r.result.value;
};
async function connect() {
  socket?.close();
  for (let i = 0; i < 60; i++) {
    const pid = shell(`pidof ${APP} || true`).trim();
    if (pid && shell("cat /proc/net/unix").includes(`webview_devtools_remote_${pid}`)) {
      adb("forward", "tcp:9222", `localabstract:webview_devtools_remote_${pid}`);
      const pages = await fetch("http://127.0.0.1:9222/json").then((r) => r.json()).catch(() => []);
      // The app's own page: the ad's web view can be listed too.
      const page = pages.find((p) => p.type === "page" && p.webSocketDebuggerUrl && /^https?:\/\/localhost/.test(p.url));
      if (page) {
        socket = new WebSocket(page.webSocketDebuggerUrl);
        await new Promise((resolve, reject) => { socket.onopen = resolve; socket.onerror = () => reject(new Error("socket failed")); });
        socket.onmessage = (e) => { const m = JSON.parse(e.data); waiting.get(m.id)?.(m); waiting.delete(m.id); };
        return;
      }
    }
    await sleep(2000);
  }
  throw new Error("the app's page never became reachable");
}
const q = JSON.stringify;
const exists = (selector) => js(`!!document.querySelector(${q(selector)})`);
async function until(expression, what, ms = 60_000) {
  const end = Date.now() + ms;
  while (Date.now() < end) {
    if (await js(expression)) return true;
    await sleep(500);
  }
  throw new Error(`waited too long for ${what}`);
}
const click = async (selector, index = 0, wait = 700) => {
  await js(`(() => { const e = [...document.querySelectorAll(${q(selector)})].at(${index}); if (!e) throw new Error("no element " + ${q(selector)}); e.click(); })()`);
  await sleep(wait);
};
const clickText = async (selector, text, wait = 900) => {
  await js(`(() => { const e = [...document.querySelectorAll(${q(selector)})].find((x) => x.textContent.trim().startsWith(${q(text)})); if (!e) throw new Error("no button " + ${q(text)}); e.scrollIntoView({ block: "center" }); e.click(); })()`);
  await sleep(wait);
};

/** Every view on screen whose class looks like a web view or an ad view, with its bounds in device pixels. */
function views() {
  for (let i = 0; i < 6; i++) {
    try {
      shell("rm -f /sdcard/ui.xml; uiautomator dump /sdcard/ui.xml");
      const xml = shell("cat /sdcard/ui.xml");
      const all = [...xml.matchAll(/<node [^>]*?class="([^"]+)"[^>]*?bounds="\[(\d+),(\d+)\]\[(\d+),(\d+)\]"/g)]
        .map((m) => ({ cls: m[1], left: Number(m[2]), top: Number(m[3]), right: Number(m[4]), bottom: Number(m[5]) }));
      if (all.length) { writeFileSync(join(out, "last-ui.xml"), xml); return all; }
    } catch { /* an animating ad can keep the screen from going idle */ }
  }
  return null;
}

/** What the page knows about the banner. */
const page = () => js(`(() => {
  const slot = document.querySelector(".ad-slot"); const bar = document.querySelector(".tabbar"); const screen = document.querySelector("main");
  const r = (e) => { if (!e) return null; const b = e.getBoundingClientRect(); return { top: b.top, bottom: b.bottom, height: b.height }; };
  return { ad: document.documentElement.hasAttribute("data-ad"), room: getComputedStyle(document.documentElement).getPropertyValue("--ad-h").trim(),
    slot: r(slot), bar: r(bar), main: r(screen), dpr: devicePixelRatio, width: innerWidth, height: innerHeight,
    barPad: bar ? parseFloat(getComputedStyle(bar).paddingBottom) : 0 };
})()`);

/** The ad view: a web view (or Google's AdView) that is not the full-screen page. */
function adViews(all) {
  const webs = all.filter((v) => v.cls === "android.webkit.WebView").sort((a, b) => (b.bottom - b.top) - (a.bottom - a.top));
  const pageView = webs[0];
  const ads = all.filter((v) => v !== pageView && /WebView$|AdView$/.test(v.cls) && v.bottom - v.top < 600 && v.bottom > v.top);
  return { pageView, ads };
}

async function bannerOn(name, wait = 45_000) {
  try { await until(`document.documentElement.hasAttribute("data-ad")`, "the banner", wait); } catch { /* reported below */ }
  await sleep(3000);
  const p = await page();
  shot(name);
  check(p.ad, `${name}: room is reserved for the banner (${p.room || "0"})`);
  if (!p.ad) return;
  const all = views();
  if (!all) { note(`INFO ${name}: the view tree could not be read; see the screenshot`); return; }
  const { pageView, ads } = adViews(all);
  if (!pageView || !ads.length) { check(false, `${name}: a native ad view is on screen (classes: ${[...new Set(all.map((v) => v.cls))].join(", ")})`); return; }
  const ad = { top: Math.min(...ads.map((v) => v.top)), bottom: Math.max(...ads.map((v) => v.bottom)) };
  const slotTop = pageView.top + p.slot.top * p.dpr, slotBottom = pageView.top + p.slot.bottom * p.dpr;
  const barTop = pageView.top + p.bar.top * p.dpr;
  note(`INFO ${name}: ad ${ad.top}-${ad.bottom}, room ${Math.round(slotTop)}-${Math.round(slotBottom)}, tab bar from ${Math.round(barTop)}, page view ${pageView.top}-${pageView.bottom}, dpr ${p.dpr}, tab bar padding ${p.barPad}`);
  check(ad.bottom <= barTop + 1, `${name}: the ad ends above the tab bar (${ad.bottom} <= ${Math.round(barTop)})`);
  check(ad.top >= slotTop - 2, `${name}: the ad starts inside its room, not over the page (${ad.top} >= ${Math.round(slotTop)})`);
  check(p.main.bottom <= p.slot.top + 1 && p.slot.bottom <= p.bar.top + 1, `${name}: page, room and tab bar do not overlap`);
}

async function bannerOff(name) {
  await sleep(2500);
  const p = await page();
  shot(name);
  check(!p.ad && (!p.slot || p.slot.height === 0), `${name}: no room is reserved (${p.room || "0"})`);
  const all = views();
  if (!all) { note(`INFO ${name}: the view tree could not be read; see the screenshot`); return; }
  const { ads } = adViews(all);
  check(ads.length === 0, `${name}: no ad view on screen${ads.length ? ` (${ads.map((v) => `${v.cls} ${v.top}-${v.bottom}`).join("; ")})` : ""}`);
}

const start = async () => { shell(`am start -W -n ${APP}/.MainActivity`); await connect(); };
const stop = async () => { shell(`am force-stop ${APP}`); await sleep(1500); };
const tab = async (index) => { await click(".tabbar button", index, 1500); };

async function main() {
  shell("settings put secure show_ime_with_hard_keyboard 1");
  shell("settings put global hide_error_dialogs 1");
  await sleep(30_000);
  shell("am broadcast -a android.intent.action.CLOSE_SYSTEM_DIALOGS");
  note(`Android ${shell("getprop ro.build.version.release").trim()}, ${shell("wm size").trim()}`);
  shell("logcat -c");

  // 1. The app exactly as built: tour first, then what Google's consent step answers for the sample app.
  adb("install", "-r", "-g", asIs);
  const pkg = shell(`dumpsys package ${APP}`);
  const installed = `${pkg.match(/versionName=(\S+)/)?.[1]} (${pkg.match(/versionCode=(\d+)/)?.[1]})`;
  check(installed === "1.3.0 (10300)", `version: installed ${installed}`);
  await start();
  await until(`!!document.querySelector(".onboarding")`, "the first-run walkthrough");
  await sleep(8000);
  await bannerOff("tour");
  for (let i = 0; i < 3; i++) await clickText(".onboarding button", "Next");
  await clickText(".onboarding button", "Start", 3000);
  try { await until(`document.documentElement.hasAttribute("data-ad")`, "the banner", 45_000); } catch { /* reported below */ }
  await sleep(2000);
  shot("as-built");
  note(`INFO as built: banner ${await js(`document.documentElement.hasAttribute("data-ad")`) ? "shown" : "not shown"}; on top: ${top()}`);
  const consent = await js(`Promise.race([window.Capacitor.Plugins.AdMob.requestConsentInfo().then((r) => JSON.stringify(r), (e) => "error: " + e.message), new Promise((r) => setTimeout(() => r("no answer in 20 s"), 20000))])`);
  note(`INFO as built: consent answer: ${consent}`);
  const unit = await js(`window.Capacitor.Plugins.AdConfig.get().then((r) => r.bannerUnit)`);
  check(unit === "ca-app-pub-3940256099942544/9214589741", `ids: the debug build asks for Google's sample banner (${unit})`);
  if (!inApp()) await back();
  await stop();

  // 2. The same app with a consent failure ignored (this test only), to check where the banner goes.
  adb("install", "-r", "-g", forced);
  await start();
  await until(`!!document.querySelector(".tabbar")`, "the app");
  const names = ["market", "lists", "chart", "explore", "alerts"];
  for (let i = 0; i < names.length; i++) { await tab(i); await bannerOn(`banner-${names[i]}`, i === 0 ? 60_000 : 20_000); }

  await tab(-1);
  await bannerOff("settings");
  await clickText(".menu-list button", "Help & FAQ");
  await bannerOff("help");
  await back();
  await clickText(".menu-list button", "Privacy policy");
  check(/Google AdMob/.test(await js(`document.querySelector(".page").textContent`)), "privacy: the policy names Google AdMob");
  await bannerOff("privacy");
  await back();
  await tab(0);
  await bannerOn("back-on-market", 20_000);

  // Search and the keyboard.
  await tab(1);
  await click(".topbar-actions .icon-btn", 1, 1500);
  await bannerOff("search");
  await js(`document.querySelector(".search-bar input").blur()`);
  const view = views()?.find((v) => v.cls === "android.webkit.WebView");
  const at = await js(`(() => { const r = document.querySelector(".search-bar input").getBoundingClientRect(); return { x: r.left + r.width / 2, y: r.top + r.height / 2, dpr: devicePixelRatio }; })()`);
  if (view) shell(`input tap ${Math.round(view.left + at.x * at.dpr)} ${Math.round(view.top + at.y * at.dpr)}`);
  await sleep(3000);
  await bannerOff("search-keyboard");
  await back(2000);
  if (await exists(".search-bar")) await click(".search-bar .icon-btn", 0);
  await bannerOn("after-search", 20_000);

  // A bottom sheet.
  await tab(2);
  await until(`!!document.querySelector(".symbol-price .money")`, "prices on the chart");
  await click(".topbar-actions .icon-btn", 2, 1500);
  await bannerOff("alert-sheet");
  await click(".sheet-head .icon-btn", 0);
  await bannerOn("after-sheet", 20_000);

  // Home and back: no second banner, same place.
  shell("input keyevent 3");
  await sleep(4000);
  shell(`am start -W -n ${APP}/.MainActivity`);
  await sleep(3000);
  await bannerOn("resumed", 20_000);

  // Turned sideways and back.
  shell("settings put system accelerometer_rotation 0; settings put system user_rotation 1");
  await sleep(8000);
  await bannerOn("landscape", 45_000);
  shell("settings put system user_rotation 0");
  await sleep(8000);
  await bannerOn("portrait-again", 45_000);

  // Gesture navigation has a bottom inset too: the banner must still clear the tab bar.
  shell("cmd overlay enable-exclusive --category com.android.internal.systemui.navbar.threebutton || true");
  await sleep(6000);
  await stop();
  await start();
  await until(`!!document.querySelector(".tabbar")`, "the app");
  await bannerOn("three-button-navigation", 60_000);
  shell("cmd overlay enable-exclusive --category com.android.internal.systemui.navbar.gestural || true");
  await sleep(6000);
  await stop();
  await start();
  await until(`!!document.querySelector(".tabbar")`, "the app");
  await bannerOn("gesture-navigation", 60_000);

  // No network: no ad, no empty space.
  await stop();
  shell("svc wifi disable; svc data disable");
  await sleep(4000);
  await start();
  await until(`!!document.querySelector(".tabbar")`, "the app");
  await sleep(20_000);
  await bannerOff("offline");
  shell("svc wifi enable; svc data enable");
}

try {
  await main();
} catch (e) {
  check(false, `stopped: ${e.message}`);
  try { shot("stopped"); } catch { /* no screen */ }
}
const crashes = adb("logcat", "-d", "-b", "crash").trim();
check(!crashes.includes(APP), "no crash of the app in the log");
if (crashes) writeFileSync(join(out, "crash.txt"), crashes.slice(-20_000));
const log = adb("logcat", "-d").split("\n").filter((l) => /Ads\b|AdMob|UserMessaging|consent|Capacitor\/Console/i.test(l));
writeFileSync(join(out, "ads-log.txt"), log.slice(-400).join("\n"));
note(`${failed} failure(s)`);
socket?.close();
process.exit(failed ? 1 : 0);
