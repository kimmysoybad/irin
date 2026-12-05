// Date and time formatting.
//
// Date-only strings (YYYY-MM-DD: brief dates, due dates) are calendar dates in the user's
// configured time zone. They are formatted with timeZone "UTC" so they never shift by a day
// in the browser. Timestamps (created_at) are shown in the configured time zone.

const DATE_LOCALE = "en-GB"; // "Saturday, 5 December", "Fri 11 Dec" (DESIGN.md section 11)

function utcDate(ymd) {
  if (!ymd || !/^\d{4}-\d{2}-\d{2}$/.test(ymd)) return null;
  const d = new Date(`${ymd}T00:00:00Z`);
  return Number.isNaN(d.getTime()) ? null : d;
}

function safeTz(tz) {
  if (!tz) return undefined;
  try {
    new Intl.DateTimeFormat("en", { timeZone: tz });
    return tz;
  } catch {
    return undefined;
  }
}

export function formatDateline(ymd) {
  const d = utcDate(ymd);
  if (!d) return ymd || "";
  const weekday = new Intl.DateTimeFormat(DATE_LOCALE, { weekday: "long", timeZone: "UTC" }).format(d);
  const dayMonth = new Intl.DateTimeFormat(DATE_LOCALE, { day: "numeric", month: "long", timeZone: "UTC" }).format(d);
  return `${weekday}, ${dayMonth}`;
}

export function addDays(ymd, days) {
  const d = utcDate(ymd);
  if (!d) return null;
  d.setUTCDate(d.getUTCDate() + days);
  return d.toISOString().slice(0, 10);
}

/** "Today", "Tomorrow", "Fri 11 Dec", or "11 Dec 2027" when the year differs. */
export function formatDue(due, today) {
  const d = utcDate(due);
  if (!d) return due || "";
  if (today && due === today) return "Today";
  if (today && due === addDays(today, 1)) return "Tomorrow";
  const sameYear = today ? due.slice(0, 4) === today.slice(0, 4) : true;
  if (sameYear) {
    return new Intl.DateTimeFormat(DATE_LOCALE, { weekday: "short", day: "numeric", month: "short", timeZone: "UTC" }).format(d);
  }
  return new Intl.DateTimeFormat(DATE_LOCALE, { day: "numeric", month: "short", year: "numeric", timeZone: "UTC" }).format(d);
}

/** "2 Dec" (short, no weekday). */
export function formatShortDate(ymd) {
  const d = utcDate(ymd);
  if (!d) return ymd || "";
  return new Intl.DateTimeFormat(DATE_LOCALE, { day: "numeric", month: "short", timeZone: "UTC" }).format(d);
}

/** A timestamp's time of day in the configured zone, in the browser's locale ("07:00"). */
export function formatTime(iso, tz) {
  if (!iso) return "";
  const d = new Date(iso);
  if (Number.isNaN(d.getTime())) return "";
  return new Intl.DateTimeFormat(undefined, { hour: "2-digit", minute: "2-digit", timeZone: safeTz(tz) }).format(d);
}

/** Calendar date (YYYY-MM-DD) of a timestamp in the configured zone. */
export function dateInZone(iso, tz) {
  const d = new Date(iso);
  if (Number.isNaN(d.getTime())) return "";
  const parts = new Intl.DateTimeFormat("en-CA", { year: "numeric", month: "2-digit", day: "2-digit", timeZone: safeTz(tz) }).formatToParts(d);
  const get = (t) => parts.find((p) => p.type === t)?.value;
  return `${get("year")}-${get("month")}-${get("day")}`;
}

/** "Mon 4 Dec, 09:14" for a timestamp that is not today. */
export function formatStamp(iso, tz, today) {
  if (!iso) return "";
  const day = dateInZone(iso, tz);
  const time = formatTime(iso, tz);
  if (!today || day === today) return time;
  return `${formatDue(day, today)}, ${time}`;
}

/** The date a task was done, in the configured zone: "4 Dec", or "4 Dec 2025" in another year. */
export function formatDoneDate(iso, tz, today) {
  const day = dateInZone(iso, tz);
  if (!utcDate(day)) return "";
  if (today && day.slice(0, 4) !== today.slice(0, 4)) {
    return new Intl.DateTimeFormat(DATE_LOCALE, { day: "numeric", month: "short", year: "numeric", timeZone: "UTC" }).format(utcDate(day));
  }
  return formatShortDate(day);
}

/** "UTC+1", "UTC-3:30", "UTC" for a zone right now. Returns "" when the browser lacks the zone. */
export function tzOffset(tz) {
  try {
    const parts = new Intl.DateTimeFormat("en-US", { timeZone: tz, timeZoneName: "shortOffset" }).formatToParts(new Date());
    const name = parts.find((p) => p.type === "timeZoneName")?.value || "";
    const off = name.replace(/^GMT/, "UTC");
    return off === "UTC+0" || off === "UTC-0" || !off ? "UTC" : off;
  } catch {
    return "";
  }
}

export function tzLabel(tz) {
  const off = tzOffset(tz);
  return off ? `${tz} (${off})` : tz;
}

/** First letter capitalized, full stop added: how TaskError messages are shown (DESIGN.md section 11). */
export function sentence(text) {
  const t = String(text || "").trim();
  if (!t) return "";
  const s = t.charAt(0).toUpperCase() + t.slice(1);
  return /[.!?]$/.test(s) ? s : `${s}.`;
}

export function plural(n, one, many) {
  return `${n} ${n === 1 ? one : many}`;
}
