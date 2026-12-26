import { existsSync } from "node:fs";
import { describe, expect, it, vi } from "vitest";
import manifest from "../app/manifest";
import { buildServiceWorker, CACHE_PREFIX, PRECACHE_URLS } from "./swSource";

type Handler = (event: Record<string, unknown>) => void;

function load(version: string, existing: string[] = []) {
  const handlers: Partial<Record<string, Handler>> = {};
  const stores = new Map<string, Map<string, unknown>>(existing.map((k) => [k, new Map()]));
  const keyOf = (r: unknown) => (typeof r === "string" ? r : new URL((r as Request).url).pathname);
  const caches = {
    open: async (name: string) => {
      const store = stores.get(name) ?? new Map();
      stores.set(name, store);
      return {
        addAll: async (urls: string[]) => urls.forEach((u) => store.set(u, "precached")),
        put: async (r: unknown, res: unknown) => void store.set(keyOf(r), res),
      };
    },
    keys: async () => [...stores.keys()],
    delete: async (k: string) => stores.delete(k),
    match: async (r: unknown) => [...stores.values()].map((s) => s.get(keyOf(r))).find(Boolean),
  };
  const self = {
    location: { origin: "https://app.test" },
    addEventListener: (type: string, h: Handler) => void (handlers[type] = h),
    clients: { claim: vi.fn(async () => {}) },
    skipWaiting: vi.fn(),
  };
  new Function("self", "caches", "fetch", buildServiceWorker(version))(self, caches, vi.fn(async () => { throw new TypeError("offline"); }));
  const run = (type: string, event: Record<string, unknown>) => {
    let p: Promise<unknown> | undefined;
    handlers[type]?.({ ...event, waitUntil: (x: Promise<unknown>) => (p = x), respondWith: (x: Promise<unknown>) => (p = x) });
    return p;
  };
  return { handlers, stores, self, run };
}

const req = (url: string, init: { method?: string; mode?: string; accept?: string } = {}) => ({
  url,
  method: init.method ?? "GET",
  mode: init.mode ?? "no-cors",
  headers: { get: () => init.accept ?? "" },
});

describe("service worker", () => {
  it("precaches the shell into a versioned cache on install", async () => {
    const sw = load("v1");
    await sw.run("install", {});
    expect([...sw.stores.get(`${CACHE_PREFIX}v1`)!.keys()]).toEqual([...PRECACHE_URLS]);
  });

  it("drops old versions on activate and claims clients", async () => {
    const sw = load("v2", [`${CACHE_PREFIX}v1`, `${CACHE_PREFIX}v2`, "other-app"]);
    await sw.run("activate", {});
    expect([...sw.stores.keys()].sort()).toEqual(["other-app", `${CACHE_PREFIX}v2`]);
    expect(sw.self.clients.claim).toHaveBeenCalled();
  });

  it("waits for SKIP_WAITING instead of taking over on install", async () => {
    const sw = load("v1");
    await sw.run("install", {});
    expect(sw.self.skipWaiting).not.toHaveBeenCalled();
    sw.handlers.message?.({ data: { type: "SKIP_WAITING" } });
    expect(sw.self.skipWaiting).toHaveBeenCalledOnce();
  });

  it.each([
    ["cross-origin API", req("http://localhost:8000/analyze")],
    ["cross-origin health", req("http://localhost:8000/health")],
    ["same-origin /api", req("https://app.test/api/analyze")],
    ["POST", req("https://app.test/_next/static/a.js", { method: "POST" })],
    ["event stream", req("https://app.test/stream", { accept: "text/event-stream" })],
  ])("never intercepts %s", (_name, request) => {
    const sw = load("v1");
    const respondWith = vi.fn();
    sw.handlers.fetch?.({ request, respondWith });
    expect(respondWith).not.toHaveBeenCalled();
  });

  it("serves the cached shell when a navigation fails offline", async () => {
    const sw = load("v1");
    await sw.run("install", {});
    const out = await sw.run("fetch", { request: req("https://app.test/?idea=x", { mode: "navigate" }) });
    expect(out).toBe("precached");
  });

  it("answers hashed static assets cache-first", async () => {
    const sw = load("v1");
    const cache = await (async () => { await sw.run("install", {}); return sw.stores.get(`${CACHE_PREFIX}v1`)!; })();
    cache.set("/_next/static/app.js", "cached-js");
    const out = await sw.run("fetch", { request: req("https://app.test/_next/static/app.js") });
    expect(out).toBe("cached-js");
  });
});

describe("manifest", () => {
  const m = manifest();
  it("is installable", () => {
    expect(m.id).toBe("/");
    expect(m.scope).toBe("/");
    expect(m.display).toBe("standalone");
    for (const key of ["name", "short_name", "start_url", "theme_color", "background_color"] as const) {
      expect(m[key]).toBeTruthy();
    }
  });
  it("ships 192 and 512 PNG icons in any and maskable, all present on disk", () => {
    const icons = m.icons ?? [];
    for (const purpose of ["any", "maskable"]) {
      for (const sizes of ["192x192", "512x512"]) {
        expect(icons.some((i) => i.purpose === purpose && i.sizes === sizes && i.type === "image/png")).toBe(true);
      }
    }
    for (const i of icons) expect(existsSync(`public${i.src}`)).toBe(true);
  });
  it("precaches only files the manifest and shell can resolve", () => {
    for (const url of PRECACHE_URLS) {
      if (url !== "/" && url !== "/manifest.webmanifest") expect(existsSync(`public${url}`)).toBe(true);
    }
  });
});
