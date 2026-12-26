import type { MetadataRoute } from "next";

export default function manifest(): MetadataRoute.Manifest {
  return {
    name: "Too Early",
    short_name: "Too Early",
    description: "Was your idea just too early? Sourced attempts, blockers, and the conditions that would wake it.",
    id: "/",
    lang: "en",
    start_url: "/",
    scope: "/",
    categories: ["productivity", "business"],
    display: "standalone",
    background_color: "#13213a",
    theme_color: "#13213a",
    icons: [
      { src: "/icon-192.png", sizes: "192x192", type: "image/png", purpose: "any" },
      { src: "/icon-512.png", sizes: "512x512", type: "image/png", purpose: "any" },
      { src: "/icon-maskable-192.png", sizes: "192x192", type: "image/png", purpose: "maskable" },
      { src: "/icon-maskable-512.png", sizes: "512x512", type: "image/png", purpose: "maskable" },
      { src: "/icon.svg", sizes: "any", type: "image/svg+xml", purpose: "any" },
    ],
  };
}
