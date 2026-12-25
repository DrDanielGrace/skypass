# SkyPass 2.0

![OSS Club · Winter ’27](./oss-club-light.svg)

SkyPass tells anyone in Africa — or anywhere on Earth — when to look up and see the ISS, Tiangong, Hubble, and NOAA weather satellites. **Offline-first** and purpose-built for low-cost phones on 3G networks:

- **Python library + CLI** (`skypass/`) — SGP4 pass prediction engine powered by Skyfield.
- **Mobile PWA** (`web/`) — installable offline app in Vite + TypeScript + satellite.js. The full app shell is **~24 KB gzipped** and works 100% offline from first open, thanks to bundled TLEs.

## Real Output for Lagos, Nigeria

Verified live CLI output (`skypass --city lagos --days 15 --all`, WAT / Africa/Lagos):

```bash
$ skypass --city lagos --days 15 --all
============================================================
 SkyPass - Visible Satellite Pass Predictor
 Target: ISS (ZARYA) | TLE: ISS (ZARYA):cache
 Observer: 6.5244°N, 3.3792°E | Lagos, Nigeria | Window: 15 days
============================================================

Total overhead passes detected (alt > 10.0°): 43

Local Time (Africa/Lagos) Satellite       Rise   Max Alt   Set    Duration   Quality    Status
-------------------------------------------------------------------------------------------------------
2026-12-17 02:31:23 WAT   ISS (ZARYA)     S      26.5°     ENE    5m 46s     Good       Eclipsed
2026-12-17 04:08:00 WAT   ISS (ZARYA)     NW     10.0°     NW     0m 22s     Fair       Eclipsed
2026-12-17 14:04:21 WAT   ISS (ZARYA)     NNW    68.2°     SE     6m 35s     Excellent  Day (54°)
```

When no visible pass exists in the window, SkyPass automatically looks ahead:

```bash
$ skypass --city lagos --sat iss --days 15
============================================================
 SkyPass - Visible Satellite Pass Predictor
 Target: ISS (ZARYA) | TLE: ISS (ZARYA):cache
 Observer: 6.5244°N, 3.3792°E | Lagos, Nigeria | Window: 15 days
============================================================

No visible passes found in the next 15 days.
(43 overhead passes computed: daytime passes washed out by sun; night passes eclipsed in Earth's shadow)

Looking ahead for the next visible pass...
Next upcoming visible pass:

Local Time (Africa/Lagos) Satellite       Rise   Max Alt   Set    Duration   Quality
---------------------------------------------------------------------------------------
2027-01-01 20:04:31 WAT   ISS (ZARYA)     S      17.8°     E      4m 43s     Fair
```

Southern-hemisphere coordinates format correctly (`26.2041°S, 28.0473°E` for Johannesburg).

## Python CLI

```bash
pip install -e .        # or: uv pip install -e .
skypass --city lagos --sat iss --days 7
skypass --city nairobi --sat all --days 7 --json
skypass --city johannesburg --days 7 --ics passes.ics
```

### Flags

| Flag | Description |
| --- | --- |
| `--city NAME` | Built-in offline gazetteer (130+ cities, deep Africa coverage). Sets lat/lon/tz. |
| `--lat`, `--lon`, `--tz` | Explicit coordinates (override `--city`). Defaults: Lagos. |
| `--sat` | `iss`, `tiangong`, `hubble`, `noaa19`, `noaa20`, a numeric NORAD ID, or `all`. |
| `--days` | Prediction window (default 7). |
| `--min-alt` / `--max-sun-alt` | Visibility thresholds (defaults 10° / -6°). |
| `--all` | Show daylight and eclipsed passes too. |
| `--json` | Machine-readable output (includes `satellite`, `quality`, `cloud_cover`). |
| `--ics PATH` | Export visible passes to an RFC 5545 `.ics` calendar (10-minute alarm). |
| `--weather` | Annotate passes with Open-Meteo cloud cover (optional, degrades gracefully offline). |
| `--refresh` | Force TLE refresh from CelesTrak. |
| `--list-cities` / `--list-sats` | Print the gazetteer / satellite catalog. |
| `--cache-dir` | Custom TLE cache directory. |

## Python Library

```python
from skypass import (
    resolve_city, resolve_satellite, TLECache, PassPredictor,
    export_passes_ics, fetch_cloud_cover, format_coordinates,
)

city = resolve_city("lagos")              # City(name, country, lat, lon, tz)
sat = resolve_satellite("iss")            # SatelliteSpec(key, norad_id, name, description, url)
tle = TLECache(norad_id=sat.norad_id).get_tle()   # cached 24 h, offline fallback

predictor = PassPredictor(tle.line1, tle.line2, tle.name)
passes = predictor.compute_passes(lat=city.lat, lon=city.lon, days=7)

for p in passes:                          # PassRecord
    print(p.local_culminate_time(city.tz), p.quality, p.max_altitude)

ics = export_passes_ics(passes, f"{city.name}, {city.country}", city.tz)
```

## Mobile PWA (`web/`)

A real, installable, offline-first mobile app — no UI framework, no external font or CDN requests:

- **Vite + TypeScript + satellite.js** SGP4 propagation in the browser (~24 KB gz total).
- **Bundled fresh TLEs** for all 5 satellites — works in airplane mode on first open; CelesTrak refreshes in the background into `localStorage` with an age badge.
- **Exact port of `skypass/sun.py`** — analytical solar position and the same Earth-shadow illumination geometry Skyfield uses (verified against Python golden fixtures in `web/tests/`).
- City selector (130+ offline cities) + GPS, satellite selector, 7/14-day window, daylight/eclipsed toggle.
- Pass cards: local time + countdown, quality badge, rise/peak/set compass & elevation, cloud-cover pill when online, an interactive SVG sky-arc compass radar, **Add to Calendar (.ics)**, and **Share** (Web Share API with clipboard fallback).
- `manifest.webmanifest` + `sw.js` — installable standalone app, cache-first shell for true offline boot.

```bash
cd web
npm ci
npm run dev        # local dev
npm run typecheck  # tsc --noEmit
npm test           # vitest (39 tests incl. Python parity)
npm run build      # -> web/dist static bundle
```

### Deployment

`npm run build` produces a fully static `web/dist/` — deploy to Cloudflare Pages, GitHub Pages, Netlify, or any static host. No server-side component is required; CelesTrak and Open-Meteo calls are optional progressive enhancement.

## Physical Visibility Criteria

A pass is only "visible" to the naked eye when all three hold:

1. **Elevation** — culmination above `--min-alt` (default 10°).
2. **Dark sky** — Sun below `--max-sun-alt` (default -6°, civil twilight).
3. **Illumination** — satellite outside Earth's shadow (sunlit at rise, peak, or set).

Pass quality: **Excellent** (>= 50°), **Good** (>= 25°), **Fair** (< 25°).

## Architecture

| Layer | Implementation |
| --- | --- |
| Orbit propagation | Skyfield SGP4 (Python) / satellite.js SGP4 (PWA) — identical TLE inputs |
| Solar position | Analytical USNO algorithm (`skypass/sun.py` ported to `web/src/lib/sun.ts`) — no 16 MB JPL ephemeris downloads |
| Shadow test | Skyfield line/sphere intersection vs Earth sphere (ERAD) — ported to TS |
| TLE pipeline | CelesTrak `gp.php?CATNR=` + 24 h cache + ETag/`If-Modified-Since` revalidation + offline fallback (Python: disk cache; PWA: `localStorage` + bundled TLEs) |
| Calendar | RFC 5545 `VEVENT` + `VALARM` (`calendar.py`, `web/src/lib/ics.ts`) |
| Weather | Optional Open-Meteo `cloud_cover` lookup — fails silent offline |

## Testing

```bash
pytest -v                 # 64 Python tests
cd web && npm test        # 39 web tests (incl. Python-parity golden fixtures)
```

CI (`.github/workflows/test.yml`) runs the Python 3.11–3.13 pytest matrix and the web job (`npm ci`, typecheck, vitest, build).

## License

MIT — see [LICENSE](LICENSE). Built by [Daniel Ayobamidele Grace](https://github.com/DrDanielGrace) · [aerospace.creativegrace.tech](https://aerospace.creativegrace.tech)
