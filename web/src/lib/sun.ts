/**
 * Analytical solar position and illumination — exact port of skypass/sun.py
 * plus Skyfield's `is_sunlit` line/sphere geometry. No ephemeris downloads.
 */

import { eciToEcf, ecfToLookAngles, geodeticToEcf, ecfToEci, gstime } from "./satellite";

export const AU_KM = 149597870.7;
const AU_M = 149597870700.0;
const ERAD_M = 6378136.6; // Skyfield ERAD
const TT_MINUS_UTC_S = 69.184; // TT - UTC (TAI 37 leaps + 32.184)

/** Julian date (TT) for a JS Date, matching Skyfield's t.tt. */
export function julianDateTT(date: Date): number {
  const jdUtc = date.getTime() / 86400000 + 2440587.5;
  return jdUtc + TT_MINUS_UTC_S / 86400;
}

const rad = (d: number) => (d * Math.PI) / 180;

/**
 * Sun's position vector in GCRS equatorial coordinates (AU).
 * USNO / Astronomical Almanac algorithm — port of sun_gcrs_position_au().
 */
export function sunGcrsAu(date: Date): [number, number, number] {
  const jd = julianDateTT(date);
  const T = (jd - 2451545.0) / 36525.0;

  const L0 = 280.46646 + 36000.76983 * T + 0.0003032 * T * T;
  const M = 357.52911 + 35999.05029 * T - 0.0001537 * T * T;
  const Mrad = rad(((M % 360) + 360) % 360);

  const C =
    (1.914602 - 0.004817 * T - 0.000014 * T * T) * Math.sin(Mrad) +
    (0.019993 - 0.000101 * T) * Math.sin(2 * Mrad) +
    0.000289 * Math.sin(3 * Mrad);

  const trueLong = rad((((L0 + C) % 360) + 360) % 360);
  const eps = rad(23.439291 - 0.0130042 * T);
  const R = 1.00014 - 0.01671 * Math.cos(Mrad) - 0.00014 * Math.cos(2 * Mrad);

  return [
    R * Math.cos(trueLong),
    R * Math.sin(trueLong) * Math.cos(eps),
    R * Math.sin(trueLong) * Math.sin(eps),
  ];
}

/**
 * Topocentric Sun altitude in degrees for an observer at (latDeg, lonDeg).
 * Port of sun_altitude_at_observer(): geometric altaz, no refraction.
 */
export function sunAltitudeDeg(date: Date, latDeg: number, lonDeg: number): number {
  const [x, y, z] = sunGcrsAu(date);
  const sunEciKm = { x: x * AU_KM, y: y * AU_KM, z: z * AU_KM };
  const gmst = gstime(date);
  const observerGd = {
    longitude: rad(lonDeg),
    latitude: rad(latDeg),
    height: 0,
  };
  const sunEcf = eciToEcf(sunEciKm, gmst);
  const look = ecfToLookAngles(observerGd, sunEcf);
  return (look.elevation * 180) / Math.PI;
}

/**
 * Earth-shadow illumination test — port of Skyfield's is_sunlit():
 * cast a ray from the satellite toward the Sun; eclipsed iff the ray
 * intersects the Earth sphere (ERAD) ahead of the satellite.
 */
export function isSatelliteSunlit(
  satEciKm: { x: number; y: number; z: number },
  date: Date
): boolean {
  const [sx, sy, sz] = sunGcrsAu(date);
  // Geocentric meters
  const px = satEciKm.x * 1000, py = satEciKm.y * 1000, pz = satEciKm.z * 1000;
  const ux = sx * AU_M, uy = sy * AU_M, uz = sz * AU_M;

  // earth_m = vector from satellite to Earth's center = -p
  const ex = -px, ey = -py, ez = -pz;
  // endpoint = vector from satellite to Sun center = sun_m + earth_m
  const dx = ux + ex, dy = uy + ey, dz = uz + ez;
  const dlen = Math.hypot(dx, dy, dz);
  const nx = dx / dlen, ny = dy / dlen, nz = dz / dlen;

  // intersect_line_and_sphere(endpoint, earth_m, ERAD)
  const minusB = 2 * (nx * ex + ny * ey + nz * ez);
  const c = ex * ex + ey * ey + ez * ez - ERAD_M * ERAD_M;
  const disc = minusB * minusB - 4 * c;
  if (disc < 0) return true; // no intersection -> lit
  const far = (minusB + Math.sqrt(disc)) / 2;
  return far <= 0;
}

/** Observer geocentric ECI position (km) — helper for tests. */
export function observerEciKm(latDeg: number, lonDeg: number, date: Date) {
  const gmst = gstime(date);
  const ecf = geodeticToEcf({
    longitude: rad(lonDeg),
    latitude: rad(latDeg),
    height: 0,
  });
  return ecfToEci(ecf, gmst);
}
