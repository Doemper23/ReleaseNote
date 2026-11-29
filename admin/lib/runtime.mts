import { getGithubToken } from "./store.mts";
import type { GhConfig } from "./github.mts";

export function env(name: string, fallback = ""): string {
  return (globalThis as any).Netlify?.env?.get?.(name) ?? fallback;
}

export async function ghConfig(): Promise<GhConfig | null> {
  const token = (await getGithubToken()) || env("GITHUB_TOKEN");
  if (!token) return null;
  return {
    token,
    repo: env("GITHUB_REPO", "Doemper23/ReleaseNote"),
    ref: env("GITHUB_REF", "claude/vibrant-cerf-gaz7ab"),
  };
}
