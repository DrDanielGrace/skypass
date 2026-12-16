import { describe, it, expect } from "vitest";
import { azimuthToCompass } from "../src/lib/compass";

describe("azimuthToCompass", () => {
  it("maps cardinal directions", () => {
    expect(azimuthToCompass(0)).toBe("N");
    expect(azimuthToCompass(90)).toBe("E");
    expect(azimuthToCompass(180)).toBe("S");
    expect(azimuthToCompass(270)).toBe("W");
  });

  it("maps intercardinal and half-winds", () => {
    expect(azimuthToCompass(45)).toBe("NE");
    expect(azimuthToCompass(135)).toBe("SE");
    expect(azimuthToCompass(22.5)).toBe("NNE");
    expect(azimuthToCompass(247.5)).toBe("WSW");
    expect(azimuthToCompass(337.5)).toBe("NNW");
  });

  it("wraps and normalizes", () => {
    expect(azimuthToCompass(359.9)).toBe("N");
    expect(azimuthToCompass(360)).toBe("N");
    expect(azimuthToCompass(-90)).toBe("W");
    expect(azimuthToCompass(720)).toBe("N");
  });

  it("supports 8-point compass", () => {
    expect(azimuthToCompass(45, 8)).toBe("NE");
    expect(azimuthToCompass(270, 8)).toBe("W");
  });

  it("rejects invalid point counts", () => {
    expect(() => azimuthToCompass(90, 12)).toThrow();
  });
});
