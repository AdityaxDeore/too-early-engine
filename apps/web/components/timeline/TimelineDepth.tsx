"use client";

import { useEffect, useRef } from "react";
import type { TimelineLayout } from "@/lib/timeline";
import type { SceneHandle } from "./scene";
import styles from "./Timeline.module.css";

interface Props {
  layout: TimelineLayout;
  selected: number | null;
  hovered: number | null;
  onSelect: (index: number) => void;
  onHover: (index: number | null) => void;
  onFail: () => void;
}

/** Hosts the three.js scene. three is imported here, on demand, never in the main bundle. */
export function TimelineDepth({ layout, selected, hovered, onSelect, onHover, onFail }: Props) {
  const canvasRef = useRef<HTMLCanvasElement>(null);
  const handleRef = useRef<SceneHandle | null>(null);
  const latest = useRef({ selected, hovered, onSelect, onHover, onFail });

  useEffect(() => {
    latest.current = { selected, hovered, onSelect, onHover, onFail };
  });

  useEffect(() => {
    let disposed = false;
    let observer: IntersectionObserver | undefined;
    import("./scene")
      .then(({ createScene }) => {
        const canvas = canvasRef.current;
        if (disposed || !canvas) return;
        const handle = createScene(canvas, layout, {
          onSelect: (i) => latest.current.onSelect(i),
          onHover: (i) => latest.current.onHover(i),
          onLost: () => latest.current.onFail(),
        });
        handleRef.current = handle;
        handle.setSelected(latest.current.selected);
        handle.setHovered(latest.current.hovered);
        observer = new IntersectionObserver(([entry]) => handle.setActive(Boolean(entry?.isIntersecting)));
        observer.observe(canvas);
      })
      .catch(() => {
        if (!disposed) latest.current.onFail();
      });
    return () => {
      disposed = true;
      observer?.disconnect();
      handleRef.current?.dispose();
      handleRef.current = null;
    };
  }, [layout]);

  useEffect(() => {
    handleRef.current?.setSelected(selected);
  }, [selected]);

  useEffect(() => {
    handleRef.current?.setHovered(hovered);
  }, [hovered]);

  return <canvas ref={canvasRef} className={styles.canvas} aria-hidden="true" />;
}
