import { dispatch, listRuns, listSecretNames, putSecret, type GhConfig, type Mode } from "./github.ts";
import { localParts, nextRunLabel, parseHHMM, isDue, TZ } from "./schedule.ts";
import {
  getGithubToken, getRunState, getSettings, saveRunState, saveSettings, setGithubToken,
  type Env, type Settings,
} from "./store.ts";
import { cleanRecipients } from "./validate.ts";

// Az admin felületről beállítható GitHub Actions secretek (csak írhatók, sosem olvashatók vissza).
export const WRITABLE_SECRETS = [
  "TMDB_READ_TOKEN", "SMTP_USER", "SMTP_PASSWORD", "SMTP_HOST", "SMTP_PORT", "MAIL_FROM",
  "MDBLIST_API_KEY", "OMDB_API_KEY", "ANTHROPIC_API_KEY", "TELEGRAM_BOT_TOKEN", "TELEGRAM_CHAT_ID",
];
export const REQUIRED_SECRETS = ["TMDB_READ_TOKEN", "SMTP_USER", "SMTP_PASSWORD", "MAIL_TO"];

const MAX_FAILS = 10;           // ennyi hibás jelszó után az IP 15 percre kizárva
const FAIL_TTL_SECONDS = 900;

const json = (data: unknown, status = 200) =>
  new Response(JSON.stringify(data), { status, headers: { "content-type": "application/json; charset=utf-8", "cache-control": "no-store" } });
const err = (message: string, status = 400) => json({ error: message }, status);

async function sha256(s: string): Promise<Uint8Array> {
  return new Uint8Array(await crypto.subtle.digest("SHA-256", new TextEncoder().encode(s)));
}

async function safeEqual(a: string, b: string): Promise<boolean> {
  const [x, y] = await Promise.all([sha256(a), sha256(b)]);
  let diff = 0;
  for (let i = 0; i < x.length; i++) diff |= x[i] ^ y[i];
  return diff === 0;
}

/** null = belépett; különben a hibaválasz. Hibás próbálkozásokat IP-nként számolunk. */
export async function authorize(req: Request, env: Env): Promise<Response | null> {
  if (!env.ADMIN_PASSWORD) return err("Az ADMIN_PASSWORD nincs beállítva a Workeren.", 503);
  const ip = req.headers.get("CF-Connecting-IP") ?? "ismeretlen";
  const failKey = `fail:${ip}`;
  const fails = Number((await env.KV.get(failKey, "text")) ?? 0);
  if (fails >= MAX_FAILS) return err("Túl sok hibás próbálkozás, próbáld újra 15 perc múlva.", 429);
  const given = (req.headers.get("authorization") ?? "").replace(/^Bearer\s+/i, "");
  if (given && (await safeEqual(given, env.ADMIN_PASSWORD))) return null;
  if (given) await env.KV.put(failKey, String(fails + 1), { expirationTtl: FAIL_TTL_SECONDS });
  return err("Hibás vagy hiányzó admin jelszó.", 401);
}

export async function ghConfig(env: Env): Promise<GhConfig | null> {
  const token = (await getGithubToken(env)) || env.GITHUB_TOKEN;
  if (!token) return null;
  return {
    token,
    repo: env.GITHUB_REPO || "Doemper23/ReleaseNote",
    ref: env.GITHUB_REF || "claude/vibrant-cerf-gaz7ab",
    apiBase: env.GITHUB_API || undefined,
  };
}

async function syncMailTo(env: Env, settings: Settings): Promise<string | null> {
  const gh = await ghConfig(env);
  if (!gh) return "Nincs GitHub token – a címzettek csak a token megadása után kerülnek át a küldőbe.";
  await putSecret(gh, "MAIL_TO", settings.recipients.join(","));
  return null;
}

async function state(env: Env, now: Date) {
  const [settings, run, gh] = await Promise.all([getSettings(env), getRunState(env), ghConfig(env)]);
  let secrets: string[] = [];
  let runs: unknown[] = [];
  let githubError: string | null = null;
  if (gh) {
    try {
      [secrets, runs] = await Promise.all([listSecretNames(gh), listRuns(gh)]);
    } catch (e) {
      githubError = (e as Error).message;
    }
  }
  return {
    settings,
    timezone: TZ,
    localNow: localParts(now).hhmm,
    nextRun: settings.enabled ? nextRunLabel(now, settings.sendTime, run.lastScheduledDate) : "kikapcsolva",
    lastTrigger: run.lastTrigger,
    github: {
      connected: Boolean(gh), repo: gh?.repo ?? null, ref: gh?.ref ?? null, error: githubError,
      secrets, missing: gh && !githubError ? REQUIRED_SECRETS.filter((s) => !secrets.includes(s)) : [],
    },
    writableSecrets: WRITABLE_SECRETS,
    runs,
  };
}

export async function handleApi(req: Request, env: Env, now = new Date()): Promise<Response> {
  const denied = await authorize(req, env);
  if (denied) return denied;
  const route = new URL(req.url).pathname.replace(/^\/api\/?/, "");

  try {
    if (route === "state" && req.method === "GET") return json(await state(env, now));

    if (route === "settings" && req.method === "PUT") {
      const body = (await req.json()) as any;
      if (parseHHMM(body.sendTime) === null) return err("Az időpont formátuma ÓÓ:PP legyen (pl. 07:00).");
      let recipients: string[];
      try {
        recipients = cleanRecipients(body.recipients);
      } catch (e) {
        return err((e as Error).message);
      }
      const settings: Settings = { recipients, sendTime: body.sendTime, enabled: Boolean(body.enabled) };
      const prev = await getSettings(env);
      await saveSettings(env, settings);
      let warning: string | null = null;
      if (prev.recipients.join(",") !== settings.recipients.join(",")) warning = await syncMailTo(env, settings);
      return json({ ok: true, warning, state: await state(env, now) });
    }

    if (route === "github-token" && req.method === "PUT") {
      const { token } = (await req.json()) as any;
      if (!token || typeof token !== "string" || token.length < 20) return err("Érvénytelen GitHub token.");
      await setGithubToken(env, token.trim());
      const gh = await ghConfig(env);
      try {
        await listSecretNames(gh!);
      } catch (e) {
        return err(`A token elmentve, de a GitHub elutasította: ${(e as Error).message}`);
      }
      const warning = await syncMailTo(env, await getSettings(env));
      return json({ ok: true, warning, state: await state(env, now) });
    }

    if (route === "secret" && req.method === "PUT") {
      const { name, value } = (await req.json()) as any;
      if (!WRITABLE_SECRETS.includes(name)) return err("Ez a kulcs nem állítható be innen.");
      if (!value || typeof value !== "string") return err("Üres érték.");
      const gh = await ghConfig(env);
      if (!gh) return err("Előbb add meg a GitHub tokent.");
      await putSecret(gh, name, value.trim());
      return json({ ok: true, state: await state(env, now) });
    }

    if (route === "sync" && req.method === "POST") {
      const { mode } = (await req.json()) as any;
      if (!["send", "preview", "test"].includes(mode)) return err("Ismeretlen mód.");
      const gh = await ghConfig(env);
      if (!gh) return err("Előbb add meg a GitHub tokent.");
      const run = await getRunState(env);
      try {
        await dispatch(gh, mode as Mode);
        run.lastTrigger = { at: now.toISOString(), mode, by: "admin", ok: true };
      } catch (e) {
        run.lastTrigger = { at: now.toISOString(), mode, by: "admin", ok: false, error: (e as Error).message };
        await saveRunState(env, run);
        throw e;
      }
      await saveRunState(env, run);
      return json({ ok: true, state: await state(env, now) });
    }

    return err("Nem található.", 404);
  } catch (e) {
    console.error(e);
    return err((e as Error).message, 500);
  }
}

/** 5 percenként fut (UTC cron), és Europe/Budapest helyi idő szerint dönti el, esedékes-e a napi küldés.
 *  Így a nyári/téli időszámítás váltása automatikusan helyes, az időpont pedig az admin felületről módosítható. */
export async function runScheduler(env: Env, now = new Date()): Promise<"nem esedékes" | "elindítva" | "hiba" | "nincs token"> {
  const settings = await getSettings(env);
  const run = await getRunState(env);
  if (!isDue(now, settings.sendTime, run.lastScheduledDate, settings.enabled)) return "nem esedékes";

  const gh = await ghConfig(env);
  if (!gh) {
    console.warn("Esedékes küldés, de nincs GitHub token beállítva.");
    return "nincs token";
  }
  const today = localParts(now).date;
  let result: "elindítva" | "hiba" = "elindítva";
  try {
    await dispatch(gh, "send");
    run.lastScheduledDate = today;
    run.lastTrigger = { at: now.toISOString(), mode: "send", by: "ütemező", ok: true };
    console.log(`Napi küldés elindítva (${today} ${settings.sendTime}).`);
  } catch (e) {
    // lastScheduledDate nem frissül → a következő 5 perces futás újrapróbálja az utolérési ablakon belül
    run.lastTrigger = { at: now.toISOString(), mode: "send", by: "ütemező", ok: false, error: (e as Error).message };
    console.error(e);
    result = "hiba";
  }
  await saveRunState(env, run);
  return result;
}
