/**
 * TLE provider — bundled fresh fallback TLEs so the app works 100% offline
 * on first open, plus background CelesTrak refresh cached in localStorage.
 */

export interface TLE {
  name: string;
  line1: string;
  line2: string;
}

export interface TLEStatus {
  tle: TLE;
  source: "bundled" | "cache" | "network";
  fetchedAt: number; // epoch ms
}

export const TLE_TTL_MS = 24 * 3600 * 1000;

/** Fresh bundled TLEs fetched from CelesTrak (epoch ~2026 day 350). */
export const BUNDLED_TLES: Record<number, TLE> = {
  25544: {
    name: "ISS (ZARYA)",
    line1: "1 25544U 98067A   26350.35357959  .00004895  00000+0  94037-4 0  9994",
    line2: "2 25544  51.6313 118.5015 0007032 134.3916 225.7650 15.49892512599995",
  },
  48274: {
    name: "CSS (TIANHE)",
    line1: "1 48274U 21035A   26350.31559222  .00014234  00000+0  17973-3 0  9994",
    line2: "2 48274  41.4700 295.1249 0005736  46.6131 313.5184 15.59263708321611",
  },
  20580: {
    name: "HST",
    line1: "1 20580U 90037B   26350.12422649  .00004539  00000+0  13262-3 0  9997",
    line2: "2 20580  28.4731 275.3480 0002156  14.4779 345.5879 15.32638217816494",
  },
  33591: {
    name: "NOAA 19",
    line1: "1 33591U 09005A   26350.46674071  .00000005  00000+0  26468-4 0  9990",
    line2: "2 33591  98.9339  61.2906 0013031 231.7685 128.2314 14.13498457920231",
  },
  43013: {
    name: "NOAA 20",
    line1: "1 43013U 17073A   26350.41792867  .00000043  00000+0  41317-4 0  9995",
    line2: "2 43013  98.7391 288.2497 0001894  92.8670 267.2723 14.19555068470323",
  },
};

const CACHE_PREFIX = "skypass_tle_";

function readCache(noradId: number): { tle: TLE; fetchedAt: number } | null {
  try {
    const raw = localStorage.getItem(CACHE_PREFIX + noradId);
    if (!raw) return null;
    const parsed = JSON.parse(raw);
    if (parsed?.line1 && parsed?.line2 && parsed?.fetchedAt) {
      return {
        tle: { name: parsed.name || `NORAD ${noradId}`, line1: parsed.line1, line2: parsed.line2 },
        fetchedAt: parsed.fetchedAt,
      };
    }
  } catch {
    /* corrupted cache -> ignore */
  }
  return null;
}

function writeCache(noradId: number, tle: TLE): number {
  const fetchedAt = Date.now();
  try {
    localStorage.setItem(
      CACHE_PREFIX + noradId,
      JSON.stringify({ ...tle, fetchedAt })
    );
  } catch {
    /* storage full/blocked -> non-fatal */
  }
  return fetchedAt;
}

export function parseTleText(text: string, noradId: number): TLE | null {
  const lines = text.trim().split(/\r?\n/).map((l) => l.trim()).filter(Boolean);
  let name = `NORAD ${noradId}`;
  let l1: string | undefined, l2: string | undefined;
  if (lines.length >= 3 && lines[1].startsWith("1 ")) {
    [name, l1, l2] = [lines[0], lines[1], lines[2]];
  } else if (lines.length >= 2 && lines[0].startsWith("1 ")) {
    [l1, l2] = [lines[0], lines[1]];
  }
  if (!l1 || !l2 || !l2.startsWith("2 ")) return null;
  return { name, line1: l1, line2: l2 };
}

/**
 * Resolve a TLE for the given NORAD ID.
 * Order: fresh localStorage cache -> network refresh -> stale cache -> bundled.
 * Never throws; always returns a usable TLE for the 5 bundled satellites.
 */
export async function getTLE(
  noradId: number,
  url: string,
  forceRefresh = false
): Promise<TLEStatus> {
  const cached = readCache(noradId);
  const fresh = cached && Date.now() - cached.fetchedAt < TLE_TTL_MS;

  if (!forceRefresh && fresh && cached) {
    return { tle: cached.tle, source: "cache", fetchedAt: cached.fetchedAt };
  }

  if (typeof navigator === "undefined" || navigator.onLine !== false) {
    try {
      const resp = await fetch(url, { signal: AbortSignal.timeout(8000) });
      if (resp.ok) {
        const parsed = parseTleText(await resp.text(), noradId);
        if (parsed) {
          const fetchedAt = writeCache(noradId, parsed);
          return { tle: parsed, source: "network", fetchedAt };
        }
      }
    } catch {
      /* offline / blocked -> fall through */
    }
  }

  if (cached) {
    return { tle: cached.tle, source: "cache", fetchedAt: cached.fetchedAt };
  }
  const bundled = BUNDLED_TLES[noradId];
  if (bundled) return { tle: bundled, source: "bundled", fetchedAt: 0 };
  throw new Error(`No TLE available for NORAD ${noradId} (offline, no cache)`);
}

/** Refresh all given satellites' TLEs in the background. */
export async function refreshTles(
  specs: Array<{ noradId: number; url: string }>
): Promise<Map<number, TLEStatus>> {
  const out = new Map<number, TLEStatus>();
  await Promise.all(
    specs.map(async (s) => {
      try {
        out.set(s.noradId, await getTLE(s.noradId, s.url, true));
      } catch {
        /* keep bundled fallback */
      }
    })
  );
  return out;
}

export function tleAgeLabel(fetchedAt: number, source: string): string {
  if (source === "bundled") return "Bundled TLE";
  if (!fetchedAt) return "Unknown age";
  const hrs = Math.round((Date.now() - fetchedAt) / 3600000);
  if (hrs < 1) return "TLE <1h old";
  if (hrs < 48) return `TLE ${hrs}h old`;
  return `TLE ${Math.round(hrs / 24)}d old`;
}
