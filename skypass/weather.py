"""Optional Open-Meteo cloud-cover lookup for pass annotations.

Uses the free, keyless Open-Meteo forecast API. Every failure path returns an
empty dict so the CLI and PWA degrade gracefully when offline.
"""

from datetime import datetime, timezone
import logging
from typing import Dict, List, Optional

import requests

logger = logging.getLogger(__name__)

OPEN_METEO_URL = "https://api.open-meteo.com/v1/forecast"


def fetch_cloud_cover(
    lat: float,
    lon: float,
    timestamps_utc: List[datetime],
    timeout: float = 5.0,
) -> Dict[datetime, Optional[int]]:
    """Fetch hourly cloud-cover percentages for the given timestamps.

    Args:
        lat: Observer latitude.
        lon: Observer longitude.
        timestamps_utc: Aware datetimes (UTC) to look up.
        timeout: HTTP timeout in seconds.

    Returns:
        Mapping of each requested timestamp to a cloud-cover percent (0-100),
        or None when the hour is outside the forecast range. Returns {} on any
        network or parsing error so callers can treat weather as unavailable.
    """
    if not timestamps_utc:
        return {}

    params = {
        "latitude": f"{lat:.4f}",
        "longitude": f"{lon:.4f}",
        "hourly": "cloud_cover",
        "timezone": "UTC",
        "forecast_days": 14,
    }
    try:
        resp = requests.get(OPEN_METEO_URL, params=params, timeout=timeout)
        resp.raise_for_status()
        data = resp.json()
        hours = data["hourly"]["time"]
        cover = data["hourly"]["cloud_cover"]
    except Exception as err:
        logger.warning("Open-Meteo fetch failed (%s); continuing without weather", err)
        return {}

    # Index hourly values by ISO hour string for O(1) lookup
    hourly: Dict[str, Optional[int]] = {}
    for t_str, val in zip(hours, cover):
        hourly[t_str] = val

    result: Dict[datetime, Optional[int]] = {}
    for ts in timestamps_utc:
        if ts.tzinfo is None:
            ts = ts.replace(tzinfo=timezone.utc)
        key = ts.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:00")
        val = hourly.get(key)
        result[ts] = int(val) if val is not None else None
    return result
