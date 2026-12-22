#!/usr/bin/env node
/**
 * Phone-size screenshots of the custom alerts (PR review, .github/workflows/goldcandle-alerts-screens.yml):
 *
 *   npx vite build && node scripts/alerts-screens.mjs --out alerts-screens
 *
 * Serves dist/ on 127.0.0.1 (prices come from the real data host) and, in English then French: 1 the chart's alert
 * sheet set to a percent over the 7-day average, 2 the Alerts tab with two ready-made alerts turned on and the new
 * item alert, 3 the list watch form set to jumps. --log 1 also prints every picture as base64 lines in the run log.
 */
import { createServer } from "node:http";
import { mkdirSync, readFileSync, statSync } from "node:fs";
import { extname, join, normalize, resolve } from "node:path";
import { chromium } from "playwright";

const TYPES = { ".html": "text/html", ".js": "text/javascript", ".css": "text/css", ".json": "application/json", ".svg": "image/svg+xml", ".png": "image/png", ".jpg": "image/jpeg", ".woff2": "font/woff2", ".webmanifest": "application/manifest+json", ".md": "text/plain" };
const o = { dist: "dist", port: "4791", out: "alerts-screens" };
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
    if (!localStorage.getItem("goldline:v2")) localStorage.setItem("goldline:v2", JSON.stringify({ onboarded: true, lang: l }));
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

  // 1: the chart's bell, set to a percent over the 7-day average.
  await tab(2);
  const bell = page.locator(".topbar .icon-btn").last();
  await bell.waitFor({ timeout: 60_000 });
  await page.waitForTimeout(3_000);
  await bell.click();
  await page.locator(".alert-mode button").nth(1).click();
  await page.locator(".sheet .seg").nth(1).locator("button").nth(1).click();
  await page.locator(".alert-pcts button").nth(1).click();
  await page.waitForTimeout(1_000);
  if (!(await page.locator(".sheet").getByText(/%/).count())) problems.push(`${lang}: no percent text in the alert sheet`);
  await shot(0, "alert-sheet-percent");
  await page.locator(".sheet .btn.wide").click();

  // 2: the Alerts tab with two ready-made alerts on, and the new item alert.
  await tab(4);
  await page.waitForSelector(".quick-alert", { timeout: 30_000 });
  await page.locator(".quick-alert").nth(0).click();
  await page.locator(".quick-alert").nth(2).click();
  await page.waitForTimeout(2_500);
  if ((await page.locator('.quick-alert[aria-pressed="true"]').count()) !== 2) problems.push(`${lang}: the ready-made alerts did not turn on`);
  if (!(await page.locator(".screen > .rows .sub").getByText(/20/).count())) problems.push(`${lang}: no percent item alert in the list`);
  await shot(1, "alerts-tab");

  // 3: the list watch form, set to jumps.
  await page.locator(".deals-form .seg").first().locator("button").nth(1).click();
  await page.locator(".deals-form").scrollIntoViewIfNeeded();
  await page.waitForTimeout(500);
  await shot(2, "list-watch-jumps");
  await page.locator(".deals-form .btn.wide").click();
  await page.waitForTimeout(1_500);
  await shot(3, "alerts-tab-full", true);
  await ctx.close();
}

await run("en", 1);
await run("fr", 5);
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
