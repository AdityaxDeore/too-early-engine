/** Precached on install: the app shell and what the manifest and head reference. */
export const PRECACHE_URLS: readonly string[] = [
  "/",
  "/manifest.webmanifest",
  "/icon.svg",
  "/icon-192.png",
  "/icon-512.png",
];

export const CACHE_PREFIX = "too-early-";

/**
 * Source of the service worker, versioned per build.
 *
 * Policy: only same-origin GET requests are ever cached. The API lives on another
 * origin (and any same-origin /api path is excluded too), so analysis results,
 * health checks and SSE streams always hit the network and are never served stale.
 * Navigations are network-first with the cached shell as the offline fallback;
 * hashed /_next/static assets are cache-first. A new worker waits until the page
 * asks it to take over (SKIP_WAITING), so users choose when to reload.
 */
export function buildServiceWorker(version: string): string {
  return `"use strict";
const VERSION = ${JSON.stringify(version)};
const CACHE = ${JSON.stringify(CACHE_PREFIX)} + VERSION;
const PRECACHE = ${JSON.stringify(PRECACHE_URLS)};
const SHELL = "/";

self.addEventListener("install", (event) => {
  event.waitUntil(caches.open(CACHE).then((cache) => cache.addAll(PRECACHE)));
});

self.addEventListener("activate", (event) => {
  event.waitUntil(
    caches
      .keys()
      .then((keys) =>
        Promise.all(keys.filter((k) => k.startsWith(${JSON.stringify(CACHE_PREFIX)}) && k !== CACHE).map((k) => caches.delete(k))),
      )
      .then(() => self.clients.claim()),
  );
});

self.addEventListener("message", (event) => {
  if (event.data && event.data.type === "SKIP_WAITING") self.skipWaiting();
});

function cacheable(request, url) {
  if (request.method !== "GET") return false;
  if (url.origin !== self.location.origin) return false;
  if (url.pathname.startsWith("/api/")) return false;
  if ((request.headers.get("accept") || "").includes("text/event-stream")) return false;
  return true;
}

async function put(request, response) {
  if (response && response.ok && response.type === "basic") {
    const cache = await caches.open(CACHE);
    await cache.put(request, response.clone());
  }
  return response;
}

async function navigate(request) {
  try {
    return await put(SHELL, await fetch(request));
  } catch (error) {
    const cached = await caches.match(SHELL);
    if (cached) return cached;
    throw error;
  }
}

async function cacheFirst(request) {
  const cached = await caches.match(request);
  return cached || put(request, await fetch(request));
}

self.addEventListener("fetch", (event) => {
  const request = event.request;
  const url = new URL(request.url);
  if (!cacheable(request, url)) return;
  if (request.mode === "navigate") {
    event.respondWith(navigate(request));
  } else if (url.pathname.startsWith("/_next/static/") || PRECACHE.includes(url.pathname)) {
    event.respondWith(cacheFirst(request));
  }
});
`;
}
