/** Compass direction conversion — port of skypass/compass.py. */

const COMPASS_16 = [
  "N", "NNE", "NE", "ENE",
  "E", "ESE", "SE", "SSE",
  "S", "SSW", "SW", "WSW",
  "W", "WNW", "NW", "NNW",
];

const COMPASS_8 = ["N", "NE", "E", "SE", "S", "SW", "W", "NW"];

export function azimuthToCompass(azimuthDeg: number, points = 16): string {
  const directions = points === 8 ? COMPASS_8 : points === 16 ? COMPASS_16 : null;
  if (!directions) throw new Error(`points must be 8 or 16, got ${points}`);
  const step = 360.0 / directions.length;
  const normalized = ((azimuthDeg % 360) + 360) % 360;
  const index = Math.round(normalized / step) % directions.length;
  return directions[index];
}
