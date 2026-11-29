// Időzítési logika – Europe/Budapest helyi idő szerint, nyári/téli időszámítással együtt.

export const TZ = "Europe/Budapest";
export const CATCH_UP_MINUTES = 120; // ha az ütemező késik/kimarad, ennyi ideig pótolja a küldést

export function localParts(now: Date, tz = TZ): { date: string; minutes: number; hhmm: string } {
  const parts = Object.fromEntries(
    new Intl.DateTimeFormat("en-CA", {
      timeZone: tz, year: "numeric", month: "2-digit", day: "2-digit",
      hour: "2-digit", minute: "2-digit", hourCycle: "h23",
    }).formatToParts(now).map((p) => [p.type, p.value]),
  );
  const minutes = Number(parts.hour) * 60 + Number(parts.minute);
  return { date: `${parts.year}-${parts.month}-${parts.day}`, minutes, hhmm: `${parts.hour}:${parts.minute}` };
}

export function parseHHMM(s: string): number | null {
  const m = /^([01]\d|2[0-3]):([0-5]\d)$/.exec(s ?? "");
  return m ? Number(m[1]) * 60 + Number(m[2]) : null;
}

/** Esedékes-e ma a küldés: elérte az időpontot, még az utolérési ablakon belül, és ma még nem ment. */
export function isDue(now: Date, sendTime: string, lastScheduledDate: string | null, enabled = true): boolean {
  if (!enabled) return false;
  const target = parseHHMM(sendTime);
  if (target === null) return false;
  const { date, minutes } = localParts(now);
  if (lastScheduledDate === date) return false;
  return minutes >= target && minutes < target + CATCH_UP_MINUTES;
}

/** A következő tervezett küldés helyi dátuma és ideje (kijelzéshez). */
export function nextRunLabel(now: Date, sendTime: string, lastScheduledDate: string | null): string {
  const target = parseHHMM(sendTime);
  if (target === null) return "–";
  const { date, minutes } = localParts(now);
  const today = lastScheduledDate !== date && minutes < target + CATCH_UP_MINUTES;
  if (today) return `ma ${sendTime}`;
  return `holnap ${sendTime}`;
}
