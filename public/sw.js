/*
 * GoldCandle web app service worker (7 Dec 2026): makes the website installable as an app on iPhone and Android and
 * opens it offline. Only the app's own files (same origin) are cached; the price files are already kept on the device
 * by the app itself (IndexedDB, src/lib/offlineFiles.ts) and are never touched here.
 * Pages: network first, the cached copy when offline. Built files (hashed names): cache first, they never change.
 * Not used inside the Android app (Capacitor serves its files from the APK).
 */
var CACHE = "goldcandle-web-v1";

self.addEventListener("install", function (event) {
  event.waitUntil(caches.open(CACHE).then(function (c) { return c.addAll(["./", "./manifest.webmanifest", "./icon-192.png", "./apple-touch-icon.png"]); }).then(function () { return self.skipWaiting(); }));
});

self.addEventListener("activate", function (event) {
  event.waitUntil(
    caches.keys().then(function (keys) {
      return Promise.all(keys.filter(function (k) { return k.indexOf("goldcandle-web-") === 0 && k !== CACHE; }).map(function (k) { return caches.delete(k); }));
    }).then(function () { return self.clients.claim(); }),
  );
});

self.addEventListener("fetch", function (event) {
  var req = event.request;
  if (req.method !== "GET") return;
  var url = new URL(req.url);
  if (url.origin !== self.location.origin) return;
  if (req.mode === "navigate") {
    event.respondWith(
      fetch(req).then(function (res) {
        var copy = res.clone();
        if (res.ok) caches.open(CACHE).then(function (c) { c.put("./", copy); });
        return res;
      }).catch(function () { return caches.match("./"); }),
    );
    return;
  }
  if (url.pathname.indexOf("/assets/") >= 0 || /\.(png|svg|webmanifest|woff2?)$/.test(url.pathname)) {
    event.respondWith(
      caches.match(req).then(function (hit) {
        return hit || fetch(req).then(function (res) {
          var copy = res.clone();
          if (res.ok) caches.open(CACHE).then(function (c) { c.put(req, copy); });
          return res;
        });
      }),
    );
  }
});
