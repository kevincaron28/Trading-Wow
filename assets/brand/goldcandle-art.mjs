// GoldCandle brand art: one golden candlestick whose upper wick carries a flame.
// Original drawing (no game or third-party artwork). Renders every PNG the app, Play listing and website use:
//   node assets/brand/goldcandle-art.mjs
// Needs Playwright's Chromium (devDependency).
import { chromium } from 'playwright';
import { mkdirSync, writeFileSync } from 'node:fs';
import { dirname, join } from 'node:path';
import { fileURLToPath } from 'node:url';

const root = join(dirname(fileURLToPath(import.meta.url)), '..', '..');

const defs = `
<defs>
  <radialGradient id="bg" cx="50%" cy="42%" r="70%">
    <stop offset="0" stop-color="#1d2740"/><stop offset="0.6" stop-color="#121826"/><stop offset="1" stop-color="#0a0d14"/>
  </radialGradient>
  <linearGradient id="gold" x1="0" y1="0" x2="1" y2="0">
    <stop offset="0" stop-color="#9c6a12"/><stop offset="0.22" stop-color="#e9b744"/><stop offset="0.42" stop-color="#ffe7a1"/>
    <stop offset="0.62" stop-color="#f0c457"/><stop offset="1" stop-color="#a36f14"/>
  </linearGradient>
  <linearGradient id="wick" x1="0" y1="0" x2="1" y2="0">
    <stop offset="0" stop-color="#a87418"/><stop offset="0.5" stop-color="#f6d27a"/><stop offset="1" stop-color="#a87418"/>
  </linearGradient>
  <radialGradient id="flame" cx="50%" cy="72%" r="60%">
    <stop offset="0" stop-color="#fffbe8"/><stop offset="0.35" stop-color="#ffe27a"/><stop offset="0.7" stop-color="#ff9f2e"/>
    <stop offset="1" stop-color="#ff6a1a"/>
  </radialGradient>
  <radialGradient id="glow" cx="50%" cy="50%" r="50%">
    <stop offset="0" stop-color="#ffc94d" stop-opacity="0.55"/><stop offset="1" stop-color="#ffc94d" stop-opacity="0"/>
  </radialGradient>
</defs>`;

// The mark on a 1024 canvas, centred; scale shrinks it around the centre (adaptive icons need a safe zone).
function mark(scale = 1) {
  const t = `translate(512 512) scale(${scale}) translate(-512 -512)`;
  return `<g transform="${t}">
  <ellipse cx="512" cy="250" rx="230" ry="230" fill="url(#glow)"/>
  <g opacity="0.55">
    <rect x="236" y="560" width="14" height="230" rx="7" fill="#2f9e6c"/>
    <rect x="208" y="610" width="70" height="130" rx="14" fill="#3fcf8e"/>
    <rect x="774" y="470" width="14" height="250" rx="7" fill="#2f9e6c"/>
    <rect x="746" y="510" width="70" height="160" rx="14" fill="#3fcf8e"/>
  </g>
  <rect x="500" y="300" width="24" height="120" rx="12" fill="url(#wick)"/>
  <rect x="500" y="780" width="24" height="130" rx="12" fill="url(#wick)"/>
  <rect x="392" y="400" width="240" height="400" rx="40" fill="url(#gold)"/>
  <rect x="392" y="400" width="240" height="400" rx="40" fill="none" stroke="#ffeeb8" stroke-opacity="0.45" stroke-width="6"/>
  <rect x="430" y="430" width="26" height="340" rx="13" fill="#fff6d6" opacity="0.35"/>
  <path d="M512 130 C 548 190, 582 228, 576 272 C 570 312, 544 330, 512 330 C 480 330, 454 312, 448 272 C 442 228, 476 190, 512 130 Z" fill="url(#flame)"/>
  <path d="M512 214 C 530 246, 542 262, 538 284 C 535 304, 524 312, 512 312 C 500 312, 489 304, 486 284 C 482 262, 494 246, 512 214 Z" fill="#fffdf2" opacity="0.85"/>
</g>`;
}

// The mascot: an original kobold miner (our own drawing, not Blizzard's art or any named character) with a gold
// candle on his helmet, holding a gold coin. 1024 canvas, centred.
function mascot() {
  const fur = '#8f5d3b', furDark = '#6e4329', light = '#d8ab78', ink = '#24170f';
  return `<g>
  <ellipse cx="512" cy="170" rx="150" ry="150" fill="url(#glow)"/>
  <ellipse cx="430" cy="950" rx="74" ry="32" fill="${furDark}"/>
  <ellipse cx="594" cy="950" rx="74" ry="32" fill="${furDark}"/>
  <ellipse cx="512" cy="780" rx="200" ry="185" fill="${fur}"/>
  <ellipse cx="512" cy="820" rx="125" ry="120" fill="${light}"/>
  <path d="M335 445 L120 300 Q150 500 345 540 Z" fill="${fur}"/>
  <path d="M325 460 L180 360 Q200 480 335 515 Z" fill="#e7a98c"/>
  <path d="M689 445 L904 300 Q874 500 679 540 Z" fill="${fur}"/>
  <path d="M699 460 L844 360 Q824 480 689 515 Z" fill="#e7a98c"/>
  <ellipse cx="512" cy="490" rx="215" ry="185" fill="${fur}"/>
  <ellipse cx="512" cy="570" rx="118" ry="78" fill="${light}"/>
  <ellipse cx="512" cy="528" rx="34" ry="22" fill="${ink}"/>
  <ellipse cx="502" cy="521" rx="9" ry="5" fill="#fff" opacity="0.6"/>
  <circle cx="432" cy="468" r="38" fill="#fff8e6"/><circle cx="592" cy="468" r="38" fill="#fff8e6"/>
  <circle cx="440" cy="474" r="21" fill="${ink}"/><circle cx="584" cy="474" r="21" fill="${ink}"/>
  <circle cx="447" cy="466" r="7" fill="#fff"/><circle cx="591" cy="466" r="7" fill="#fff"/>
  <path d="M462 598 Q512 630 562 598" fill="none" stroke="${ink}" stroke-width="10" stroke-linecap="round"/>
  <path d="M528 604 L546 604 L537 628 Z" fill="#fff8e6"/>
  <path d="M300 410 Q512 190 724 410 Z" fill="#555b69"/>
  <path d="M360 380 Q440 290 520 268" fill="none" stroke="#7d8496" stroke-width="14" stroke-linecap="round"/>
  <rect x="282" y="392" width="460" height="44" rx="22" fill="#3d424e"/>
  <circle cx="352" cy="414" r="8" fill="#8d94a6"/><circle cx="672" cy="414" r="8" fill="#8d94a6"/>
  <rect x="478" y="200" width="68" height="118" rx="12" fill="url(#gold)"/>
  <path d="M478 230 Q490 250 494 232 Q500 214 478 214 Z" fill="#ffeeb8" opacity="0.7"/>
  <rect x="509" y="176" width="6" height="28" rx="3" fill="#3a2a1a"/>
  <path d="M512 70 C 540 112, 562 140, 558 170 C 554 196, 536 208, 512 208 C 488 208, 470 196, 466 170 C 462 140, 484 112, 512 70 Z" fill="url(#flame)"/>
  <path d="M512 128 C 525 150, 532 162, 530 178 C 528 192, 520 198, 512 198 C 504 198, 496 192, 494 178 C 492 162, 499 150, 512 128 Z" fill="#fffdf2" opacity="0.85"/>
  <circle cx="512" cy="790" r="112" fill="url(#gold)"/>
  <circle cx="512" cy="790" r="84" fill="none" stroke="#a36f14" stroke-width="8" opacity="0.7"/>
  <rect x="490" y="740" width="44" height="100" rx="10" fill="#c48a1c" opacity="0.55"/>
  <ellipse cx="402" cy="790" rx="44" ry="38" fill="${fur}"/><ellipse cx="622" cy="790" rx="44" ry="38" fill="${fur}"/>
</g>`;
}

const svg = (w, h, body) => `<svg xmlns="http://www.w3.org/2000/svg" width="${w}" height="${h}" viewBox="0 0 ${w} ${h}">${defs}${body}</svg>`;
const bgRect = (w, h) => `<rect width="${w}" height="${h}" fill="url(#bg)"/>`;

const icon = svg(1024, 1024, bgRect(1024, 1024) + mark(1));
// Adaptive icon: Android masks the 108 dp canvas; keep the mark inside the 66 dp safe circle.
const fg = svg(1024, 1024, mark(0.62));
const bg = svg(1024, 1024, bgRect(1024, 1024));

const wordmark = (x, y, size, anchor = 'start') =>
  `<text x="${x}" y="${y}" text-anchor="${anchor}" font-family="Segoe UI, Inter, Arial, sans-serif" font-weight="800" font-size="${size}" letter-spacing="-1">` +
  `<tspan fill="#f3c75a">Gold</tspan><tspan fill="#f4f6fb">Candle</tspan></text>`;

function chart(x0, y0, w, h, n) {
  let out = '', price = 0.25;
  for (let i = 0; i < n; i++) {
    const step = Math.sin(i * 1.7) * 0.06 + 0.035;
    const open = price, close = Math.min(0.95, Math.max(0.05, price + step));
    const up = close >= open, cx = x0 + (i + 0.5) * (w / n);
    const yo = y0 + h - open * h, yc = y0 + h - close * h;
    const top = Math.min(yo, yc) - 10, bot = Math.max(yo, yc) + 10;
    out += `<rect x="${cx - 1.5}" y="${top}" width="3" height="${bot - top}" fill="${up ? '#2f9e6c' : '#b98a2a'}"/>`;
    out += `<rect x="${cx - 7}" y="${Math.min(yo, yc)}" width="14" height="${Math.max(4, Math.abs(yc - yo))}" rx="2" fill="${up ? '#3fcf8e' : '#e2b13c'}"/>`;
    price = close;
  }
  return out;
}

const feature = svg(1024, 500, bgRect(1024, 500) +
  `<g opacity="0.5">${chart(470, 250, 520, 220, 26)}</g>` +
  `<g transform="translate(20 15) scale(0.46)">${mascot()}</g>` +
  wordmark(470, 190, 96) +
  `<text x="474" y="244" font-family="Segoe UI, Inter, Arial, sans-serif" font-size="30" fill="#aab3c5">Auction house prices, live and charted</text>`);

const og = svg(1200, 630, bgRect(1200, 630) +
  `<g opacity="0.5">${chart(560, 330, 600, 260, 30)}</g>` +
  `<g transform="translate(30 20) scale(0.58)">${mascot()}</g>` +
  wordmark(560, 240, 112) +
  `<text x="564" y="300" font-family="Segoe UI, Inter, Arial, sans-serif" font-size="34" fill="#aab3c5">WoW Forever auction house prices</text>`);

// Splash: Android crops it to the screen around the centre, so the mascot and name sit in the middle.
const splash = (dark) => svg(2732, 2732, `<rect width="2732" height="2732" fill="${dark ? '#0f1218' : '#11141b'}"/>` +
  `<g transform="translate(1046 930) scale(0.62)">${mascot()}</g>` + wordmark(1366, 1700, 150, 'middle'));

// Mascot alone (transparent), for the website.
const mascotOnly = svg(1024, 1024, mascot());

const favicon = `<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 32 32"><rect width="32" height="32" rx="7" fill="#11141b"/>` +
  `<path d="M16 3.2c1.5 2.3 2.8 3.6 2.6 5.3-.2 1.4-1.2 2.1-2.6 2.1s-2.4-.7-2.6-2.1c-.2-1.7 1.1-3 2.6-5.3z" fill="#ffb23a"/>` +
  `<rect x="15.3" y="10" width="1.4" height="4" rx=".7" fill="#e2b13c"/><rect x="15.3" y="25" width="1.4" height="4" rx=".7" fill="#e2b13c"/>` +
  `<rect x="11.5" y="13.5" width="9" height="12" rx="1.8" fill="#f0c457"/></svg>`;

const out = (p) => { const f = join(root, p); mkdirSync(dirname(f), { recursive: true }); return f; };
writeFileSync(out('assets/brand/goldcandle-icon.svg'), icon);
writeFileSync(out('public/favicon.svg'), favicon);

const browser = await chromium.launch();
const page = await browser.newPage();
async function render(markup, w, h, file, size = w, type = 'png', transparent = false) {
  await page.setViewportSize({ width: size, height: Math.round((h / w) * size) });
  const scaled = markup.replace(/width="\d+" height="\d+"/, `width="${size}" height="${Math.round((h / w) * size)}"`);
  await page.setContent(`<html><body style="margin:0;background:transparent">${scaled}</body></html>`);
  await page.screenshot({ path: out(file), type, omitBackground: transparent, ...(type === 'jpeg' ? { quality: 90 } : {}) });
}

await render(icon, 1024, 1024, 'assets/icon-only.png');
await render(fg, 1024, 1024, 'assets/icon-foreground.png', 1024, 'png', true);
await render(bg, 1024, 1024, 'assets/icon-background.png');
await render(icon, 1024, 1024, 'assets/play/icon-512.png', 512);
await render(icon, 1024, 1024, 'public/icon-512.png', 512);
await render(icon, 1024, 1024, 'public/icon-192.png', 192);
await render(feature, 1024, 500, 'assets/play/feature-1024x500.png');
await render(og, 1200, 630, 'public/og-image.jpg', 1200, 'jpeg');
await render(splash(false), 2732, 2732, 'assets/splash.png');
await render(splash(true), 2732, 2732, 'assets/splash-dark.png');
await render(mascotOnly, 1024, 1024, 'assets/brand/goldcandle-mascot.png', 1024, 'png', true);
await render(mascotOnly, 1024, 1024, 'assets/brand/goldcandle-mascot-512.png', 512, 'png', true);

// Android launcher icons (legacy square/round 48 dp, adaptive layers 108 dp).
const dens = { ldpi: 0.75, mdpi: 1, hdpi: 1.5, xhdpi: 2, xxhdpi: 3, xxxhdpi: 4 };
const res = 'android/app/src/main/res';
const round = svg(1024, 1024, `<clipPath id="c"><circle cx="512" cy="512" r="512"/></clipPath><g clip-path="url(#c)">${bgRect(1024, 1024)}${mark(1)}</g>`);
for (const [d, k] of Object.entries(dens)) {
  await render(icon, 1024, 1024, `${res}/mipmap-${d}/ic_launcher.png`, Math.round(48 * k));
  await render(round, 1024, 1024, `${res}/mipmap-${d}/ic_launcher_round.png`, Math.round(48 * k), 'png', true);
  await render(fg, 1024, 1024, `${res}/mipmap-${d}/ic_launcher_foreground.png`, Math.round(108 * k), 'png', true);
  await render(bg, 1024, 1024, `${res}/mipmap-${d}/ic_launcher_background.png`, Math.round(108 * k));
}
// Android launch splash (Capacitor's drawable folders), portrait and landscape, light and night: the centre of the
// square splash, cropped to each screen shape.
const splashSizes = { ldpi: [240, 320], mdpi: [320, 480], hdpi: [480, 800], xhdpi: [720, 1280], xxhdpi: [960, 1600], xxxhdpi: [1280, 1920] };
for (const dark of [false, true]) {
  const night = dark ? '-night' : '';
  const sq = splash(dark);
  const crop = (w, h) => {
    const vw = w < h ? 2732 * w / h : 2732, vh = w < h ? 2732 : 2732 * h / w;
    return sq.replace('viewBox="0 0 2732 2732"', `viewBox="${(2732 - vw) / 2} ${(2732 - vh) / 2} ${vw} ${vh}"`)
      .replace('width="2732" height="2732"', `width="${w}" height="${h}"`);
  };
  for (const [d, [w, h]] of Object.entries(splashSizes)) {
    await render(crop(w, h), w, h, `${res}/drawable-port${night}-${d}/splash.png`);
    await render(crop(h, w), h, w, `${res}/drawable-land${night}-${d}/splash.png`);
  }
  await render(crop(320, 480), 320, 480, `${res}/drawable${night}/splash.png`);
}
await browser.close();
console.log('GoldCandle art rendered.');
