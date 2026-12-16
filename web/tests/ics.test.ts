import { describe, it, expect } from "vitest";
import { exportPassesIcs } from "../src/lib/ics";
import type { PassRecord } from "../src/lib/predictor";

const sample: PassRecord = {
  satelliteName: "ISS (ZARYA)",
  riseTime: new Date("2026-12-20T04:30:00Z"),
  culminateTime: new Date("2026-12-20T04:33:00Z"),
  setTime: new Date("2026-12-20T04:36:00Z"),
  riseAzimuth: 290,
  riseCompass: "WNW",
  maxAltitude: 62,
  culminateAzimuth: 210,
  culminateCompass: "SW",
  setAzimuth: 120,
  setCompass: "SE",
  durationSeconds: 360,
  sunAltitudeCulmination: -15,
  isSunlit: true,
  isVisible: true,
  quality: "Excellent",
};

describe("exportPassesIcs", () => {
  it("emits a valid VCALENDAR envelope", async () => {
    const ics = await exportPassesIcs([sample], "Lagos, Nigeria", "Africa/Lagos");
    expect(ics).toContain("BEGIN:VCALENDAR");
    expect(ics).toContain("VERSION:2.0");
    expect(ics).toContain("END:VCALENDAR");
    expect(ics).toContain("\r\n");
  });

  it("emits a well-formed VEVENT with VALARM", async () => {
    const ics = await exportPassesIcs([sample], "Lagos, Nigeria", "Africa/Lagos");
    expect(ics).toContain("BEGIN:VEVENT");
    expect(ics).toContain("DTSTART:20261220T043000Z");
    expect(ics).toContain("DTEND:20261220T043600Z");
    expect(ics).toContain("SUMMARY:ISS (ZARYA) Visible Pass (Max 62 deg)");
    expect(ics).toContain("BEGIN:VALARM");
    expect(ics).toContain("TRIGGER:-PT10M");
    expect(ics).toMatch(/UID:.+@skypass/);
    expect(ics).toContain("WNW");
  });

  it("produces deterministic UIDs", async () => {
    const a = await exportPassesIcs([sample], "Lagos", "Africa/Lagos");
    const b = await exportPassesIcs([sample], "Lagos", "Africa/Lagos");
    expect(a).toBe(b);
  });

  it("honors a custom reminder", async () => {
    const ics = await exportPassesIcs([sample], "Lagos", "Africa/Lagos", 30);
    expect(ics).toContain("TRIGGER:-PT30M");
  });
});
