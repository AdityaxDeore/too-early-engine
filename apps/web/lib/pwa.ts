export type UpdateListener = (apply: () => void) => void;

/**
 * Registers the service worker and calls `onUpdate` with an `apply` function once a
 * new version is installed and waiting. `apply` activates it and reloads once.
 * Returns a cleanup function. No-op where service workers are unsupported.
 */
export function registerServiceWorker(onUpdate: UpdateListener): () => void {
  if (!("serviceWorker" in navigator)) return () => {};
  const container = navigator.serviceWorker;
  let cancelled = false;
  let reloading = false;
  let applying = false;

  // Only reload after the user chose to apply an update. The first install also fires
  // controllerchange (clients.claim), and reloading then would wipe in-progress work.
  const onControllerChange = () => {
    if (!applying || reloading) return;
    reloading = true;
    window.location.reload();
  };
  container.addEventListener("controllerchange", onControllerChange);

  const offer = (worker: ServiceWorker) => {
    if (!cancelled) onUpdate(() => {
      applying = true;
      worker.postMessage({ type: "SKIP_WAITING" });
    });
  };

  container
    .register("/sw.js", { scope: "/", updateViaCache: "none" })
    .then((registration) => {
      if (registration.waiting && container.controller) offer(registration.waiting);
      registration.addEventListener("updatefound", () => {
        const worker = registration.installing;
        worker?.addEventListener("statechange", () => {
          if (worker.state === "installed" && container.controller) offer(worker);
        });
      });
    })
    .catch(() => {});

  return () => {
    cancelled = true;
    container.removeEventListener("controllerchange", onControllerChange);
  };
}
