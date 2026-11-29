import { seal } from "./sealedbox.mts";

export const WORKFLOW = "daily.yml";

export interface GhConfig { token: string; repo: string; ref: string }

async function gh(cfg: GhConfig, path: string, init: RequestInit = {}): Promise<Response> {
  const res = await fetch(`https://api.github.com/repos/${cfg.repo}${path}`, {
    ...init,
    headers: {
      Authorization: `Bearer ${cfg.token}`,
      Accept: "application/vnd.github+json",
      "X-GitHub-Api-Version": "2022-11-28",
      "User-Agent": "releasenote-admin",
      ...(init.body ? { "Content-Type": "application/json" } : {}),
    },
  });
  if (!res.ok) {
    const text = await res.text();
    throw new Error(`GitHub API ${res.status} (${path}): ${text.slice(0, 300)}`);
  }
  return res;
}

export type Mode = "send" | "preview" | "test";

export async function dispatch(cfg: GhConfig, mode: Mode): Promise<void> {
  await gh(cfg, `/actions/workflows/${WORKFLOW}/dispatches`, {
    method: "POST",
    body: JSON.stringify({ ref: cfg.ref, inputs: { mode } }),
  });
}

export async function listRuns(cfg: GhConfig, perPage = 10) {
  const res = await gh(cfg, `/actions/workflows/${WORKFLOW}/runs?per_page=${perPage}`);
  const data = await res.json();
  return (data.workflow_runs ?? []).map((r: any) => ({
    id: r.id,
    title: r.display_title,
    event: r.event,
    status: r.status,
    conclusion: r.conclusion,
    created_at: r.created_at,
    updated_at: r.updated_at,
    url: r.html_url,
  }));
}

export async function listSecretNames(cfg: GhConfig): Promise<string[]> {
  const res = await gh(cfg, `/actions/secrets?per_page=100`);
  const data = await res.json();
  return (data.secrets ?? []).map((s: any) => s.name);
}

export async function putSecret(cfg: GhConfig, name: string, value: string): Promise<void> {
  if (!/^[A-Z_][A-Z0-9_]*$/.test(name)) throw new Error(`Érvénytelen secret név: ${name}`);
  const keyRes = await gh(cfg, `/actions/secrets/public-key`);
  const { key, key_id } = await keyRes.json();
  await gh(cfg, `/actions/secrets/${name}`, {
    method: "PUT",
    body: JSON.stringify({ encrypted_value: seal(value, key), key_id }),
  });
}
