import { afterEach, describe, expect, it, vi } from "vitest";
import { registerServiceWorker } from "./pwa";

type Listener = () => void;

function setup(controller: object | null) {
  const container = new EventTarget() as EventTarget & { controller: object | null; register: ReturnType<typeof vi.fn> };
  const worker = Object.assign(new EventTarget(), { state: "installed", postMessage: vi.fn() });
  const registration = Object.assign(new EventTarget(), { waiting: null as unknown, installing: worker as unknown });
  container.controller = controller;
  container.register = vi.fn().mockResolvedValue(registration);
  const reload = vi.fn();
  vi.stubGlobal("navigator", { serviceWorker: container });
  vi.stubGlobal("window", { location: { reload } });
  return { container, registration, worker, reload };
}

const flush = () => new Promise((r) => setTimeout(r, 0));

afterEach(() => vi.unstubAllGlobals());

describe("registerServiceWorker", () => {
  it("does not reload when the first install claims the page", async () => {
    const { container, reload } = setup(null);
    const onUpdate = vi.fn();
    registerServiceWorker(onUpdate);
    await flush();
    container.dispatchEvent(new Event("controllerchange"));
    expect(reload).not.toHaveBeenCalled();
    expect(onUpdate).not.toHaveBeenCalled();
  });

  it("offers an update, and reloads once only after the user applies it", async () => {
    const { container, registration, worker, reload } = setup({});
    let apply: Listener = () => {};
    registerServiceWorker((fn) => (apply = fn));
    await flush();
    registration.dispatchEvent(new Event("updatefound"));
    worker.dispatchEvent(new Event("statechange"));
    container.dispatchEvent(new Event("controllerchange"));
    expect(reload).not.toHaveBeenCalled();
    apply();
    expect(worker.postMessage).toHaveBeenCalledWith({ type: "SKIP_WAITING" });
    container.dispatchEvent(new Event("controllerchange"));
    container.dispatchEvent(new Event("controllerchange"));
    expect(reload).toHaveBeenCalledTimes(1);
  });
});
