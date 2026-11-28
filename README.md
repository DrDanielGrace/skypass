# SkyPass 🛰️

SkyPass is a Python command-line tool and library for predicting visible International Space Station (ISS) passes. It computes predictions locally and can reuse cached orbital elements when offline.

---

## Physical Visibility Criteria

SkyPass classifies a pass at its highest point **within the requested window**. At that time all three conditions must hold:

1. The satellite is at or above the minimum elevation (default: `--min-alt 10.0`).
2. The observer's Sun elevation is at or below the twilight threshold (default: `--max-sun-alt -6.0`).
3. The satellite is sunlit.

A pass may still be visible at other times even if it does not meet all three conditions at the reported time. Passes already in progress at the start or still in progress at the end are clipped to the window and marked with an asterisk in the table. JSON reports the clipped edges with `starts_before_window` and `ends_after_window`.

---

## Architecture

- **Local SGP4 propagation:** Skyfield calculates the trajectory, elevation, and azimuth without a remote calculation server. The analytical solar ephemeris does not require a separate ephemeris download.
- **ISS orbital elements:** SkyPass fetches the ISS TLE from CelesTrak and caches it for 24 hours. Subsequent requests can revalidate it using `ETag` and `If-Modified-Since`. If the network is unavailable, SkyPass can use a cached TLE.
- **Orbital age:** The TLE epoch is separate from the cache timestamp and is reported in text and JSON. By default, SkyPass refuses elements more than 14 days past their epoch; use `--allow-stale-tle` only if you accept less reliable predictions. Predictions also become less reliable farther from the epoch.

---

## Roadmap

Android alarms, other satellites such as Starlink, launch predictions, and push, WhatsApp, or SMS notifications are not implemented in this repository.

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
git clone https://github.com/DrDanielGrace/skypass.git
cd skypass

# Install in editable mode
pip install -e .

# Run visible pass predictor for Lagos (default)
python -m skypass

# Custom location and window (e.g. Nairobi, Kenya: lat -1.2921, lon 36.8219)
python -m skypass --lat -1.2921 --lon 36.8219 --days 14 --tz "Africa/Nairobi"

# Output structured JSON
python -m skypass --lat 6.5244 --lon 3.3792 --days 7 --json

# Show all detected ISS passes, even if they are not visible
python -m skypass --all

# If the 7-day text result is empty, search 14 extra days after that window
python -m skypass --days 7 --look-ahead-days 14
```

### Running Tests

```bash
uv sync --locked --extra test
uv run --no-sync pytest -v
```

---

## License

SkyPass is licensed under the [MIT License](LICENSE).
