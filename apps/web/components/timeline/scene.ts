// three.js scene for the depth view. Loaded with a dynamic import only once a
// result is on screen, so the hero and the answer never wait for it.
import * as THREE from "three";
import { NOW_YEAR } from "@/lib/derive";
import { STATUS_DEPTH, type TimelineLayout } from "@/lib/timeline";
import type { BlockerStatus } from "@/lib/types";

export interface SceneHandle {
  setSelected(index: number | null): void;
  setHovered(index: number | null): void;
  setActive(active: boolean): void;
  dispose(): void;
}

interface Options {
  onSelect(index: number): void;
  onHover(index: number | null): void;
  onLost(): void;
}

const LENGTH = 12;
const RISE = 1.35;
const LANE_DEPTH = 0.62;
const FOV = 32;

type Palette = Record<"ink" | "muted" | "rule" | "frozen" | "melt" | "awake" | "dormant" | "focus" | "paper", THREE.Color>;

function readPalette(el: Element): { palette: Palette; css: Record<keyof Palette, string>; font: string } {
  const style = getComputedStyle(el);
  const token = (name: string) => style.getPropertyValue(name).trim();
  const names = {
    ink: "--color-ink",
    muted: "--color-muted",
    rule: "--color-rule-strong",
    frozen: "--color-frozen",
    melt: "--color-melt",
    awake: "--color-accent",
    dormant: "--color-dormant",
    focus: "--color-focus",
    paper: "--color-paper",
  } as const;
  // The browser resolves whatever syntax the build emitted (hex, lab, oklch).
  const probe = document.createElement("canvas").getContext("2d", { willReadFrequently: true });
  const resolve = (value: string): [number, number, number] => {
    if (!probe || !value) return [0.8, 0.8, 0.8];
    probe.clearRect(0, 0, 1, 1);
    probe.fillStyle = value;
    probe.fillRect(0, 0, 1, 1);
    const [r = 204, g = 204, b = 204] = probe.getImageData(0, 0, 1, 1).data;
    return [r / 255, g / 255, b / 255];
  };
  const palette = {} as Palette;
  const css = {} as Record<keyof Palette, string>;
  for (const key of Object.keys(names) as (keyof Palette)[]) {
    const rgb = resolve(token(names[key]));
    palette[key] = new THREE.Color().setRGB(rgb[0], rgb[1], rgb[2], THREE.SRGBColorSpace);
    css[key] = `rgb(${rgb.map((c) => Math.round(c * 255)).join(" ")})`;
  }
  return { palette, css, font: token("--font-outlier") || "monospace" };
}

function geometryFor(status: BlockerStatus): THREE.BufferGeometry {
  switch (status) {
    case "still_blocked":
      return new THREE.OctahedronGeometry(0.27);
    case "almost":
      return new THREE.CylinderGeometry(0.27, 0.27, 0.14, 6).rotateX(Math.PI / 2);
    case "cleared":
      return new THREE.SphereGeometry(0.25, 28, 18);
    case "unknown":
      return new THREE.TorusGeometry(0.2, 0.045, 8, 28);
  }
}

function colorFor(status: BlockerStatus, p: Palette): THREE.Color {
  return { still_blocked: p.frozen, almost: p.melt, cleared: p.awake, unknown: p.dormant }[status];
}

function label(text: string, color: string, font: string, height: number): THREE.Sprite {
  const canvas = document.createElement("canvas");
  const ctx = canvas.getContext("2d");
  const px = 48;
  canvas.width = Math.max(64, text.length * px * 0.7);
  canvas.height = px * 1.5;
  if (ctx) {
    ctx.font = `${px}px ${font}`;
    ctx.fillStyle = color;
    ctx.textAlign = "center";
    ctx.textBaseline = "middle";
    ctx.fillText(text, canvas.width / 2, canvas.height / 2);
  }
  const texture = new THREE.CanvasTexture(canvas);
  texture.colorSpace = THREE.SRGBColorSpace;
  const sprite = new THREE.Sprite(new THREE.SpriteMaterial({ map: texture, transparent: true, depthWrite: false }));
  sprite.scale.set((height * canvas.width) / canvas.height, height, 1);
  return sprite;
}

const easeOut = (x: number) => 1 - (1 - Math.min(1, Math.max(0, x))) ** 3;

export function createScene(canvas: HTMLCanvasElement, layout: TimelineLayout, opts: Options): SceneHandle {
  const { placed, decades, from, to } = layout;
  const tOf = (year: number) => (year - from) / (to - from);
  const renderer = new THREE.WebGLRenderer({ canvas, antialias: true, alpha: true, powerPreference: "low-power" });
  renderer.setPixelRatio(Math.min(window.devicePixelRatio, 2));
  const { palette, css, font } = readPalette(canvas);

  const scene = new THREE.Scene();
  const camera = new THREE.PerspectiveCamera(FOV, 1, 0.1, 100);
  const world = new THREE.Group();
  scene.add(world);
  scene.add(new THREE.HemisphereLight(palette.ink, palette.paper, 2.2));
  const sun = new THREE.DirectionalLight(palette.ink, 1.6);
  sun.position.set(3, 6, 5);
  scene.add(sun);

  const xOf = (t: number) => (t - 0.5) * LENGTH;
  const maxLane = Math.max(0, ...placed.map((p) => p.lane));
  const iceDepth = 2.4 + maxLane * LANE_DEPTH;
  const front = 1.1;

  // The ice sheet: everything still frozen sits under it.
  const iceGeo = new THREE.PlaneGeometry(LENGTH + 1.4, iceDepth).rotateX(-Math.PI / 2).translate(0, 0, front - iceDepth / 2);
  const ice = new THREE.Mesh(
    iceGeo,
    new THREE.MeshStandardMaterial({ color: palette.frozen, transparent: true, opacity: 0.13, side: THREE.DoubleSide, depthWrite: false, roughness: 0.2 }),
  );
  world.add(ice);
  world.add(new THREE.LineSegments(new THREE.EdgesGeometry(iceGeo), new THREE.LineBasicMaterial({ color: palette.rule })));

  // Time runs along the front edge of the ice.
  const tickPts: number[] = [];
  for (const d of decades) {
    const x = xOf(tOf(d));
    tickPts.push(x, 0, front, x, 0, front + 0.18);
    const tag = label(String(d), css.muted, font, 0.4);
    tag.position.set(x, -0.05, front + 0.5);
    world.add(tag);
  }
  const ticks = new THREE.BufferGeometry();
  ticks.setAttribute("position", new THREE.Float32BufferAttribute(tickPts, 3));
  world.add(new THREE.LineSegments(ticks, new THREE.LineBasicMaterial({ color: palette.rule })));

  // Now: the one warm vertical.
  const nowX = xOf(tOf(NOW_YEAR));
  const nowLine = new THREE.BufferGeometry().setFromPoints([new THREE.Vector3(nowX, -RISE - 0.4, front), new THREE.Vector3(nowX, RISE + 0.5, front)]);
  world.add(new THREE.Line(nowLine, new THREE.LineBasicMaterial({ color: palette.awake })));
  const nowTag = label("now", css.awake, font, 0.4);
  nowTag.position.set(nowX, RISE + 0.75, front);
  world.add(nowTag);

  const markers = placed.map((p, index) => {
    const color = colorFor(p.status, palette);
    const material = new THREE.MeshStandardMaterial({
      color,
      roughness: 0.38,
      emissive: p.status === "cleared" ? color : palette.paper,
      emissiveIntensity: p.status === "cleared" ? 0.35 : 0,
    });
    const mesh = new THREE.Mesh(geometryFor(p.status), material);
    mesh.userData.index = index;
    const x = xOf(p.t);
    const z = -p.lane * LANE_DEPTH;
    const y = STATUS_DEPTH[p.status] * RISE;
    mesh.position.set(x, -RISE - 0.4, z);
    world.add(mesh);

    const stem = new THREE.BufferGeometry().setFromPoints([new THREE.Vector3(x, 0, z), new THREE.Vector3(x, y, z)]);
    const stemLine = new THREE.Line(stem, new THREE.LineBasicMaterial({ color, transparent: true, opacity: 0.45 }));
    world.add(stemLine);

    let block: THREE.LineSegments | null = null;
    if (p.status === "still_blocked") {
      block = new THREE.LineSegments(
        new THREE.EdgesGeometry(new THREE.BoxGeometry(0.68, 0.68, 0.68)),
        new THREE.LineBasicMaterial({ color: palette.frozen, transparent: true, opacity: 0.5 }),
      );
      block.position.copy(mesh.position);
      world.add(block);
    }
    return { mesh, block, y, delay: p.t * 0.9, scale: 1 };
  });

  const halo = new THREE.Mesh(new THREE.RingGeometry(0.42, 0.47, 40), new THREE.MeshBasicMaterial({ color: palette.focus, side: THREE.DoubleSide }));
  halo.visible = false;
  world.add(halo);
  // A thinner, fainter ring follows hover or keyboard focus so it reads apart from the selection.
  const hoverRing = new THREE.Mesh(
    new THREE.RingGeometry(0.4, 0.43, 40),
    new THREE.MeshBasicMaterial({ color: palette.ink, side: THREE.DoubleSide, transparent: true, opacity: 0.55 }),
  );
  hoverRing.visible = false;
  world.add(hoverRing);
  const calm = window.matchMedia("(prefers-reduced-motion: reduce)").matches;

  // Camera rig: light orbit, clamped, with inertia.
  let yaw = -0.12;
  let pitch = 0.42;
  let vYaw = 0;
  let vPitch = 0;
  let distance = 16;
  const target = new THREE.Vector3(0, 0, -maxLane * LANE_DEPTH * 0.5);

  function placeCamera() {
    camera.position.set(
      target.x + distance * Math.sin(yaw) * Math.cos(pitch),
      target.y + distance * Math.sin(pitch),
      target.z + distance * Math.cos(yaw) * Math.cos(pitch),
    );
    camera.lookAt(target);
  }

  function resize() {
    const w = canvas.clientWidth;
    const h = canvas.clientHeight;
    if (!w || !h) return;
    renderer.setSize(w, h, false);
    camera.aspect = w / h;
    const halfWidth = LENGTH / 2 + 1;
    distance = Math.max(11, halfWidth / (Math.tan((FOV * Math.PI) / 360) * camera.aspect) + 1.5);
    camera.updateProjectionMatrix();
    request();
  }

  let selected: number | null = null;
  let hovered: number | null = null;
  let active = false;
  let started = 0;
  let raf = 0;

  function frame(now: number) {
    raf = 0;
    if (!started) started = now;
    const elapsed = (now - started) / 1000;
    let busy = false;

    if (Math.abs(vYaw) > 1e-4 || Math.abs(vPitch) > 1e-4) {
      yaw = THREE.MathUtils.clamp(yaw + vYaw, -0.75, 0.75);
      pitch = THREE.MathUtils.clamp(pitch + vPitch, 0.06, 0.8);
      vYaw *= 0.9;
      vPitch *= 0.9;
      busy = true;
    }
    placeCamera();

    for (const [i, m] of markers.entries()) {
      const rise = easeOut((elapsed - m.delay) / 1.1);
      if (rise < 1) busy = true;
      m.mesh.position.y = THREE.MathUtils.lerp(-RISE - 0.4, m.y, rise);
      m.block?.position.setY(m.mesh.position.y);
      const goal = i === selected ? 1.5 : i === hovered ? 1.25 : 1;
      m.scale = calm ? goal : m.scale + (goal - m.scale) * 0.2;
      if (Math.abs(goal - m.scale) > 0.002) busy = true;
      m.mesh.scale.setScalar(m.scale);
    }

    const sel = selected === null ? undefined : markers[selected];
    halo.visible = Boolean(sel);
    if (sel) {
      halo.position.copy(sel.mesh.position);
      halo.quaternion.copy(camera.quaternion);
    }

    const hov = hovered === null || hovered === selected ? undefined : markers[hovered];
    hoverRing.visible = Boolean(hov);
    if (hov) {
      hoverRing.position.copy(hov.mesh.position);
      hoverRing.quaternion.copy(camera.quaternion);
    }

    renderer.render(scene, camera);
    if (busy) request();
  }

  function request() {
    if (active && !raf) raf = requestAnimationFrame(frame);
  }

  // Pointer: drag to orbit, tap to select.
  const raycaster = new THREE.Raycaster();
  const ndc = new THREE.Vector2();
  const meshes = markers.map((m) => m.mesh);
  let drag: { x: number; y: number; moved: number; id: number } | null = null;

  function pick(e: PointerEvent): number | null {
    const rect = canvas.getBoundingClientRect();
    ndc.set(((e.clientX - rect.left) / rect.width) * 2 - 1, -((e.clientY - rect.top) / rect.height) * 2 + 1);
    raycaster.setFromCamera(ndc, camera);
    const hit = raycaster.intersectObjects(meshes, false)[0];
    return hit ? (hit.object.userData.index as number) : null;
  }

  function onDown(e: PointerEvent) {
    drag = { x: e.clientX, y: e.clientY, moved: 0, id: e.pointerId };
    vYaw = 0;
    vPitch = 0;
  }
  function onMove(e: PointerEvent) {
    if (drag && e.pointerId === drag.id) {
      const dx = e.clientX - drag.x;
      const dy = e.clientY - drag.y;
      drag.moved += Math.abs(dx) + Math.abs(dy);
      drag.x = e.clientX;
      drag.y = e.clientY;
      if (drag.moved > 6 && !canvas.hasPointerCapture(e.pointerId)) canvas.setPointerCapture(e.pointerId);
      vYaw = -dx * 0.0045;
      vPitch = dy * 0.0035;
      request();
      return;
    }
    if (e.pointerType !== "mouse") return;
    const next = pick(e);
    if (next !== hovered) {
      hovered = next;
      canvas.style.cursor = next === null ? "grab" : "pointer";
      opts.onHover(next);
      request();
    }
  }
  function onUp(e: PointerEvent) {
    if (!drag || e.pointerId !== drag.id) return;
    if (drag.moved < 6) {
      const hit = pick(e);
      if (hit !== null) opts.onSelect(hit);
    }
    if (canvas.hasPointerCapture(e.pointerId)) canvas.releasePointerCapture(e.pointerId);
    drag = null;
  }
  function onLeave() {
    if (hovered === null) return;
    hovered = null;
    opts.onHover(null);
    request();
  }
  function onLost(e: Event) {
    e.preventDefault();
    opts.onLost();
  }

  canvas.addEventListener("pointerdown", onDown);
  canvas.addEventListener("pointermove", onMove);
  canvas.addEventListener("pointerup", onUp);
  canvas.addEventListener("pointercancel", onUp);
  canvas.addEventListener("pointerleave", onLeave);
  canvas.addEventListener("webglcontextlost", onLost);
  const ro = new ResizeObserver(resize);
  ro.observe(canvas);
  resize();
  placeCamera();

  return {
    setSelected(index) {
      selected = index;
      request();
    },
    setHovered(index) {
      if (index === hovered) return;
      hovered = index;
      request();
    },
    setActive(next) {
      active = next;
      if (active) request();
      else if (raf) {
        cancelAnimationFrame(raf);
        raf = 0;
      }
    },
    dispose() {
      active = false;
      if (raf) cancelAnimationFrame(raf);
      ro.disconnect();
      canvas.removeEventListener("pointerdown", onDown);
      canvas.removeEventListener("pointermove", onMove);
      canvas.removeEventListener("pointerup", onUp);
      canvas.removeEventListener("pointercancel", onUp);
      canvas.removeEventListener("pointerleave", onLeave);
      canvas.removeEventListener("webglcontextlost", onLost);
      scene.traverse((obj) => {
        const node = obj as THREE.Mesh;
        node.geometry?.dispose();
        const mats = Array.isArray(node.material) ? node.material : node.material ? [node.material] : [];
        for (const m of mats) {
          (m as THREE.SpriteMaterial).map?.dispose();
          m.dispose();
        }
      });
      renderer.dispose();
    },
  };
}
