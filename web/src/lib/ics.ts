/** RFC 5545 iCalendar (.ics) export — port of skypass/calendar.py. */

import type { PassRecord } from "./predictor";

function escapeIcs(text: string): string {
  return text
    .replace(/\\/g, "\\\\")
    .replace(/;/g, "\\;")
    .replace(/,/g, "\\,")
    .replace(/\n/g, "\\n");
}

function fmtDt(d: Date): string {
  return d
    .toISOString()
    .replace(/[-:]/g, "")
    .replace(/\.\d{3}/, "");
}

function foldLine(line: string, limit = 75): string[] {
  const out = [line.slice(0, limit)];
  let rest = line.slice(limit);
  while (rest) {
    out.push(" " + rest.slice(0, limit - 1));
    rest = rest.slice(limit - 1);
  }
  return out;
}

function fmtDuration(sec: number): string {
  const s = Math.round(sec);
  return `${Math.floor(s / 60)}m ${String(s % 60).padStart(2, "0")}s`;
}

async function sha256Hex(text: string): Promise<string> {
  if (typeof crypto !== "undefined" && crypto.subtle) {
    const buf = await crypto.subtle.digest(
      "SHA-256",
      new TextEncoder().encode(text)
    );
    return Array.from(new Uint8Array(buf))
      .map((b) => b.toString(16).padStart(2, "0"))
      .join("");
  }
  // FNV-1a fallback for non-secure contexts
  let h = 0x811c9dc5;
  for (let i = 0; i < text.length; i++) {
    h ^= text.charCodeAt(i);
    h = Math.imul(h, 0x01000193) >>> 0;
  }
  return h.toString(16).padStart(8, "0") + h.toString(16).padStart(8, "0");
}

export async function exportPassesIcs(
  passes: PassRecord[],
  observerLabel: string,
  tzName: string,
  reminderMinutes = 10
): Promise<string> {
  const lines: string[] = [
    "BEGIN:VCALENDAR",
    "VERSION:2.0",
    "PRODID:-//SkyPass//Satellite Passes//EN",
    "CALSCALE:GREGORIAN",
    "METHOD:PUBLISH",
  ];

  for (const p of passes) {
    const uidSrc = `skypass:${p.satelliteName}:${fmtDt(p.riseTime)}:${observerLabel}`;
    const uid = (await sha256Hex(uidSrc)).slice(0, 24) + "@skypass";
    const summary = `${p.satelliteName} Visible Pass (Max ${Math.round(p.maxAltitude)} deg)`;
    const description =
      `Visible pass over ${escapeIcs(observerLabel)} (${tzName}). ` +
      `Rise ${escapeIcs(p.riseCompass)} (${Math.round(p.riseAzimuth)} deg), ` +
      `peak ${escapeIcs(p.culminateCompass)} at ${Math.round(p.maxAltitude)} deg, ` +
      `set ${escapeIcs(p.setCompass)} (${Math.round(p.setAzimuth)} deg). ` +
      `Duration ${fmtDuration(p.durationSeconds)}. Quality: ${p.quality}.`;
    lines.push(
      "BEGIN:VEVENT",
      `UID:${uid}`,
      `DTSTAMP:${fmtDt(p.riseTime)}`,
      `DTSTART:${fmtDt(p.riseTime)}`,
      `DTEND:${fmtDt(p.setTime)}`,
      `SUMMARY:${escapeIcs(summary)}`,
      `DESCRIPTION:${description}`,
      `LOCATION:${escapeIcs(observerLabel)}`,
      "BEGIN:VALARM",
      `TRIGGER:-PT${Math.round(reminderMinutes)}M`,
      "ACTION:DISPLAY",
      `DESCRIPTION:${escapeIcs(summary)}`,
      "END:VALARM",
      "END:VEVENT"
    );
  }

  lines.push("END:VCALENDAR");
  const folded = lines.flatMap((l) => foldLine(l));
  return folded.join("\r\n") + "\r\n";
}

/** Trigger a client-side .ics file download. */
export function downloadIcs(icsText: string, filename = "skypass-passes.ics") {
  const blob = new Blob([icsText], { type: "text/calendar" });
  const url = URL.createObjectURL(blob);
  const a = document.createElement("a");
  a.href = url;
  a.download = filename;
  a.click();
  URL.revokeObjectURL(url);
}
