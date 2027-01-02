#!/usr/bin/env node
/**
 * Phone-size screenshots of a watchlist with its change switch (PR review, .github/workflows/goldcandle-watchlist-screens.yml):
 *
 *   npx vite build && node scripts/watchlist-screens.mjs --out watchlist-screens
 *
 * Serves dist/ on 127.0.0.1. Prices come from the real data host; the ten items of the list shown (Kevin's "Holy Pally
 * Raid", PvP Horde) are replaced by their real rows of 2 Jan 2027, 02:00 UTC (scripts/fixtures/), worked out with
 * collector/store.ts, so the 7-day change shows before the collector publishes it and the pictures never move.
 * With the 24h and 7d list: the whole list's own change above it, and the sheet that explains it (src/lib/basket.ts).
 * --log 1 also prints every picture as base64 lines in the run log.
 */
import { createServer } from "node:http";
import { mkdirSync, readFileSync, statSync } from "node:fs";
import { extname, join, normalize, resolve } from "node:path";
import { chromium } from "playwright";

const TYPES = { ".html": "text/html", ".js": "text/javascript", ".css": "text/css", ".json": "application/json", ".svg": "image/svg+xml", ".png": "image/png", ".jpg": "image/jpeg", ".woff2": "font/woff2", ".webmanifest": "application/manifest+json", ".md": "text/plain" };
const o = { dist: "dist", port: "4793", out: "watchlist-screens" };
const argv = process.argv.slice(2);
for (let i = 0; i < argv.length; i += 2) o[argv[i].replace(/^--/, "")] = argv[i + 1];
const LIST = [13444, 13443, 20520, 20747, 249870, 21151, 284869, 10646, 13458, 13459];
const fixture = JSON.parse(readFileSync(new URL("./fixtures/holy-pally-raid-2027-01-02.json", import.meta.url), "utf8"));

function serve(root, port) {
  const base = resolve(root);
  const server = createServer((req, res) => {
    const path = normalize(decodeURIComponent(new URL(req.url, "http://x").pathname)).replace(/^([/\\])+/, "");
    const file = join(base, path || "index.html");
    try {
      if (!file.startsWith(base) || !statSync(file).isFile()) throw new Error("not a file");
      res.writeHead(200, { "Content-Type": TYPES[extname(file)] ?? "application/octet-stream" });
      res.end(readFileSync(file));
    } catch {
      res.writeHead(404);
      res.end();
    }
  });
  return new Promise((ok) => server.listen(Number(port), "127.0.0.1", () => ok(server)));
}

const server = await serve(o.dist, o.port);
const url = `http://127.0.0.1:${o.port}/`;
mkdirSync(o.out, { recursive: true });
const browser = await chromium.launch();
const problems = [];
const shots = [];

async function open(lang, width, height) {
  const ctx = await browser.newContext({ viewport: { width, height }, deviceScaleFactor: 2, colorScheme: "dark", locale: lang === "fr" ? "fr-CA" : "en-US" });
  await ctx.route(/\/latest\/113\.json/, async (route) => {
    const res = await route.fetch();
    const file = await res.json();
    await route.fulfill({ response: res, json: { ...file, items: { ...file.items, ...fixture.items } } });
  });
  await ctx.addInitScript(([l, items]) => {
    if (!localStorage.getItem("goldline:v2")) localStorage.setItem("goldline:v2", JSON.stringify({ onboarded: true, lang: l, realm: "pvp", faction: "horde", activeList: "custom-pally", watchlists: [{ id: "custom-pally", name: { en: "Holy Pally Raid", fr: "Holy Pally Raid" }, items }] }));
  }, [lang, LIST]);
  const page = await ctx.newPage();
  page.on("pageerror", (e) => problems.push(`${lang} page error: ${e.message}`));
  await page.goto(url);
  await page.waitForSelector(".tabbar", { timeout: 60_000 });
  await page.locator(".tabbar button").nth(1).click();
  await page.waitForSelector(".wl-row .pill", { timeout: 60_000 });
  return { ctx, page };
}

async function run(lang, first, width = 390, height = 844) {
  const { ctx, page } = await open(lang, width, height);
  const shot = async (n, name) => {
    // Nothing wider than the screen, and the switch never over the Price label (small phones, long words).
    const wide = await page.evaluate(() => document.documentElement.scrollWidth > window.innerWidth + 1);
    if (wide) problems.push(`${lang} ${width}px: ${name} is wider than the screen`);
    const over = await page.evaluate(() => {
      const head = document.querySelector(".table-head");
      const sw = head?.querySelector(".window-toggle")?.getBoundingClientRect();
      const price = head?.querySelectorAll(":scope > button")[1]?.getBoundingClientRect();
      const name = head?.querySelectorAll(":scope > button")[0]?.getBoundingClientRect();
      return !!sw && !!price && !!name && (price.right > sw.left || name.right > price.left || sw.right > window.innerWidth);
    });
    if (over) problems.push(`${lang} ${width}px: ${name}: the column labels overlap`);
    if (await page.evaluate(() => [...document.querySelectorAll(".wl-row")].some((li) => li.querySelector(".row-price").getBoundingClientRect().right > li.querySelector(".pill").getBoundingClientRect().left))) problems.push(`${lang} ${width}px: ${name}: a price runs under its change`);
    await page.waitForTimeout(800);
    const path = join(o.out, `${first + n}-${name}-${lang}${width < 390 ? "-small" : ""}.jpg`);
    await page.screenshot({ path, type: "jpeg", quality: 84 });
    shots.push(path);
  };
  const windows = page.locator(".table-head .window-toggle button");
  if ((await windows.count()) !== 3) problems.push(`${lang}: the switch has ${await windows.count()} choices, not 3`);
  const pills = () => page.locator(".wl-row .pill").allTextContents();
  const day = await pills();
  await shot(0, "watchlist-24h");
  await windows.nth(2).click();
  const week = await pills();
  // Major Mana Potion, 99s 50c a week ago and 1g 16s 80c now: +17.39%.
  if (!/^\+17[.,]39/.test(week[0] ?? "")) problems.push(`${lang}: Major Mana Potion over 7 days shows ${week[0]}`);
  if (week.length !== LIST.length || week.some((x) => x === "–") || week.join() === day.join()) problems.push(`${lang}: the 7-day changes are missing (${week.join(" ")})`);
  await shot(1, "watchlist-7d");
  // The whole list: about +26% over the week and +8.5% over the day, then the sheet.
  const whole = async () => (await page.locator(".basket-row .pill").textContent()) ?? "";
  if (!/^\+26[.,]1/.test(await whole())) problems.push(`${lang}: the whole list over 7 days shows ${await whole()}`);
  await windows.nth(1).click();
  if (!/^\+8[.,]5/.test(await whole())) problems.push(`${lang}: the whole list over 24 hours shows ${await whole()}`);
  await page.locator(".basket-row").click();
  await page.waitForSelector(".basket-parts li");
  if ((await page.locator(".basket-parts li").count()) !== LIST.length) problems.push(`${lang}: the sheet does not list every item`);
  await shot(2, "whole-list-sheet");
  await ctx.close();
}

await Promise.all([run("en", 1), run("fr", 11), run("en", 21, 320, 568), run("fr", 31, 320, 568), run("de", 41, 320, 568), run("zh", 51, 320, 568), run("ko", 61, 320, 568)]);
await browser.close();
server.close();
if (o.log === "1") {
  for (const path of shots.sort()) {
    const b64 = readFileSync(path).toString("base64");
    console.log(`SHOT-BEGIN ${path}`);
    for (let i = 0; i < b64.length; i += 4000) console.log(`SHOT ${b64.slice(i, i + 4000)}`);
    console.log(`SHOT-END ${path}`);
  }
}
if (problems.length) {
  console.log("PROBLEMS:\n" + problems.join("\n"));
  process.exit(1);
}
console.log(`screenshots in ${o.out}`);
