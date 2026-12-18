// App shell is cached for offline use; tonight's data is always fetched fresh when online.
const CACHE = "edges-v3";
const SHELL = ["./", "index.html", "styles.css", "app.js", "manifest.webmanifest",
  "fonts/archivo-latin.woff2", "icons/icon-180.png", "icons/icon-192.png"];

self.addEventListener("install", (e) => {
  e.waitUntil(caches.open(CACHE).then((c) => c.addAll(SHELL)).then(() => self.skipWaiting()));
});
self.addEventListener("activate", (e) => {
  e.waitUntil(caches.keys().then((ks) => Promise.all(ks.filter((k) => k !== CACHE).map((k) => caches.delete(k))))
    .then(() => self.clients.claim()));
});
self.addEventListener("fetch", (e) => {
  const url = new URL(e.request.url);
  if (url.origin !== location.origin) return;
  // network first for everything, so updates show up right away; cache is the offline fallback
  e.respondWith(
    fetch(e.request).then((res) => {
      if (res.ok && e.request.method === "GET") {
        const copy = res.clone();
        caches.open(CACHE).then((c) => c.put(url.pathname.endsWith("board.json") ? new Request(url.pathname) : e.request, copy));
      }
      return res;
    }).catch(() => caches.match(url.pathname.endsWith("board.json") ? new Request(url.pathname) : e.request))
  );
});
