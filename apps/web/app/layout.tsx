import "@fontsource/gloock/400.css";
import "@fontsource-variable/hanken-grotesk/wght.css";
import "@fontsource-variable/azeret-mono/wght.css";
import "./globals.css";
import type { Metadata, Viewport } from "next";
import type { ReactNode } from "react";

export const metadata: Metadata = {
  title: "Too Early: was your idea just early?",
  description:
    "Find who tried your idea before, what stopped them, whether that blocker has cleared, and what would wake the idea up.",
  applicationName: "Too Early",
  manifest: "/manifest.webmanifest",
};

export const viewport: Viewport = {
  themeColor: "#13213a",
  width: "device-width",
  initialScale: 1,
};

export default function RootLayout({ children }: { children: ReactNode }) {
  return (
    <html lang="en">
      <body>{children}</body>
    </html>
  );
}
