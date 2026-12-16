/** Curated multi-satellite catalog — matches skypass/catalog.py. */

export interface SatelliteSpec {
  key: string;
  noradId: number;
  name: string;
  description: string;
  url: string;
}

function celestrakUrl(noradId: number): string {
  return `https://celestrak.org/NORAD/elements/gp.php?CATNR=${noradId}&FORMAT=tle`;
}

const DEFS: Array<[string, number, string, string]> = [
  ["iss", 25544, "ISS (ZARYA)",
   "International Space Station — brightest object in the night sky."],
  ["tiangong", 48274, "CSS (TIANHE)",
   "Chinese Space Station core module."],
  ["hubble", 20580, "HST",
   "Hubble Space Telescope."],
  ["noaa19", 33591, "NOAA 19",
   "NOAA polar weather satellite."],
  ["noaa20", 43013, "NOAA 20",
   "NOAA-20 (JPSS-1) polar weather satellite."],
];

export const SATELLITES: SatelliteSpec[] = DEFS.map(([key, noradId, name, description]) => ({
  key, noradId, name, description, url: celestrakUrl(noradId),
}));

export function listSatellites(): SatelliteSpec[] {
  return SATELLITES.slice();
}

export function resolveSatellite(query: string): SatelliteSpec {
  const q = query.trim().toLowerCase();
  if (!q) throw new Error("Empty satellite query");
  const byKey = SATELLITES.find((s) => s.key === q);
  if (byKey) return byKey;
  const byPrefix = SATELLITES.find(
    (s) => s.key.startsWith(q) || s.name.toLowerCase().startsWith(q)
  );
  if (byPrefix) return byPrefix;
  const bySub = SATELLITES.find(
    (s) => s.key.includes(q) || s.name.toLowerCase().includes(q)
  );
  if (bySub) return bySub;
  if (/^\d+$/.test(q)) {
    const noradId = parseInt(q, 10);
    const known = SATELLITES.find((s) => s.noradId === noradId);
    if (known) return known;
    return {
      key: `norad-${noradId}`,
      noradId,
      name: `NORAD ${noradId}`,
      description: "Satellite resolved by NORAD catalog number.",
      url: celestrakUrl(noradId),
    };
  }
  throw new Error(`Unknown satellite "${query}"`);
}
