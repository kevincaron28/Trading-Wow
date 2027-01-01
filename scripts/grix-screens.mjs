#!/usr/bin/env node
/**
 * Phone-size screenshots of Grix in the app (PR review, .github/workflows/goldcandle-grix-screens.yml):
 *
 *   npx vite build && node scripts/grix-screens.mjs --out grix-screens
 *
 * Serves dist/ on 127.0.0.1 (prices come from the real data host) and, in English then French: 1 the welcome, 2 the
 * weekly recap with Grix's take, 3 the alerts screen with no alert. Fails on a page error, a missing picture of Grix or a
 * screen wider than the phone. A 320 px phone in French checks the tightest case.
 * --log 1 also prints every picture as base64 lines in the run log, as levelup-screens.mjs does.
 */
import { createServer } from "node:http";
import { mkdirSync, readFileSync, statSync } from "node:fs";
import { extname, join, normalize, resolve } from "node:path";
import { chromium } from "playwright";

const TYPES = { ".html": "text/html", ".js": "text/javascript", ".css": "text/css", ".json": "application/json", ".svg": "image/svg+xml", ".png": "image/png", ".webp": "image/webp", ".jpg": "image/jpeg", ".woff2": "font/woff2", ".webmanifest": "application/manifest+json", ".md": "text/plain" };
const o = { dist: "dist", port: "4794", out: "grix-screens" };
const argv = process.argv.slice(2);
for (let i = 0; i < argv.length; i += 2) o[argv[i].replace(/^--/, "")] = argv[i + 1];

const base = resolve(o.dist);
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
await new Promise((ok) => server.listen(Number(o.port), "127.0.0.1", ok));
mkdirSync(o.out, { recursive: true });
const browser = await chromium.launch();
const problems = [];
const shots = [];

async function run(lang, width, height) {
  const who = `${lang}-${width}`;
  for (const onboarded of [false, true]) {
    const ctx = await browser.newContext({ viewport: { width, height }, deviceScaleFactor: 2, colorScheme: "dark", locale: lang === "fr" ? "fr-CA" : "en-US" });
    await ctx.addInitScript(([l, done]) => {
      if (!localStorage.getItem("goldline:v2")) localStorage.setItem("goldline:v2", JSON.stringify({ onboarded: done, lang: l, theme: "dark", faction: "horde" }));
    }, [lang, onboarded]);
    const page = await ctx.newPage();
    page.on("pageerror", (e) => problems.push(`${who} page error: ${e.message}`));
    const shot = async (name) => {
      await page.waitForTimeout(900);
      if (await page.evaluate(() => document.documentElement.scrollWidth > window.innerWidth + 1)) problems.push(`${who}: ${name} is wider than the screen`);
      if (!(await page.evaluate(() => [...document.querySelectorAll("img.grix")].some((i) => i.complete && i.naturalWidth > 0)))) problems.push(`${who}: ${name} has no Grix`);
      const path = join(o.out, `${name}-${who}.jpg`);
      await page.screenshot({ path, type: "jpeg", quality: 82 });
      shots.push(path);
    };
    await page.goto(`http://127.0.0.1:${o.port}/`);
    if (!onboarded) {
      await page.waitForSelector(".onboarding", { timeout: 60_000 });
      await shot("1-welcome");
    } else {
      await page.waitForSelector(".recap-links .chip", { timeout: 60_000 });
      await page.locator(".recap-links .chip").nth(1).click();
      await page.waitForSelector(".grix-take", { timeout: 60_000 });
      await shot("2-weekly-recap");
      // A fresh page: the alerts tab, found by its picture of Grix.
      await page.reload();
      await page.waitForSelector(".tabbar button");
      const tabs = page.locator(".tabbar button");
      for (let i = 0; i < await tabs.count(); i++) {
        await tabs.nth(i).click();
        await page.waitForTimeout(300);
        if (await page.locator(".empty-state img.grix").count()) break;
      }
      await shot("3-alerts");
    }
    await ctx.close();
  }
}
await run("en", 390, 844);
await run("fr", 390, 844);
await run("fr", 320, 568);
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
if (problems.length) { console.error(problems.join("\n")); process.exit(1); }
console.log("grix screens: all good");
