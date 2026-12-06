// A service worker that answers the moorings API itself, as an offline-first app does.
self.addEventListener("install", function () { self.skipWaiting(); });
self.addEventListener("activate", function (e) { e.waitUntil(self.clients.claim()); });
self.addEventListener("fetch", function (e) {
  if (e.request.url.indexOf("/api/") >= 0) {
    e.respondWith(new Response('[{"berth": "W1", "boat": "Worker"}]', { headers: { "content-type": "application/json" } }));
  }
});
