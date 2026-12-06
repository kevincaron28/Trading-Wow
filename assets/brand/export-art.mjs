// GoldCandle art: the sources in assets/brand/source/ were generated with ChatGPT's image tool for the owner
// (6 Dec 2026; original mascot, no game art). This script cuts every size the app, Play and the website use:
//   node assets/brand/export-art.mjs
// Needs Playwright's Chromium (devDependency); drawing happens in a browser canvas.
import { chromium } from 'playwright';
import { mkdirSync, readFileSync, writeFileSync } from 'node:fs';
import { dirname, join } from 'node:path';
import { fileURLToPath } from 'node:url';

const root = join(dirname(fileURLToPath(import.meta.url)), '..', '..');
const src = (name) => 'data:image/png;base64,' + readFileSync(join(root, 'assets/brand/source', name)).toString('base64');
const out = (p) => { const f = join(root, p); mkdirSync(dirname(f), { recursive: true }); return f; };

const browser = await chromium.launch();
const page = await browser.newPage();
await page.setContent('<html><body></body></html>');
await page.evaluate(async (sources) => {
  window.imgs = {};
  for (const [k, v] of Object.entries(sources)) { const i = new Image(); i.src = v; await i.decode(); window.imgs[k] = i; }
}, { icon: src('icon.png'), feature: src('feature.png'), splash: src('splash.png') });

// spec: { w, h, img, mode: 'cover' | 'contain' | 'center', scale, bg, circle, type, quality, empty }
async function draw(spec, file) {
  const data = await page.evaluate((s) => {
    const c = document.createElement('canvas'); c.width = s.w; c.height = s.h;
    const g = c.getContext('2d'); g.imageSmoothingQuality = 'high';
    if (s.circle) { g.beginPath(); g.arc(s.w / 2, s.h / 2, s.w / 2, 0, Math.PI * 2); g.clip(); }
    const img = s.img && window.imgs[s.img];
    if (s.bg === 'corner' && img) {
      const t = document.createElement('canvas'); t.width = img.naturalWidth; t.height = img.naturalHeight;
      const tg = t.getContext('2d'); tg.drawImage(img, 0, 0);
      const p = tg.getImageData(4, 4, 1, 1).data; g.fillStyle = `rgb(${p[0]},${p[1]},${p[2]})`; g.fillRect(0, 0, s.w, s.h);
    } else if (s.bg) { g.fillStyle = s.bg; g.fillRect(0, 0, s.w, s.h); }
    if (img && !s.empty) {
      const iw = img.naturalWidth, ih = img.naturalHeight;
      let k = s.mode === 'contain' ? Math.min(s.w / iw, s.h / ih) : Math.max(s.w / iw, s.h / ih);
      if (s.scale) k = s.scale * Math.min(s.w / iw, s.h / ih);
      const dw = iw * k, dh = ih * k;
      g.drawImage(img, (s.w - dw) / 2, (s.h - dh) / 2, dw, dh);
    }
    return c.toDataURL(s.type ?? 'image/png', s.quality ?? 0.9).split(',')[1];
  }, spec);
  writeFileSync(out(file), Buffer.from(data, 'base64'));
}

// Icons
await draw({ w: 1024, h: 1024, img: 'icon' }, 'assets/icon-only.png');
await draw({ w: 1024, h: 1024, img: 'icon' }, 'assets/icon-background.png');
await draw({ w: 1024, h: 1024, empty: true }, 'assets/icon-foreground.png');
await draw({ w: 512, h: 512, img: 'icon' }, 'assets/play/icon-512.png');
await draw({ w: 512, h: 512, img: 'icon' }, 'public/icon-512.png');
await draw({ w: 192, h: 192, img: 'icon' }, 'public/icon-192.png');
await draw({ w: 64, h: 64, img: 'icon' }, 'public/icon-64.png');
const res = 'android/app/src/main/res';
const dens = { ldpi: 0.75, mdpi: 1, hdpi: 1.5, xhdpi: 2, xxhdpi: 3, xxxhdpi: 4 };
for (const [d, k] of Object.entries(dens)) {
  const s = Math.round(48 * k), a = Math.round(108 * k);
  await draw({ w: s, h: s, img: 'icon' }, `${res}/mipmap-${d}/ic_launcher.png`);
  await draw({ w: s, h: s, img: 'icon', circle: true }, `${res}/mipmap-${d}/ic_launcher_round.png`);
  // Adaptive icon: the whole picture is the background layer (Android shows its middle two thirds); no foreground.
  await draw({ w: a, h: a, img: 'icon' }, `${res}/mipmap-${d}/ic_launcher_background.png`);
  await draw({ w: a, h: a, empty: true }, `${res}/mipmap-${d}/ic_launcher_foreground.png`);
}

// Store and link-preview banners
await draw({ w: 1024, h: 500, img: 'feature', mode: 'cover' }, 'assets/play/feature-1024x500.png');
await draw({ w: 1200, h: 630, img: 'feature', mode: 'contain', bg: 'corner', type: 'image/jpeg', quality: 0.9 }, 'public/og-image.jpg');

// Launch splash: the mascot square in the middle of the splash's own background colour.
await draw({ w: 2732, h: 2732, img: 'splash', scale: 0.5, bg: 'corner' }, 'assets/splash.png');
await draw({ w: 2732, h: 2732, img: 'splash', scale: 0.5, bg: 'corner' }, 'assets/splash-dark.png');
const splashSizes = { ldpi: [240, 320], mdpi: [320, 480], hdpi: [480, 800], xhdpi: [720, 1280], xxhdpi: [960, 1600], xxxhdpi: [1280, 1920] };
const fit = (w, h) => ({ w, h, img: 'splash', scale: 0.85 * Math.min(w, h) / Math.min(w, h), bg: 'corner' });
for (const night of ['', '-night']) {
  for (const [d, [w, h]] of Object.entries(splashSizes)) {
    await draw(fit(w, h), `${res}/drawable-port${night}-${d}/splash.png`);
    await draw(fit(h, w), `${res}/drawable-land${night}-${d}/splash.png`);
  }
  await draw(fit(320, 480), `${res}/drawable${night}/splash.png`);
}
await browser.close();
console.log('GoldCandle art exported.');
