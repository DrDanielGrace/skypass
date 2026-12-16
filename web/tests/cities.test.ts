import { describe, it, expect } from "vitest";
import { CITIES, listCities, resolveCity } from "../src/lib/cities";

describe("cities gazetteer", () => {
  it("has at least 120 cities", () => {
    expect(CITIES.length).toBeGreaterThanOrEqual(120);
  });

  it("resolves Lagos with WAT timezone", () => {
    const lagos = resolveCity("lagos");
    expect(lagos.country).toBe("Nigeria");
    expect(lagos.tz).toBe("Africa/Lagos");
    expect(lagos.lat).toBeCloseTo(6.5244, 3);
    expect(lagos.lon).toBeCloseTo(3.3792, 3);
  });

  it("resolves by prefix and substring", () => {
    expect(resolveCity("Nair").name).toBe("Nairobi");
    expect(resolveCity("johannes").name).toBe("Johannesburg");
  });

  it("covers Nigeria deeply", () => {
    const ng = listCities("nigeria");
    const names = new Set(ng.map((c) => c.name));
    for (const n of ["Lagos", "Abuja", "Kano", "Ibadan", "Enugu", "Benin City", "Kaduna", "Jos", "Calabar", "Port Harcourt"]) {
      expect(names.has(n)).toBe(true);
    }
  });

  it("filters by region", () => {
    const africa = listCities("africa");
    expect(africa.some((c) => c.name === "Lagos")).toBe(true);
    expect(africa.some((c) => c.name === "London")).toBe(false);
  });

  it("throws on unknown city", () => {
    expect(() => resolveCity("zzzznotacity")).toThrow();
  });
});
