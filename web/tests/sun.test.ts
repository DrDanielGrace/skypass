import { describe, it, expect } from "vitest";
import { sunGcrsAu, sunAltitudeDeg, isSatelliteSunlit } from "../src/lib/sun";
import fixture from "./fixtures/python_passes_lagos.json";

const LAT = fixture.lat;
const LON = fixture.lon;

describe("sunGcrsAu (port of sun_gcrs_position_au)", () => {
  it("returns ~1 AU at solstice", () => {
    const [x, y, z] = sunGcrsAu(new Date("2026-06-21T12:00:00Z"));
    const r = Math.hypot(x, y, z);
    expect(r).toBeGreaterThan(0.98);
    expect(r).toBeLessThan(1.03);
  });
});

describe("sunAltitudeDeg vs Skyfield (golden samples)", () => {
  it.each(fixture.sun_samples.map((s) => [s.utc, s.alt] as const))(
    "sun altitude at %s matches Python within 0.5 deg",
    (utc, expectedAlt) => {
      const alt = sunAltitudeDeg(new Date(utc), LAT, LON);
      expect(Math.abs(alt - expectedAlt)).toBeLessThan(0.5);
    }
  );

  it("equinox noon at (0,0) is near zenith", () => {
    const alt = sunAltitudeDeg(new Date("2026-03-20T12:00:00Z"), 0, 0);
    expect(alt).toBeGreaterThan(80);
    expect(alt).toBeLessThanOrEqual(90.01);
  });
});

describe("isSatelliteSunlit (Earth shadow test)", () => {
  it("satellite above terminator on day side is lit", () => {
    // Noon UTC 2026-12-17: Sun roughly over 12h lon ~ 180-... compute a point
    // directly "under" the sun: high altitude geocentric point toward sun.
    const date = new Date("2026-12-17T12:00:00Z");
    const [sx, sy, sz] = sunGcrsAu(date);
    // satellite at 7000 km in sun direction -> definitely day side
    const r = 7000;
    const s = { x: (sx * r), y: sy * r, z: sz * r };
    const norm = Math.hypot(sx, sy, sz);
    const sat = { x: (sx / norm) * r, y: (sy / norm) * r, z: (sz / norm) * r };
    expect(isSatelliteSunlit(sat, date)).toBe(true);
  });

  it("satellite on the anti-sun axis at LEO altitude is eclipsed", () => {
    const date = new Date("2026-12-17T12:00:00Z");
    const [sx, sy, sz] = sunGcrsAu(date);
    const norm = Math.hypot(sx, sy, sz);
    // 6800 km anti-sunward -> inside Earth's umbral shadow cylinder
    const sat = { x: -(sx / norm) * 6800, y: -(sy / norm) * 6800, z: -(sz / norm) * 6800 };
    expect(isSatelliteSunlit(sat, date)).toBe(false);
  });

  it("satellite high above the ecliptic pole is lit", () => {
    const date = new Date("2026-12-17T12:00:00Z");
    expect(isSatelliteSunlit({ x: 0, y: 0, z: 42000 }, date)).toBe(true);
  });
});
