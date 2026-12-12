// NETZONE Print service worker.
// 1) Makes the site installable as an app.
// 2) Receives files shared from WhatsApp / Files / Gallery ("Share → NETZONE Print") on Android.
// No offline caching of pages – customers always get the latest version.
const SHARE_CACHE = "nz-shared";
// 3) Shows NETZONE notifications (order ready, request accepted, new SIM numbers…) even when the app is closed.
try {
  importScripts("/__/firebase/10.14.1/firebase-app-compat.js", "/__/firebase/10.14.1/firebase-messaging-compat.js", "/__/firebase/init.js");
  firebase.messaging();
} catch (e) { /* notifications not available here – share & install still work */ }

self.addEventListener("install", () => self.skipWaiting());
self.addEventListener("activate", e => e.waitUntil(self.clients.claim()));

self.addEventListener("fetch", event => {
  const url = new URL(event.request.url);
  if (event.request.method === "POST" && url.pathname === "/share-target") {
    event.respondWith((async () => {
      try {
        const form = await event.request.formData();
        const files = form.getAll("files").filter(f => f && typeof f === "object" && f.size);
        // WhatsApp shares only ONE file at a time to other apps, so shared files are collected:
        // each new share joins the files shared in the last 2 hours (the page clears them after the order).
        const cache = await caches.open(SHARE_CACHE), now = Date.now();
        for (const k of await cache.keys()) { const r = await cache.match(k); if (!r || now - Number(r.headers.get("X-Time") || 0) > 2 * 3600e3) await cache.delete(k); }
        let i = 0;
        for (const f of files.slice(0, 30)) {
          await cache.put(`/shared/${now}-${i++}`, new Response(f, { headers: {
            "Content-Type": f.type || "application/octet-stream",
            "X-File-Name": encodeURIComponent(f.name || `file-${i}`), "X-Time": String(now)
          } }));
        }
        return Response.redirect(`/?shared=${i}`, 303);
      } catch (e) {
        return Response.redirect("/?shared=error", 303);
      }
    })());
  }
  // everything else: normal network
});
