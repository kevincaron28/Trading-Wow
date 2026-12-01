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

// "Ad privacy choices": the entry appears in Settings where Google asks for it, opens Google's form, and the banner
// comes back afterwards. Uses the helpers of the first part of ads-smoke.mjs (joined by ci-privacy.mjs).
async function main() {
  shell("settings put global hide_error_dialogs 1");
  await sleep(30_000);
  shell("am broadcast -a android.intent.action.CLOSE_SYSTEM_DIALOGS");
  shell("logcat -c");
  adb("install", "-r", "-g", asIs);
  await start();
  await until(`!!document.querySelector(".onboarding")`, "the first-run walkthrough");
  for (let i = 0; i < 3; i++) await clickText(".onboarding button", "Next");
  await clickText(".onboarding button", "Start", 3000);
  await bannerOn("first-banner", 60_000);
  await tab(-1);
  await bannerOff("settings");
  const listed = await js(`[...document.querySelectorAll(".menu-list button")].some((x) => x.textContent.includes("Ad privacy choices"))`);
  const answer = await js(`window.Capacitor.Plugins.AdMob.requestConsentInfo().then((r) => JSON.stringify(r), (e) => "error: " + e.message)`);
  note(`INFO consent answer: ${answer}`);
  check(listed === /"privacyOptionsRequirementStatus":"REQUIRED"/.test(answer), `privacy choices: listed (${listed}) exactly when Google asks for it`);
  if (listed) {
    await js(`[...document.querySelectorAll(".menu-list button")].find((x) => x.textContent.includes("Ad privacy choices")).scrollIntoView({ block: "center" })`);
    await sleep(800);
    shot("settings-entry");
    await clickText(".menu-list button", "Ad privacy choices", 8000);
    shot("privacy-form");
    const screen = shell("rm -f /sdcard/ui.xml; uiautomator dump /sdcard/ui.xml; cat /sdcard/ui.xml");
    const words = [...screen.matchAll(/text="([^"]{3,80})"/g)].map((m) => m[1]).slice(0, 25);
    note(`INFO on screen: ${top()} | ${words.join(" / ")}`);
    await back(2000);
    shot("after-form-back");
    if (!inApp()) { shell(`am start -W -n ${APP}/.MainActivity`); await sleep(2000); }
    // If Back does not close the form, a restart does.
    await stop();
    await start();
    await until(`!!document.querySelector(".tabbar")`, "the app");
  }
  await tab(0);
  await bannerOn("banner-after", 60_000);
}

try {
  await main();
} catch (e) {
  check(false, `stopped: ${e.message}`);
  try { shot("stopped"); } catch { /* no screen */ }
}
const crashes = adb("logcat", "-d", "-b", "crash").trim();
check(!crashes.includes(`Process: ${APP}`), "no crash of the app in the log");
if (crashes) writeFileSync(join(out, "crash.txt"), crashes.slice(-20_000));
note(`${failed} failure(s)`);
socket?.close();
process.exit(failed ? 1 : 0);
