/* TRADEWISE Service Worker (Phase 5 M5.5)
 * Security & financial data integrity rules:
 * - Strictly NetworkOnly for auth, paper trading, portfolio, live quotes, WebSocket,
 *   alerts, provider diagnostics, and AI endpoints (NEVER cache private/live financial responses).
 * - StaleWhileRevalidate only for public educational Academy & Glossary content so learners
 *   can read lessons offline.
 */
const SHELL_CACHE = "tradewise-shell-v1";
const ACADEMY_CACHE = "tradewise-academy-v1";

const NETWORK_ONLY_PREFIXES = [
  "/api/v1/auth/",
  "/api/v1/users/",
  "/api/v1/paper/",
  "/api/v1/portfolio/",
  "/api/v1/markets/quotes",
  "/api/v1/ws/",
  "/api/v1/providers/",
  "/api/v1/alerts",
  "/api/v1/notifications",
  "/api/v1/push/",
  "/api/v1/ai/",
  "/api/v1/journal/",
  "/api/v1/backtest/",
];

self.addEventListener("install", (event) => {
  event.waitUntil(
    caches.open(SHELL_CACHE).then((cache) =>
      cache.addAll(["/", "/manifest.webmanifest", "/icons/icon-192.png"]).catch(() => undefined),
    ),
  );
  self.skipWaiting();
});

self.addEventListener("activate", (event) => {
  event.waitUntil(
    caches.keys().then((keys) =>
      Promise.all(
        keys
          .filter((k) => k !== SHELL_CACHE && k !== ACADEMY_CACHE)
          .map((k) => caches.delete(k)),
      ),
    ),
  );
  self.clients.claim();
});

self.addEventListener("fetch", (event) => {
  const req = event.request;
  if (req.method !== "GET") return;

  const url = new URL(req.url);
  if (url.origin !== self.location.origin) return;

  // Never intercept or cache private/live/trading/auth API routes
  if (NETWORK_ONLY_PREFIXES.some((prefix) => url.pathname.startsWith(prefix))) {
    return;
  }

  // Offline-capable Trading Academy & Glossary (public educational reference)
  if (url.pathname.startsWith("/api/v1/education/")) {
    event.respondWith(
      caches.open(ACADEMY_CACHE).then(async (cache) => {
        const cached = await cache.match(req);
        const networkPromise = fetch(req)
          .then((res) => {
            if (res.ok) cache.put(req, res.clone());
            return res;
          })
          .catch(() => cached);
        return cached || networkPromise;
      }),
    );
    return;
  }

  // Static app shell & assets: network-first with cached fallback
  if (req.mode === "navigate" || url.pathname.startsWith("/icons/") || url.pathname.startsWith("/assets/")) {
    event.respondWith(
      fetch(req)
        .then((res) => {
          if (res.ok && !url.pathname.startsWith("/api/")) {
            const copy = res.clone();
            caches.open(SHELL_CACHE).then((c) => c.put(req, copy));
          }
          return res;
        })
        .catch(() => caches.match(req).then((m) => m || caches.match("/"))),
    );
  }
});

self.addEventListener("push", (event) => {
  if (!event.data) return;
  let data = { title: "TRADEWISE Alert", body: "New alert notification.", url: "/alerts" };
  try {
    data = Object.assign(data, event.data.json());
  } catch {
    data.body = event.data.text();
  }
  event.waitUntil(
    self.registration.showNotification(data.title, {
      body: data.body,
      icon: "/icons/icon-192.png",
      badge: "/icons/icon-192.png",
      data: { url: data.url || "/alerts" },
    }),
  );
});

self.addEventListener("notificationclick", (event) => {
  event.notification.close();
  const targetUrl = (event.notification.data && event.notification.data.url) || "/alerts";
  event.waitUntil(self.clients.openWindow(targetUrl));
});
