// Tároló: Cloudflare Workers KV (beállítások, futásállapot, GitHub-token).

export interface KVLike {
  get(key: string, type?: "text" | "json"): Promise<any>;
  put(key: string, value: string, opts?: { expirationTtl?: number }): Promise<void>;
  delete(key: string): Promise<void>;
}

export interface Env {
  KV: KVLike;
  ASSETS?: { fetch(req: Request): Promise<Response> };
  ADMIN_PASSWORD?: string;
  GITHUB_TOKEN?: string;
  DEFAULT_RECIPIENTS?: string;
  GITHUB_REPO?: string;
  GITHUB_REF?: string;
  GITHUB_API?: string;
}

export interface Settings {
  recipients: string[];
  sendTime: string;      // "HH:MM" Europe/Budapest
  enabled: boolean;
}

export interface RunState {
  lastScheduledDate: string | null;   // helyi dátum, amikor az ütemező utoljára indított
  lastTrigger: { at: string; mode: string; by: string; ok: boolean; error?: string } | null;
}

export function defaultSettings(env: Env): Settings {
  return {
    recipients: (env.DEFAULT_RECIPIENTS ?? "").split(",").map((s) => s.trim().toLowerCase()).filter(Boolean),
    sendTime: "07:00",
    enabled: true,
  };
}

export async function getSettings(env: Env): Promise<Settings> {
  const saved = (await env.KV.get("settings", "json")) as Partial<Settings> | null;
  return { ...defaultSettings(env), ...(saved ?? {}) };
}

export async function saveSettings(env: Env, s: Settings): Promise<void> {
  await env.KV.put("settings", JSON.stringify(s));
}

export async function getRunState(env: Env): Promise<RunState> {
  const s = (await env.KV.get("run-state", "json")) as Partial<RunState> | null;
  return { lastScheduledDate: null, lastTrigger: null, ...(s ?? {}) };
}

export async function saveRunState(env: Env, s: RunState): Promise<void> {
  await env.KV.put("run-state", JSON.stringify(s));
}

export async function getGithubToken(env: Env): Promise<string | null> {
  return (await env.KV.get("github-token", "text")) || null;
}

export async function setGithubToken(env: Env, token: string): Promise<void> {
  await env.KV.put("github-token", token);
}
