import type { MetadataRoute } from "next";

export default function manifest(): MetadataRoute.Manifest {
  return {
    name: "Too Early",
    short_name: "Too Early",
    description: "Was your idea just too early? Sourced attempts, blockers, and the conditions that would wake it.",
    start_url: "/",
    display: "standalone",
    background_color: "#13213a",
    theme_color: "#13213a",
    icons: [
      { src: "/icon.svg", sizes: "any", type: "image/svg+xml", purpose: "any" },
      { src: "/icon-maskable.svg", sizes: "any", type: "image/svg+xml", purpose: "maskable" },
    ],
  };
}
