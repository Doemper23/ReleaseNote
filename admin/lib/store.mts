import { getStore } from "@netlify/blobs";

export interface Settings {
  recipients: string[];
  sendTime: string;      // "HH:MM" Europe/Budapest
  enabled: boolean;
}

export interface RunState {
  lastScheduledDate: string | null;   // helyi dátum, amikor az ütemező utoljára indított
  lastTrigger: { at: string; mode: string; by: string; ok: boolean; error?: string } | null;
}

const store = () => getStore({ name: "releasenote", consistency: "strong" });

export function defaultSettings(): Settings {
  const env = (globalThis as any).Netlify?.env?.get?.("DEFAULT_RECIPIENTS") ?? "";
  return {
    recipients: env.split(",").map((s: string) => s.trim()).filter(Boolean),
    sendTime: "07:00",
    enabled: true,
  };
}

export async function getSettings(): Promise<Settings> {
  const s = (await store().get("settings", { type: "json" })) as Settings | null;
  return { ...defaultSettings(), ...(s ?? {}) };
}

export async function saveSettings(s: Settings): Promise<void> {
  await store().setJSON("settings", s);
}

export async function getRunState(): Promise<RunState> {
  const s = (await store().get("run-state", { type: "json" })) as RunState | null;
  return { lastScheduledDate: null, lastTrigger: null, ...(s ?? {}) };
}

export async function saveRunState(s: RunState): Promise<void> {
  await store().setJSON("run-state", s);
}

export async function getGithubToken(): Promise<string | null> {
  return (await store().get("github-token")) || null;
}

export async function setGithubToken(token: string): Promise<void> {
  await store().set("github-token", token);
}
