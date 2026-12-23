#!/usr/bin/env node
/**
 * Phone-size screenshots of the Cooldown Crafts index (PR review, .github/workflows/goldcandle-cooldowns-screens.yml):
 *
 *   npx vite build && node scripts/cooldowns-screens.mjs --out cooldowns-screens
 *
 * Serves dist/ on 127.0.0.1 (prices come from the real data host) and, in English then French: 1 Explore > Markets >
 * Cooldowns, 2 the best craft opened (materials, prices, the materials-against-sale bars), 3 its price chart with the
 * materials line and crafting card, 4 the ready-made Cooldown crafts watchlist. --log 1 also prints every picture as
 * base64 lines in the run log.
 */
import { createServer } from "node:http";
import { mkdirSync, readFileSync, statSync } from "node:fs";
import { extname, join, normalize, resolve } from "node:path";
import { chromium } from "playwright";

const TYPES = { ".html": "text/html", ".js": "text/javascript", ".css": "text/css", ".json": "application/json", ".svg": "image/svg+xml", ".png": "image/png", ".jpg": "image/jpeg", ".woff2": "font/woff2", ".webmanifest": "application/manifest+json", ".md": "text/plain" };
const o = { dist: "dist", port: "4792", out: "cooldowns-screens" };
const argv = process.argv.slice(2);
for (let i = 0; i < argv.length; i += 2) o[argv[i].replace(/^--/, "")] = argv[i + 1];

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

async function run(lang, first, width = 390, height = 844) {
  const ctx = await browser.newContext({ viewport: { width, height }, deviceScaleFactor: 2, colorScheme: "dark", locale: lang === "fr" ? "fr-CA" : "en-US" });
  await ctx.addInitScript((l) => {
    if (!localStorage.getItem("goldline:v2")) localStorage.setItem("goldline:v2", JSON.stringify({ onboarded: true, lang: l, activeList: "cooldowns" }));
  }, lang);
  const page = await ctx.newPage();
  page.on("pageerror", (e) => problems.push(`${lang} page error: ${e.message}`));
  const shot = async (n, name, full = false) => {
    const path = join(o.out, `${first + n}-${name}-${lang}${width < 390 ? "-small" : ""}.jpg`);
    // Nothing may be wider than the screen (small phones, long French words).
    if (await page.evaluate(() => document.documentElement.scrollWidth > window.innerWidth + 1)) problems.push(`${lang} ${width}px: ${name} is wider than the screen`);
    await page.screenshot({ path, type: "jpeg", quality: 82, fullPage: full });
    shots.push(path);
  };
  const tab = (i) => page.locator(".tabbar button").nth(i).click();
  await page.goto(url);
  await page.waitForSelector(".tabbar", { timeout: 60_000 });

  // 1: Explore > Markets > Cooldowns.
  await tab(3);
  await page.locator(".mode-switch .seg button").nth(1).click();
  // Cooldowns is the 8th Explore view (VIEWS in src/ui/ExploreScreen.tsx); newer views come after it.
  await page.locator(".chips.wrap .chip").nth(7).click();
  await page.waitForSelector(".rows .row", { timeout: 60_000 });
  await page.waitForTimeout(2_500);
  if ((await page.locator(".rows .row").count()) < 10) problems.push(`${lang}: fewer than 10 cooldown crafts listed`);
  await shot(0, "cooldowns-list");

  // 2: the first craft opened.
  await page.locator(".rows .row .row-main").first().click();
  await page.waitForSelector(".cd-detail", { timeout: 10_000 });
  await page.locator(".cd-detail").scrollIntoViewIfNeeded();
  await page.waitForTimeout(1_000);
  if (!(await page.locator(".cd-detail .reagent").count())) problems.push(`${lang}: the opened craft lists no materials`);
  await shot(1, "cooldown-opened");

  // 3: its price chart with the materials line and the crafting card.
  await page.locator(".cd-detail .btn").click();
  await page.waitForTimeout(6_000);
  await shot(2, "cooldown-chart");
  await page.locator(".craft-card").first().scrollIntoViewIfNeeded().catch(() => problems.push(`${lang}: no crafting card on the chart`));
  await page.waitForTimeout(800);
  await shot(3, "cooldown-chart-materials");

  // 4: the ready-made Cooldown crafts watchlist.
  await tab(1);
  await page.waitForTimeout(4_000);
  await shot(4, "cooldown-watchlist");
  await ctx.close();
}

await run("en", 1);
await run("fr", 6);
// A small phone (320 x 568, the smallest screens the app supports), in French: the longest text.
await run("fr", 20, 320, 568);
await browser.close();
server.close();
if (o.log === "1") {
  for (const path of shots) {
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
