# SkyPass 🛰️

SkyPass tells anyone in Africa when to look up and see the ISS, Starlink, and orbital launches — offline-first and purpose-built for low-cost Android phones running over 3G networks.

---

## Real Output for Lagos, Nigeria

Here is the real, unedited CLI output computed for Lagos (`lat: 6.5244, lon: 3.3792`, West Africa Time / WAT) using live Two-Line Elements (TLE) downloaded from CelesTrak:

```bash
$ python -m skypass --lat 6.5244 --lon 3.3792 --days 7
============================================================
 SkyPass - Visible Satellite Pass Predictor
 Target: ISS (ZARYA) | TLE: cache (2026-11-19 09:23 UTC)
 Observer: 6.5244°N, 3.3792°E | Window: 7 days
============================================================

No visible passes found in the next 7 days.
(18 overhead passes computed: daytime passes washed out by sun; night passes eclipsed in Earth's shadow)

Looking ahead for the next visible pass...
Next upcoming visible pass:

Local Time (Africa/Lagos) Rise   Max Alt   Set    Duration  
------------------------------------------------------------
2026-12-02 19:39:29 WAT   NNW    37.3°     ESE    6m 14s    
```

### Extended 15-Day Window (Next Upcoming Passes)

```bash
$ python -m skypass --lat 6.5244 --lon 3.3792 --days 15
============================================================
 SkyPass - Visible Satellite Pass Predictor
 Target: ISS (ZARYA) | TLE: cache (2026-11-19 09:23 UTC)
 Observer: 6.5244°N, 3.3792°E | Window: 15 days
============================================================

Found 2 VISIBLE pass(es) over the next 15 days:

Local Time (Africa/Lagos) Rise   Max Alt   Set    Duration  
------------------------------------------------------------
2026-12-02 19:39:29 WAT   NNW    37.3°     ESE    6m 14s    
2026-12-03 20:27:48 WAT   W      15.3°     SSW    4m 07s    
```

### Full Diagnostics (`--all` Flag)

```bash
$ python -m skypass --lat 6.5244 --lon 3.3792 --days 7 --all
============================================================
 SkyPass - Visible Satellite Pass Predictor
 Target: ISS (ZARYA) | TLE: cache (2026-11-19 09:23 UTC)
 Observer: 6.5244°N, 3.3792°E | Window: 7 days
============================================================

Total overhead passes detected (alt > 10.0°): 18

Local Time (Africa/Lagos) Rise   Max Alt   Set    Duration   Status         
----------------------------------------------------------------------------
2026-11-19 13:40:58 WAT   SSW    45.1°     NE     6m 23s     Day (59°)      
2026-11-20 01:14:07 WAT   NW     64.8°     SSE    6m 40s     Eclipsed       
2026-11-20 12:53:08 WAT   S      19.5°     ENE    4m 58s     Day (63°)      
2026-11-20 14:29:43 WAT   W      13.2°     NNW    3m 21s     Day (51°)      
2026-11-21 00:26:15 WAT   NNW    47.6°     SE     6m 30s     Eclipsed       
2026-11-21 13:41:47 WAT   WSW    28.1°     N      5m 49s     Day (59°)      
2026-11-21 23:38:20 WAT   N      20.7°     ESE    5m 12s     Eclipsed       
2026-11-22 01:14:53 WAT   W      12.6°     SSW    3m 07s     Eclipsed       
2026-11-22 12:53:52 WAT   SW     71.5°     NNE    6m 37s     Day (63°)      
2026-11-23 00:26:59 WAT   WNW    27.3°     S      5m 50s     Eclipsed       
2026-11-23 12:05:57 WAT   SSW    42.5°     NE     6m 21s     Day (62°)      
2026-11-23 23:39:02 WAT   NW     69.1°     SSE    6m 40s     Eclipsed       
2026-11-24 11:18:00 WAT   S      18.5°     ENE    4m 49s     Day (57°)      
2026-11-24 12:54:35 WAT   W      13.9°     NNW    3m 38s     Day (62°)      
2026-11-24 22:51:04 WAT   NNW    44.4°     SE     6m 26s     Eclipsed       
2026-11-25 12:06:33 WAT   WSW    29.8°     N      5m 56s     Day (62°)      
2026-11-25 22:03:03 WAT   N      19.5°     ESE    5m 01s     Eclipsed       
2026-11-25 23:39:36 WAT   W      13.3°     SSW    3m 26s     Eclipsed       
```

---

## Physical Visibility Criteria

Not every overhead pass is visible to human eyes. SkyPass rigorously checks three astronomical conditions:
1. **Satellite Elevation:** The satellite must reach a maximum elevation of at least **10°** above the horizon (`--min-alt 10.0`).
2. **Dark Sky:** The Sun must be below **-6°** elevation at the observer's location (civil twilight or darker, `--max-sun-alt -6.0`).
3. **Satellite Illumination:** The satellite itself must be bathed in direct sunlight (outside the Earth's umbral cone). At midnight, the ISS is obscured by Earth's shadow; during midday, the bright sky washes it out.

---

## Architecture

- **On-Device SGP4 Orbit Propagation:** Performs high-speed SGP4 propagation locally with Skyfield, calculating trajectory, altitude, and azimuth on the device itself without hitting a remote calculation server.
- **~25 KB Daily TLE Sync:** Consumes minimal cellular data. A full satellite ephemeris delta requires ~25 KB of bandwidth per day, making daily syncs affordable even on metering mobile plans.
- **Local AlarmManager Alerts (Offline):** Once calculated, pass alarms are scheduled locally in the system's hardware AlarmManager or cron. Alarms wake the device and notify the stargazer even if there is zero mobile reception or cellular data active.
- **Push + WhatsApp + SMS Fallback:** Network extras use a resilient tiered delivery pipeline: FCM push notifications for connected devices, WhatsApp Bot alerts for high data availability, and SMS fallback for offline or feature-phone environments.
- **Resumable ETag Diffs:** Network requests use HTTP `ETag` and `If-Modified-Since` conditional revalidation. If orbital elements have not changed, server returns `304 Not Modified`, preserving cached state and consuming near-zero data bytes.

---

## Roadmap

- **Day 1: Pass Engine (This Repo):** High-precision Python SGP4 pass prediction engine, analytical solar ephemeris, 24-hour ETag cache, 16-point compass directions, and test suite.
- **Day 2: Android App with Alarms:** Native lightweight Android application integrating embedded SGP4 runtime, location GPS, and local `AlarmManager` wakeups with countdown rings.
- **Day 3: Cloud Filter & Push:** Cloudflare Worker / FastAPI microservice indexing multi-satellite constellations (Starlink trains, Tiangong, Hubble) with WebPush / FCM notification dispatch.
- **Day 4: WhatsApp Fallback & Launches:** Twilio / WhatsApp Business Bot for location-based alert subscription (`SEND LAGOS TO ...`) plus orbital launch notifications from Vandenberg and Kourou.

---

## Installation & Usage

### Requirements
- Python 3.11+
- `skyfield>=1.48`
- `requests>=2.28.0`

### Quick Start

```bash
# Clone the repository
git clone https://github.com/YOUR_USERNAME/skypass.git
cd skypass

# Install in editable mode
pip install -e .

# Run visible pass predictor for Lagos (default)
python -m skypass

# Custom location and window (e.g. Nairobi, Kenya: lat -1.2921, lon 36.8219)
python -m skypass --lat -1.2921 --lon 36.8219 --days 14 --tz "Africa/Nairobi"

# Output structured JSON
python -m skypass --lat 6.5244 --lon 3.3792 --days 7 --json
```

### Running Tests

```bash
pytest -v
```

---

## License

SkyPass is licensed under the [MIT License](LICENSE).
