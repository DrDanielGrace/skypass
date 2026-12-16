/**
 * SGP4 pass predictor — port of skypass/predictor.py semantics on satellite.js.
 * Coarse 30 s scan + binary-search refinement to ~1 s accuracy.
 */

import {
  propagate,
  twoline2satrec,
  gstime,
  eciToEcf,
  ecfToLookAngles,
  radiansToDegrees,
} from "./satellite";
import { azimuthToCompass } from "./compass";
import { sunAltitudeDeg, isSatelliteSunlit } from "./sun";

export interface PassRecord {
  satelliteName: string;
  riseTime: Date;
  culminateTime: Date;
  setTime: Date;
  riseAzimuth: number;
  riseCompass: string;
  maxAltitude: number;
  culminateAzimuth: number;
  culminateCompass: string;
  setAzimuth: number;
  setCompass: string;
  durationSeconds: number;
  sunAltitudeCulmination: number;
  isSunlit: boolean;
  isVisible: boolean;
  quality: string;
}

const COARSE_STEP_MS = 30_000;

export class PassPredictor {
  readonly name: string;
  private satrec: ReturnType<typeof twoline2satrec>;

  constructor(line1: string, line2: string, name = "ISS (ZARYA)") {
    this.name = name;
    this.satrec = twoline2satrec(line1, line2);
  }

  /** Satellite topocentric altitude/azimuth (degrees) at a Date. */
  altAzAt(
    date: Date,
    observerGd: { longitude: number; latitude: number; height: number }
  ): { alt: number; az: number } {
    const pv = propagate(this.satrec, date);
    if (!pv || typeof pv.position === "boolean") return { alt: -90, az: 0 };
    const gmst = gstime(date);
    const satEcf = eciToEcf(pv.position, gmst);
    const look = ecfToLookAngles(observerGd, satEcf);
    const az = radiansToDegrees(look.azimuth);
    return { alt: radiansToDegrees(look.elevation), az: ((az % 360) + 360) % 360 };
  }

  satEciKmAt(date: Date) {
    const pv = propagate(this.satrec, date);
    if (!pv || typeof pv.position === "boolean") return { x: 0, y: 0, z: 0 };
    return pv.position;
  }

  computePasses(opts: {
    lat: number;
    lon: number;
    days?: number;
    startTime?: Date;
    minAltitude?: number;
    maxSunAltitude?: number;
    filterVisibleOnly?: boolean;
  }): PassRecord[] {
    const {
      lat,
      lon,
      days = 7,
      startTime = new Date(),
      minAltitude = 10,
      maxSunAltitude = -6,
      filterVisibleOnly = true,
    } = opts;

    const observerGd = {
      longitude: (lon * Math.PI) / 180,
      latitude: (lat * Math.PI) / 180,
      height: 0,
    };
    const t0 = startTime.getTime();
    const t1 = t0 + days * 86400_000;

    const elev = (ms: number) => this.altAzAt(new Date(ms), observerGd).alt;

    // Coarse scan for intervals above minAltitude
    const results: PassRecord[] = [];
    let inPass = elev(t0) >= minAltitude;
    let segStart = t0;
    let prevAlt = elev(t0);

    const bisect = (lo: number, hi: number, rising: boolean): number => {
      for (let i = 0; i < 40; i++) {
        const mid = (lo + hi) / 2;
        const a = elev(mid);
        if (rising ? a >= minAltitude : a < minAltitude) hi = mid;
        else lo = mid;
      }
      return hi;
    };

    const closePass = (riseMs: number, setMs: number) => {
      // Culmination: ternary search for max elevation in [rise, set]
      let lo = riseMs, hi = setMs;
      for (let i = 0; i < 60; i++) {
        const m1 = lo + (hi - lo) / 3;
        const m2 = hi - (hi - lo) / 3;
        if (elev(m1) < elev(m2)) lo = m1;
        else hi = m2;
      }
      const culmMs = (lo + hi) / 2;

      const rise = new Date(riseMs);
      const culm = new Date(culmMs);
      const set = new Date(setMs);
      const azRise = this.altAzAt(rise, observerGd).az;
      const culmLook = this.altAzAt(culm, observerGd);
      const azSet = this.altAzAt(set, observerGd).az;
      const sunAlt = sunAltitudeDeg(culm, lat, lon);
      const sunlit =
        isSatelliteSunlit(this.satEciKmAt(culm), culm) ||
        isSatelliteSunlit(this.satEciKmAt(rise), rise) ||
        isSatelliteSunlit(this.satEciKmAt(set), set);
      const isVisible =
        culmLook.alt >= minAltitude && sunAlt <= maxSunAltitude && sunlit;
      const quality =
        culmLook.alt >= 50 ? "Excellent" : culmLook.alt >= 25 ? "Good" : "Fair";

      const rec: PassRecord = {
        satelliteName: this.name,
        riseTime: rise,
        culminateTime: culm,
        setTime: set,
        riseAzimuth: azRise,
        riseCompass: azimuthToCompass(azRise),
        maxAltitude: culmLook.alt,
        culminateAzimuth: culmLook.az,
        culminateCompass: azimuthToCompass(culmLook.az),
        setAzimuth: azSet,
        setCompass: azimuthToCompass(azSet),
        durationSeconds: (setMs - riseMs) / 1000,
        sunAltitudeCulmination: sunAlt,
        isSunlit: sunlit,
        isVisible,
        quality,
      };
      if (!filterVisibleOnly || isVisible) results.push(rec);
    };

    for (let t = t0 + COARSE_STEP_MS; t <= t1; t += COARSE_STEP_MS) {
      const alt = elev(t);
      if (!inPass && prevAlt < minAltitude && alt >= minAltitude) {
        segStart = bisect(t - COARSE_STEP_MS, t, true);
        inPass = true;
      } else if (inPass && prevAlt >= minAltitude && alt < minAltitude) {
        const setMs = bisect(t - COARSE_STEP_MS, t, false);
        closePass(segStart, setMs);
        inPass = false;
      }
      prevAlt = alt;
    }
    if (inPass) closePass(segStart, t1);

    results.sort((a, b) => a.riseTime.getTime() - b.riseTime.getTime());
    return results;
  }
}

export function formatCoordinates(lat: number, lon: number): string {
  const latH = lat >= 0 ? "N" : "S";
  const lonH = lon >= 0 ? "E" : "W";
  return `${Math.abs(lat).toFixed(4)}°${latH}, ${Math.abs(lon).toFixed(4)}°${lonH}`;
}
