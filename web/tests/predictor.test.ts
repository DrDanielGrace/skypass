import { describe, it, expect } from "vitest";
import { PassPredictor, formatCoordinates } from "../src/lib/predictor";
import fixture from "./fixtures/python_passes_lagos.json";

const MS_TOLERANCE = 90_000; // rise/set agreement budget vs Skyfield (s)
const ALT_TOLERANCE = 2.0;   // degrees
const AZ_TOLERANCE = 8.0;    // degrees

function parseUtc(s: string): number {
  return new Date(s).getTime();
}

describe("PassPredictor parity with Python skypass (Lagos, ISS, 7d)", () => {
  const predictor = new PassPredictor(fixture.line1, fixture.line2, "ISS (ZARYA)");
  const jsPasses = predictor.computePasses({
    lat: fixture.lat,
    lon: fixture.lon,
    days: fixture.days,
    startTime: new Date(fixture.start),
    minAltitude: fixture.min_altitude,
    filterVisibleOnly: false,
  });

  it("finds a comparable number of overhead passes", () => {
    expect(jsPasses.length).toBeGreaterThanOrEqual(fixture.passes.length - 2);
    expect(jsPasses.length).toBeLessThanOrEqual(fixture.passes.length + 2);
  });

  it("each Python pass has a matching JS pass within tolerance", () => {
    for (const py of fixture.passes) {
      const match = jsPasses.find(
        (jp) => Math.abs(jp.culminateTime.getTime() - parseUtc(py.culminate)) < MS_TOLERANCE
      );
      expect(match, `no JS pass near ${py.culminate}`).toBeDefined();
      if (!match) continue;
      expect(Math.abs(match.riseTime.getTime() - parseUtc(py.rise))).toBeLessThan(MS_TOLERANCE);
      expect(Math.abs(match.setTime.getTime() - parseUtc(py.set))).toBeLessThan(MS_TOLERANCE);
      expect(Math.abs(match.maxAltitude - py.max_altitude)).toBeLessThan(ALT_TOLERANCE);
      expect(Math.abs(match.riseAzimuth - py.rise_azimuth)).toBeLessThan(AZ_TOLERANCE);
      expect(match.riseCompass).toBe(py.rise_compass);
      expect(match.setCompass).toBe(py.set_compass);
      expect(match.isSunlit).toBe(py.is_sunlit);
      expect(match.isVisible).toBe(py.is_visible);
    }
  });

  it("produces well-formed records", () => {
    for (const p of jsPasses) {
      expect(p.maxAltitude).toBeGreaterThanOrEqual(fixture.min_altitude);
      expect(p.durationSeconds).toBeGreaterThan(0);
      expect(["Excellent", "Good", "Fair"]).toContain(p.quality);
      expect(p.satelliteName).toBe("ISS (ZARYA)");
    }
  });

  it("visibility filter drops non-visible passes", () => {
    const visible = predictor.computePasses({
      lat: fixture.lat,
      lon: fixture.lon,
      days: fixture.days,
      startTime: new Date(fixture.start),
      filterVisibleOnly: true,
    });
    for (const p of visible) {
      expect(p.isVisible).toBe(true);
      expect(p.sunAltitudeCulmination).toBeLessThanOrEqual(-6);
      expect(p.isSunlit).toBe(true);
    }
  });
});

describe("formatCoordinates", () => {
  it("formats N/E hemispheres", () => {
    expect(formatCoordinates(6.5244, 3.3792)).toBe("6.5244°N, 3.3792°E");
  });
  it("formats S latitude correctly", () => {
    expect(formatCoordinates(-26.2041, 28.0473)).toBe("26.2041°S, 28.0473°E");
  });
  it("formats W longitude correctly", () => {
    expect(formatCoordinates(40.7128, -74.006)).toBe("40.7128°N, 74.0060°W");
  });
});
