/** Optional Open-Meteo cloud-cover lookup — graceful offline fallback. */

const OPEN_METEO = "https://api.open-meteo.com/v1/forecast";

export async function fetchCloudCover(
  lat: number,
  lon: number,
  timestampsUtc: Date[],
  timeoutMs = 5000
): Promise<Map<number, number | null>> {
  const out = new Map<number, number | null>();
  if (!timestampsUtc.length) return out;

  try {
    const params = new URLSearchParams({
      latitude: lat.toFixed(4),
      longitude: lon.toFixed(4),
      hourly: "cloud_cover",
      timezone: "UTC",
      forecast_days: "14",
    });
    const resp = await fetch(`${OPEN_METEO}?${params}`, {
      signal: AbortSignal.timeout(timeoutMs),
    });
    if (!resp.ok) throw new Error(`HTTP ${resp.status}`);
    const data = await resp.json();
    const hours: string[] = data.hourly.time;
    const cover: (number | null)[] = data.hourly.cloud_cover;
    const byHour = new Map<string, number | null>();
    hours.forEach((h, i) => byHour.set(h, cover[i]));

    for (const ts of timestampsUtc) {
      const d = ts instanceof Date ? ts : new Date(ts);
      const key = d.toISOString().slice(0, 13) + ":00";
      out.set(d.getTime(), byHour.get(key) ?? null);
    }
  } catch {
    /* offline -> empty map */
  }
  return out;
}
