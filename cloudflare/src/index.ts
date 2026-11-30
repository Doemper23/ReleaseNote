import { handleApi, runScheduler } from "./app.ts";
import type { Env } from "./store.ts";

export default {
  async fetch(req: Request, env: Env): Promise<Response> {
    const url = new URL(req.url);
    if (url.pathname.startsWith("/api/")) return handleApi(req, env);
    // minden más a statikus felület (a Workers Assets szolgálja ki; ide csak tartalék)
    return env.ASSETS ? env.ASSETS.fetch(req) : new Response("Nem található.", { status: 404 });
  },

  async scheduled(_event: unknown, env: Env): Promise<void> {
    await runScheduler(env);
  },
};
