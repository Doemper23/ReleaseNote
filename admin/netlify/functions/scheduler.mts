import type { Config } from "@netlify/functions";
import { dispatch } from "../../lib/github.mts";
import { ghConfig } from "../../lib/runtime.mts";
import { isDue, localParts } from "../../lib/schedule.mts";
import { getRunState, getSettings, saveRunState } from "../../lib/store.mts";

// 5 percenként fut (UTC cron), és Europe/Budapest helyi idő szerint dönti el, esedékes-e a küldés.
// Így a nyári/téli időszámítás váltása automatikusan helyes, és az időpont az admin felületről módosítható.
export default async () => {
  const now = new Date();
  const settings = await getSettings();
  const run = await getRunState();
  if (!isDue(now, settings.sendTime, run.lastScheduledDate, settings.enabled)) return;

  const gh = await ghConfig();
  if (!gh) {
    console.warn("Esedékes küldés, de nincs GitHub token beállítva.");
    return;
  }
  const today = localParts(now).date;
  try {
    await dispatch(gh, "send");
    run.lastScheduledDate = today;
    run.lastTrigger = { at: now.toISOString(), mode: "send", by: "ütemező", ok: true };
    console.log(`Napi küldés elindítva (${today} ${settings.sendTime}).`);
  } catch (e) {
    // lastScheduledDate nem frissül → a következő 5 perces futás újrapróbálja az utolérési ablakon belül
    run.lastTrigger = { at: now.toISOString(), mode: "send", by: "ütemező", ok: false, error: (e as Error).message };
    console.error(e);
  }
  await saveRunState(run);
};

export const config: Config = { schedule: "*/5 * * * *" };
