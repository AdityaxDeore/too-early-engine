import { buildServiceWorker } from "@/lib/swSource";

export const dynamic = "force-static";

export function GET(): Response {
  return new Response(buildServiceWorker(process.env.NEXT_PUBLIC_BUILD_ID ?? "dev"), {
    headers: {
      "Content-Type": "text/javascript; charset=utf-8",
      "Cache-Control": "no-cache, max-age=0, must-revalidate",
      "Service-Worker-Allowed": "/",
    },
  });
}
