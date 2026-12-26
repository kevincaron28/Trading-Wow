#!/usr/bin/env node
/**
 * Phone-size screenshots of the Level up calculator (PR review, .github/workflows/goldcandle-levelup-screens.yml):
 *
 *   npx vite build && node scripts/levelup-screens.mjs --out levelup-screens
 *
 * Serves dist/ on 127.0.0.1 (prices come from the real data host) and, in English then French: 1 Explore > Markets >
 * Level up, 2 the route, 3 a step opened with its backup crafts, 4 the shopping list and its cost day by day, 5 the recipes left out. It also
 * swaps a backup craft in, copies the list for the addon and checks both, and fails when a screen is wider than the phone.
 * Mining, Herbalism, Skinning and Fishing get three pictures each of their guide.
 * Then the event strip, Camp and Raid night, one picture each.
 * --log 1 also prints every picture as base64 lines in the run log.
 */
import { createServer } from "node:http";
import { mkdirSync, readFileSync, statSync } from "node:fs";
import { extname, join, normalize, resolve } from "node:path";
import { chromium } from "playwright";

const TYPES = { ".html": "text/html", ".js": "text/javascript", ".css": "text/css", ".json": "application/json", ".svg": "image/svg+xml", ".png": "image/png", ".jpg": "image/jpeg", ".woff2": "font/woff2", ".webmanifest": "application/manifest+json", ".md": "text/plain" };
const o = { dist: "dist", port: "4793", out: "levelup-screens" };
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

/** Opens Explore > Markets > Level up in a fresh app, on one profession (its skill line id). */
async function open(lang, first, { width = 390, height = 844, profession = 197, from = "1", to = "300", theme = "dark" } = {}) {
  const ctx = await browser.newContext({ viewport: { width, height }, deviceScaleFactor: 2, colorScheme: theme, locale: lang === "fr" ? "fr-CA" : "en-US", permissions: ["clipboard-read", "clipboard-write"] });
  await ctx.addInitScript(([l, th]) => {
    if (!localStorage.getItem("goldline:v2")) localStorage.setItem("goldline:v2", JSON.stringify({ onboarded: true, lang: l, theme: th, faction: "horde" }));
  }, [lang, theme]);
  const page = await ctx.newPage();
  const who = `${lang} ${width}px`;
  page.on("pageerror", (e) => problems.push(`${who} page error: ${e.message}`));
  let n = 0;
  const shot = async (name) => {
    if (await page.evaluate(() => document.documentElement.scrollWidth > window.innerWidth + 1)) problems.push(`${who}: ${name} is wider than the screen`);
    await page.waitForTimeout(700);
    // A name squeezed into a few letters ("B..."): a row's columns are wrong.
    const squeezed = await page.evaluate(() => [...document.querySelectorAll(".row-name .name")].filter((el) => el.clientWidth < 60 && el.scrollWidth > el.clientWidth + 1).map((el) => el.textContent));
    if (squeezed.length) problems.push(`${who}: ${name} cuts names short: ${squeezed.slice(0, 3).join(", ")}`);
    const path = join(o.out, `${first + n++}-${name}-${lang}${width < 390 ? "-small" : ""}.jpg`);
    await page.screenshot({ path, type: "jpeg", quality: 82 });
    shots.push(path);
  };
  await page.goto(url);
  await page.waitForSelector(".tabbar", { timeout: 60_000 });
  await page.locator(".tabbar button").nth(3).click();
  await page.locator(".mode-switch .seg button").nth(1).click();
  // Level up is the 8th Explore view (VIEWS in src/ui/ExploreScreen.tsx).
  await page.locator(".chips.wrap .chip").nth(7).click();
  await page.waitForSelector(".levelup .lv-profs", { timeout: 60_000 });
  await page.locator(`.levelup [data-profession="${profession}"]`).click();
  for (const [i, value] of [from, to].entries()) {
    await page.locator(".lv-field input").nth(i).fill(value);
    await page.locator(".lv-field input").nth(i).press("Enter");
  }
  await page.waitForTimeout(2_000);
  const top = (selector, i = 0) => page.locator(selector).nth(i).evaluate((el) => { el.scrollIntoView({ block: "start" }); window.scrollBy(0, -70); });
  return { page, ctx, who, shot, top };
}

/** A gathering profession: the guide's first screen, then a later stretch of it. */
async function guide(lang, first, name, options) {
  const { page, ctx, who, shot, top } = await open(lang, first, options);
  await page.waitForSelector(".levelup .lv-guide", { timeout: 60_000 });
  await page.waitForTimeout(2_000);
  await shot(`${name}`);
  const steps = await page.locator(".levelup .lv-guide").count();
  if (!steps) problems.push(`${who}: ${name} has no guide`);
  await top(".levelup .rows");
  await shot(`${name}-guide`);
  await top(".levelup .lv-guide", Math.min(steps - 1, 3));
  await shot(`${name}-later`);
  await ctx.close();
}

/** The market overview's events and two more Explore lists (Camp and Raid night), for a release's pictures. */
async function others(lang, first, options) {
  const { page, ctx, who, shot, top } = await open(lang, first, options);
  for (const [name, view] of [["camp", 9], ["raids", 10]]) {
    await page.evaluate(() => window.scrollTo(0, 0));
    await page.locator(".chips.wrap .chip").nth(view).click();
    await page.waitForTimeout(6_000);
    await top(".chips.wrap");
    await shot(name);
  }
  await page.locator(".tabbar button").nth(0).click();
  await page.waitForTimeout(6_000);
  if (await page.locator(".ov-event").count()) {
    await top(".ov-event");
    await page.locator(".ov-event button").first().click();
    await page.waitForTimeout(3_000);
    await shot("event");
  } else console.log(`${who}: no event running or near`);
  await ctx.close();
}

async function run(lang, first, options) {
  const { page, ctx, who, shot, top } = await open(lang, first, options);
  await shot("levelup");

  await top(".lv-total");
  await shot("levelup-route");
  const steps = await page.locator(".levelup .rows .row").count();
  if (steps < 3) problems.push(`${who}: only ${steps} steps`);

  // A step with a backup craft: open it, swap the backup in, and see the total change; then go back.
  const at = Math.min(3, steps - 1);
  await page.locator(".levelup .rows .row .row-main").nth(at).click();
  await page.waitForSelector(".levelup .cd-detail", { timeout: 10_000 });
  await top(".levelup .cd-open");
  await shot("levelup-step");
  const total = () => page.locator(".lv-total").getAttribute("data-total");
  const before = await total();
  if (await page.locator(".lv-backup .chip").count()) {
    await page.locator(".lv-backup .chip").first().click();
    await page.waitForTimeout(500);
    if ((await total()) === before) problems.push(`${who}: swapping a backup craft in did not change the total`);
    await page.locator(".lv-reset").click();
    await page.waitForTimeout(500);
    if ((await total()) !== before) problems.push(`${who}: resetting did not bring the total back`);
  } else problems.push(`${who}: step ${at + 1} has no backup craft`);

  await top(".lv-list");
  await shot("levelup-list");
  await page.locator(".lv-copy").click();
  await page.waitForTimeout(300);
  const line = await page.evaluate(() => navigator.clipboard.readText());
  if (!/^GC1;[^;|#][^;|]*(;\d+x\d+@\d+)+;#\d+$/.test(line)) problems.push(`${who}: the copied list reads "${line.slice(0, 120)}"`);
  else console.log(`${who}: ${line.slice(0, 200)}${line.length > 200 ? "..." : ""}`);
  await top(".lv-copy");
  await shot("levelup-copied");
  await page.locator(".lv-list .lv-fold").click();
  await page.waitForSelector(".lv-days, .lv-list .lv-fold + .muted", { timeout: 60_000 });
  await page.waitForTimeout(6_000);
  if (!(await page.locator(".lv-days").count())) problems.push(`${who}: no day by day cost for the list`);
  await top(".lv-copy");
  await shot("levelup-by-day");
  if (await page.locator(".levelup > .craft-card > .lv-fold").count()) {
    await page.locator(".levelup > .craft-card > .lv-fold").last().click();
    await top(".lv-left");
    await shot("levelup-left-out");
  }
  await ctx.close();
}

await run("en", 1);
await run("fr", 11, { profession: 333, from: "60", to: "225" });
// A small phone (320 x 568, the smallest screens the app supports), in French and light colors: the longest texts.
await run("fr", 21, { width: 320, height: 568, profession: 185, theme: "light" });
await guide("en", 31, "mining", { profession: 186 });
await guide("en", 41, "herbalism", { profession: 182 });
await guide("en", 51, "skinning", { profession: 393, from: "60" });
await guide("en", 61, "fishing", { profession: 356 });
await guide("fr", 71, "peche", { width: 320, height: 568, profession: 356, theme: "light" });
await others("en", 81);
await others("fr", 91, { width: 320, height: 568, theme: "light" });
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
