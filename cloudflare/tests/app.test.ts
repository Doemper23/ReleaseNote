import { test, beforeEach, afterEach } from "node:test";
import assert from "node:assert/strict";
import nacl from "tweetnacl";
import { handleApi, runScheduler } from "../src/app.ts";
import { b64decode, b64encode, sealedNonce } from "../src/sealedbox.ts";
import type { Env } from "../src/store.ts";

class FakeKV {
  m = new Map<string, string>();
  async get(k: string, type?: string) {
    const v = this.m.get(k);
    if (v === undefined) return null;
    return type === "json" ? JSON.parse(v) : v;
  }
  async put(k: string, v: string) { this.m.set(k, v); }
  async delete(k: string) { this.m.delete(k); }
}

const PW = "teszt-jelszo";
const kp = nacl.box.keyPair();
let calls: { method: string; path: string; body: any }[] = [];
let ghSecrets: string[] = [];
let dispatchFails = false;
const realFetch = globalThis.fetch;

function mockGithub() {
  globalThis.fetch = (async (url: any, init: any = {}) => {
    const u = new URL(String(url));
    const method = init.method ?? "GET";
    const body = init.body ? JSON.parse(init.body) : null;
    const path = u.pathname.replace("/repos/Doemper23/ReleaseNote", "") + u.search;
    calls.push({ method, path, body });
    assert.match(init.headers.Authorization, /^Bearer /);
    const ok = (data: unknown, status = 200) => new Response(JSON.stringify(data), { status });
    if (path.startsWith("/actions/secrets/public-key")) return ok({ key: b64encode(kp.publicKey), key_id: "kid1" });
    if (path.startsWith("/actions/secrets?")) return ok({ secrets: ghSecrets.map((name) => ({ name })) });
    if (method === "PUT" && path.startsWith("/actions/secrets/")) { ghSecrets.push(path.split("/").pop()!); return new Response(null, { status: 204 }); }
    if (path.includes("/dispatches")) return dispatchFails ? ok({ message: "boom" }, 500) : new Response(null, { status: 204 });
    if (path.includes("/runs")) return ok({ workflow_runs: [{ id: 1, display_title: "ReleaseNote [send]", event: "workflow_dispatch", status: "completed", conclusion: "success", created_at: "2026-12-01T06:00:00Z", html_url: "https://x" }] });
    return ok({ message: "nincs" }, 404);
  }) as any;
}

let env: Env;
const req = (method: string, path: string, body?: unknown, pw: string | null = PW, ip = "1.1.1.1") =>
  new Request(`https://admin.example${path}`, {
    method,
    headers: { ...(pw ? { Authorization: `Bearer ${pw}` } : {}), "CF-Connecting-IP": ip },
    body: body === undefined ? undefined : JSON.stringify(body),
  });

beforeEach(() => {
  calls = []; ghSecrets = ["TMDB_READ_TOKEN"]; dispatchFails = false;
  env = { KV: new FakeKV(), ADMIN_PASSWORD: PW, DEFAULT_RECIPIENTS: "Olvaso@Pelda.hu" };
  mockGithub();
});
afterEach(() => { globalThis.fetch = realFetch; });

test("jelszó nélkül 401, rossz jelszóval 401, jó jelszóval 200", async () => {
  assert.equal((await handleApi(req("GET", "/api/state", undefined, null), env)).status, 401);
  assert.equal((await handleApi(req("GET", "/api/state", undefined, "rossz"), env)).status, 401);
  assert.equal((await handleApi(req("GET", "/api/state"), env)).status, 200);
});

test("ADMIN_PASSWORD hiányában 503 (nem engedi be üres jelszóval)", async () => {
  env.ADMIN_PASSWORD = undefined;
  assert.equal((await handleApi(req("GET", "/api/state", undefined, ""), env)).status, 503);
});

test("10 hibás próbálkozás után az IP kizárva, a másik IP nem", async () => {
  for (let i = 0; i < 10; i++) await handleApi(req("GET", "/api/state", undefined, "rossz"), env);
  assert.equal((await handleApi(req("GET", "/api/state", undefined, PW), env)).status, 429);   // még a jó jelszó is
  assert.equal((await handleApi(req("GET", "/api/state", undefined, PW, "2.2.2.2"), env)).status, 200);
});

test("állapot GitHub-token nélkül: alapértelmezett címzett, 07:00, nincs kapcsolat", async () => {
  const s = await (await handleApi(req("GET", "/api/state"), env, new Date("2026-12-01T05:00:00Z"))).json() as any;
  assert.deepEqual(s.settings, { recipients: ["olvaso@pelda.hu"], sendTime: "07:00", enabled: true });
  assert.equal(s.github.connected, false);
  assert.equal(s.nextRun, "ma 07:00");
  assert.ok(s.writableSecrets.includes("MDBLIST_API_KEY"));
  assert.equal(calls.length, 0);
});

test("GitHub-token mentése: ellenőrzi, majd titkosítva átírja a MAIL_TO secretet", async () => {
  const token = "github_pat_" + "x".repeat(30);
  const r = await handleApi(req("PUT", "/api/github-token", { token }), env);
  assert.equal(r.status, 200);
  const put = calls.find((c) => c.method === "PUT" && c.path.endsWith("/secrets/MAIL_TO"))!;
  assert.ok(put, "MAIL_TO secret írva");
  assert.equal(put.body.key_id, "kid1");
  const sealed = b64decode(put.body.encrypted_value);
  const epk = sealed.slice(0, 32);
  const plain = nacl.box.open(sealed.slice(32), sealedNonce(epk, kp.publicKey), epk, kp.secretKey);
  assert.equal(new TextDecoder().decode(plain!), "olvaso@pelda.hu");
  const s = await (await handleApi(req("GET", "/api/state"), env)).json() as any;
  assert.equal(s.github.connected, true);
  assert.deepEqual(s.github.missing.sort(), ["SMTP_PASSWORD", "SMTP_USER"]);   // TMDB és (az átírt) MAIL_TO megvan
});

test("beállítások: rossz időpont és rossz e-mail elutasítva; jó mentés átírja a MAIL_TO-t", async () => {
  await handleApi(req("PUT", "/api/github-token", { token: "github_pat_" + "x".repeat(30) }), env);
  calls = [];
  assert.equal((await handleApi(req("PUT", "/api/settings", { recipients: ["a@b.hu"], sendTime: "7:5", enabled: true }), env)).status, 400);
  assert.equal((await handleApi(req("PUT", "/api/settings", { recipients: ["nem-email"], sendTime: "07:00", enabled: true }), env)).status, 400);
  const ok = await handleApi(req("PUT", "/api/settings", { recipients: ["a@b.hu", "c@d.com"], sendTime: "08:30", enabled: true }), env);
  assert.equal(ok.status, 200);
  const s = (await ok.json() as any).state;
  assert.deepEqual(s.settings.recipients, ["a@b.hu", "c@d.com"]);
  assert.equal(s.settings.sendTime, "08:30");
  assert.ok(calls.some((c) => c.method === "PUT" && c.path.endsWith("/secrets/MAIL_TO")));
});

test("kulcsok: csak a megengedett nevek írhatók; MDBLIST_API_KEY igen", async () => {
  await handleApi(req("PUT", "/api/github-token", { token: "github_pat_" + "x".repeat(30) }), env);
  assert.equal((await handleApi(req("PUT", "/api/secret", { name: "ADMIN_PASSWORD", value: "x" }), env)).status, 400);
  assert.equal((await handleApi(req("PUT", "/api/secret", { name: "MDBLIST_API_KEY", value: " abc " }), env)).status, 200);
  assert.ok(ghSecrets.includes("MDBLIST_API_KEY"));
});

test("Szinkronizálás most: a megfelelő móddal indítja a workflow-t a megadott ágon", async () => {
  await handleApi(req("PUT", "/api/github-token", { token: "github_pat_" + "x".repeat(30) }), env);
  calls = [];
  const r = await handleApi(req("POST", "/api/sync", { mode: "test" }), env);
  assert.equal(r.status, 200);
  const d = calls.find((c) => c.path.includes("/dispatches"))!;
  assert.equal(d.path, "/actions/workflows/daily.yml/dispatches");
  assert.deepEqual(d.body, { ref: "claude/vibrant-cerf-gaz7ab", inputs: { mode: "test" } });
  assert.equal(((await r.json()) as any).state.lastTrigger.mode, "test");
  assert.equal((await handleApi(req("POST", "/api/sync", { mode: "torles" }), env)).status, 400);
});

test("ütemező: 07:00-kor (téli és nyári idő) egyszer indít, naponta egyszer", async () => {
  await handleApi(req("PUT", "/api/github-token", { token: "github_pat_" + "x".repeat(30) }), env);
  calls = [];
  assert.equal(await runScheduler(env, new Date("2026-12-01T05:55:00Z")), "nem esedékes");    // 06:55 CET
  assert.equal(await runScheduler(env, new Date("2026-12-01T06:00:00Z")), "elindítva");       // 07:00 CET
  assert.equal(await runScheduler(env, new Date("2026-12-01T06:05:00Z")), "nem esedékes");    // már ment
  assert.equal(calls.filter((c) => c.path.includes("/dispatches")).length, 1);
  assert.equal(await runScheduler(env, new Date("2026-07-01T05:00:00Z")), "elindítva");       // 07:00 CEST
});

test("ütemező: hiba esetén nem jelöli késznek, a következő futás újrapróbálja", async () => {
  await handleApi(req("PUT", "/api/github-token", { token: "github_pat_" + "x".repeat(30) }), env);
  dispatchFails = true;
  assert.equal(await runScheduler(env, new Date("2026-12-01T06:00:00Z")), "hiba");
  dispatchFails = false;
  assert.equal(await runScheduler(env, new Date("2026-12-01T06:05:00Z")), "elindítva");
});

test("ütemező: kikapcsolva vagy token nélkül nem indít", async () => {
  assert.equal(await runScheduler(env, new Date("2026-12-01T06:00:00Z")), "nincs token");
  await env.KV.put("settings", JSON.stringify({ recipients: ["a@b.hu"], sendTime: "07:00", enabled: false }));
  assert.equal(await runScheduler(env, new Date("2026-12-01T06:00:00Z")), "nem esedékes");
});

test("ismeretlen útvonal 404", async () => {
  assert.equal((await handleApi(req("GET", "/api/nincs"), env)).status, 404);
});
