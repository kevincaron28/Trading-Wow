#!/usr/bin/env node
/**
 * Phone-size screenshots of the show card and the episode list (PR review, .github/workflows/goldcandle-shows-feed.yml):
 *
 *   VITE_SHOWS_URL=./shows.json npx vite build && cp shows.json dist/
 *   node scripts/shows-screens.mjs --out shows-screens
 *
 * Serves dist/ on 127.0.0.1 (prices still come from the real data host) and saves:
 * 1 home screen with the show card, 2 every episode, 3 an episode playing in YouTube's player, 4 the home screen with an
 * empty feed (no card), 5 offline with the saved list, 6 the home screen offline with nothing saved (no card),
 * 7-8 the home screen and the episode list in French.
 */
import { createServer } from "node:http";
import { mkdirSync, readFileSync, statSync } from "node:fs";
import { extname, join, normalize, resolve } from "node:path";
import { chromium } from "playwright";

const TYPES = { ".html": "text/html", ".js": "text/javascript", ".css": "text/css", ".json": "application/json", ".svg": "image/svg+xml", ".png": "image/png", ".jpg": "image/jpeg", ".woff2": "font/woff2", ".webmanifest": "application/manifest+json", ".md": "text/plain" };
const o = { dist: "dist", port: "4790", out: "shows-screens" };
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

async function phone(lang = "en", width = 390, height = 844) {
  const ctx = await browser.newContext({ viewport: { width, height }, deviceScaleFactor: 2, colorScheme: "dark", locale: lang === "fr" ? "fr-CA" : "en-US" });
  await ctx.addInitScript((l) => {
    if (!localStorage.getItem("goldline:v2")) localStorage.setItem("goldline:v2", JSON.stringify({ onboarded: true, lang: l }));
  }, lang);
  const page = await ctx.newPage();
  page.on("pageerror", (e) => problems.push(`page error: ${e.message}`));
  return { ctx, page };
}
const shots = [];
const shot = async (page, name) => {
  const path = join(o.out, `${name}.jpg`);
  // Nothing may be wider than the screen (small phones, long French words).
  if (await page.evaluate(() => document.documentElement.scrollWidth > window.innerWidth + 1)) problems.push(`${name}: wider than the screen`);
  await page.screenshot({ path, type: "jpeg", quality: 82 });
  shots.push(path);
};
const openShows = async (page) => {
  // No tab (Kevin, Dec 21): the home screen's "See all episodes" link opens the list.
  const link = page.locator(".ov-show-all");
  await link.waitFor({ timeout: 60_000 });
  await link.click();
  await page.waitForSelector(".shows, .state-msg.error", { timeout: 30_000 });
  await page.waitForTimeout(1_500);
};

// 1-3: the real list, then the saved copy offline (5).
{
  const { ctx, page } = await phone();
  await page.goto(url);
  try {
    await page.waitForSelector(".ov-show", { timeout: 60_000 });
    await page.waitForTimeout(2_000);
  } catch {
    problems.push("no Today's show card on the home screen");
  }
  await shot(page, "1-home-todays-show");
  await openShows(page);
  await shot(page, "2-all-episodes");
  const first = page.locator(".show-row").first();
  if (await first.count()) {
    await first.click();
    await page.waitForSelector(".show-frame iframe", { timeout: 15_000 });
    await page.waitForTimeout(8_000);
    await shot(page, "3-player");
  } else problems.push("the episode list is empty");
  await page.waitForTimeout(1_500); // the offline copy is saved in the background
  await ctx.route("**/shows.json*", (r) => r.abort("internetdisconnected"));
  await page.reload();
  await openShows(page);
  if (!(await page.locator(".shows-offline").count())) problems.push("no offline notice with the saved list");
  await shot(page, "5-offline-saved-list");
  await ctx.close();
}
// 4: an empty feed.
{
  const { ctx, page } = await phone();
  await ctx.route("**/shows.json*", (r) => r.fulfill({ contentType: "application/json", body: JSON.stringify({ v: 1, updated: 0, channel: "https://www.youtube.com/@GrixGoldCandle", episodes: [] }) }));
  await page.goto(url);
  await page.waitForSelector(".overview", { timeout: 60_000 });
  await page.waitForTimeout(3_000);
  if (await page.locator(".ov-show").count()) problems.push("a show card with an empty feed");
  await shot(page, "4-home-empty-feed");
  await ctx.close();
}
// 6: offline with nothing saved yet.
{
  const { ctx, page } = await phone();
  await ctx.route("**/shows.json*", (r) => r.abort("internetdisconnected"));
  await page.goto(url);
  await page.waitForSelector(".overview", { timeout: 60_000 });
  await page.waitForTimeout(3_000);
  if (await page.locator(".ov-show").count()) problems.push("a show card with no list");
  await shot(page, "6-home-offline-nothing-saved");
  await ctx.close();
}
// 7: French.
{
  const { ctx, page } = await phone("fr");
  await page.goto(url);
  await page.waitForSelector(".ov-show", { timeout: 60_000 });
  await page.waitForTimeout(2_000);
  await shot(page, "7-home-fr");
  await openShows(page);
  await shot(page, "8-episodes-fr");
  await ctx.close();
}
// 9-10: French on a small phone (320 x 568, the smallest screens the app supports).
{
  const { ctx, page } = await phone("fr", 320, 568);
  await page.goto(url);
  await page.waitForSelector(".ov-show", { timeout: 60_000 });
  await page.waitForTimeout(2_000);
  await shot(page, "9-home-fr-small");
  await openShows(page);
  await shot(page, "10-episodes-fr-small");
  await ctx.close();
}

await browser.close();
server.close();
// --log: every picture as base64 lines in the run log too (reviewers whose network can't download artifacts).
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
