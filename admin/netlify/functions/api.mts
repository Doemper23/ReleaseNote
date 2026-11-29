import type { Config, Context } from "@netlify/functions";
import { timingSafeEqual, createHash } from "node:crypto";
import { dispatch, listRuns, listSecretNames, putSecret, type Mode } from "../../lib/github.mts";
import { ghConfig, env } from "../../lib/runtime.mts";
import { nextRunLabel, parseHHMM, localParts, TZ } from "../../lib/schedule.mts";
import {
  getRunState, getSettings, saveRunState, saveSettings, setGithubToken, type Settings,
} from "../../lib/store.mts";
import { cleanRecipients } from "../../lib/validate.mts";

// Az admin felületről beállítható GitHub Actions secretek (csak írhatók, sosem olvashatók vissza).
const WRITABLE_SECRETS = [
  "TMDB_READ_TOKEN", "SMTP_USER", "SMTP_PASSWORD", "SMTP_HOST", "SMTP_PORT", "MAIL_FROM",
  "MDBLIST_API_KEY", "OMDB_API_KEY", "ANTHROPIC_API_KEY", "TELEGRAM_BOT_TOKEN", "TELEGRAM_CHAT_ID",
];
const REQUIRED_SECRETS = ["TMDB_READ_TOKEN", "SMTP_USER", "SMTP_PASSWORD", "MAIL_TO"];

const json = (data: unknown, status = 200) => Response.json(data, { status });
const err = (message: string, status = 400) => json({ error: message }, status);

function authorized(req: Request, context: Context): boolean {
  // A projekt Netlify csapat-belépéssel védett: ha a Netlify azonosította a látogatót, beengedjük.
  if (context.user?.id) return true;
  // Tartalék: admin jelszó (ha a projekt valaha nyilvánossá válna).
  const expected = env("ADMIN_PASSWORD");
  if (!expected) return false;
  const given = (req.headers.get("authorization") ?? "").replace(/^Bearer\s+/i, "");
  const a = createHash("sha256").update(given).digest();
  const b = createHash("sha256").update(expected).digest();
  return timingSafeEqual(a, b);
}

async function syncMailTo(settings: Settings): Promise<string | null> {
  const gh = await ghConfig();
  if (!gh) return "Nincs GitHub token – a címzettek csak a token megadása után kerülnek át a küldőbe.";
  await putSecret(gh, "MAIL_TO", settings.recipients.join(","));
  return null;
}

async function state() {
  const [settings, run, gh] = await Promise.all([getSettings(), getRunState(), ghConfig()]);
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
  const now = new Date();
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

export default async (req: Request, context: Context) => {
  if (!authorized(req, context)) return err("Hibás vagy hiányzó admin jelszó.", 401);
  const route = new URL(req.url).pathname.replace(/^\/api\/?/, "");

  try {
    if (route === "state" && req.method === "GET") {
      return json(await state());
    }

    if (route === "settings" && req.method === "PUT") {
      const body = await req.json();
      if (parseHHMM(body.sendTime) === null) return err("Az időpont formátuma ÓÓ:PP legyen (pl. 07:00).");
      const settings: Settings = {
        recipients: cleanRecipients(body.recipients),
        sendTime: body.sendTime,
        enabled: Boolean(body.enabled),
      };
      const prev = await getSettings();
      await saveSettings(settings);
      let warning: string | null = null;
      if (prev.recipients.join(",") !== settings.recipients.join(",")) warning = await syncMailTo(settings);
      return json({ ok: true, warning, state: await state() });
    }

    if (route === "github-token" && req.method === "PUT") {
      const { token } = await req.json();
      if (!token || typeof token !== "string" || token.length < 20) return err("Érvénytelen GitHub token.");
      await setGithubToken(token.trim());
      const gh = await ghConfig();
      try {
        await listSecretNames(gh!);
      } catch (e) {
        return err(`A token elmentve, de a GitHub elutasította: ${(e as Error).message}`);
      }
      const warning = await syncMailTo(await getSettings());
      return json({ ok: true, warning, state: await state() });
    }

    if (route === "secret" && req.method === "PUT") {
      const { name, value } = await req.json();
      if (!WRITABLE_SECRETS.includes(name)) return err("Ez a kulcs nem állítható be innen.");
      if (!value || typeof value !== "string") return err("Üres érték.");
      const gh = await ghConfig();
      if (!gh) return err("Előbb add meg a GitHub tokent.");
      await putSecret(gh, name, value.trim());
      return json({ ok: true, state: await state() });
    }

    if (route === "sync" && req.method === "POST") {
      const { mode } = await req.json();
      if (!["send", "preview", "test"].includes(mode)) return err("Ismeretlen mód.");
      const gh = await ghConfig();
      if (!gh) return err("Előbb add meg a GitHub tokent.");
      const run = await getRunState();
      try {
        await dispatch(gh, mode as Mode);
        run.lastTrigger = { at: new Date().toISOString(), mode, by: "admin", ok: true };
      } catch (e) {
        run.lastTrigger = { at: new Date().toISOString(), mode, by: "admin", ok: false, error: (e as Error).message };
        await saveRunState(run);
        throw e;
      }
      await saveRunState(run);
      return json({ ok: true, state: await state() });
    }

    return err("Nem található.", 404);
  } catch (e) {
    console.error(e);
    return err((e as Error).message, 500);
  }
};

export const config: Config = { path: "/api/*" };
