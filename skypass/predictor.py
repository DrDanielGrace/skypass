"""Satellite pass prediction and visibility calculation engine."""

from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Any, List, Optional
import zoneinfo

from skyfield.api import EarthSatellite, load, wgs84
from skyfield.timelib import Time

from skypass.compass import azimuth_to_compass
from skypass.sun import AnalyticalSolarEphemeris, sun_altitude_at_observer


@dataclass
class PassRecord:
    """Detailed record for a single satellite pass."""
    rise_time: datetime
    culminate_time: datetime
    set_time: datetime
    rise_azimuth: float
    rise_compass: str
    max_altitude: float
    culminate_azimuth: float
    culminate_compass: str
    set_azimuth: float
    set_compass: str
    duration_seconds: float
    sun_altitude_culmination: float
    is_sunlit: bool
    is_visible: bool
    satellite_name: str = "ISS (ZARYA)"

    @property
    def quality(self) -> str:
        """Human-readable pass quality based on culmination altitude."""
        if self.max_altitude >= 50.0:
            return "Excellent"
        if self.max_altitude >= 25.0:
            return "Good"
        return "Fair"

    def local_culminate_time(self, tz_name: str = "Africa/Lagos") -> datetime:
        """Return the culmination time in the specified local timezone."""
        tz = zoneinfo.ZoneInfo(tz_name)
        return self.culminate_time.astimezone(tz)

    def local_rise_time(self, tz_name: str = "Africa/Lagos") -> datetime:
        """Return the rise time in the specified local timezone."""
        tz = zoneinfo.ZoneInfo(tz_name)
        return self.rise_time.astimezone(tz)

    def local_set_time(self, tz_name: str = "Africa/Lagos") -> datetime:
        """Return the set time in the specified local timezone."""
        tz = zoneinfo.ZoneInfo(tz_name)
        return self.set_time.astimezone(tz)

    @property
    def duration_formatted(self) -> str:
        """Format duration as 'Xm Ys'."""
        total_seconds = int(round(self.duration_seconds))
        mins = total_seconds // 60
        secs = total_seconds % 60
        return f"{mins}m {secs:02d}s"


def evaluate_visibility(
    max_altitude: float,
    sun_altitude: float,
    is_sunlit: bool,
    min_altitude: float = 10.0,
    max_sun_altitude: float = -6.0,
) -> bool:
    """Evaluate whether a pass meets optical visibility criteria.

    A pass is visible when:
    1. Maximum elevation exceeds threshold (e.g. >= 10 degrees).
    2. The sky is dark enough (sun altitude <= -6 degrees, civil twilight).
    3. The satellite is illuminated by the Sun (not in Earth's shadow).

    Args:
        max_altitude: Satellite culmination altitude in degrees.
        sun_altitude: Sun altitude at observer during pass in degrees.
        is_sunlit: True if satellite is illuminated by sunlight.
        min_altitude: Minimum satellite elevation threshold (default: 10.0).
        max_sun_altitude: Maximum solar elevation threshold (default: -6.0).

    Returns:
        True if the pass is visible, False otherwise.
    """
    return (
        max_altitude >= min_altitude
        and sun_altitude <= max_sun_altitude
        and bool(is_sunlit)
    )


class PassPredictor:
    """Predicts satellite passes over geographic coordinates using Skyfield."""

    def __init__(
        self,
        line1: str,
        line2: str,
        name: str = "ISS (ZARYA)",
        timescale: Optional[Any] = None,
    ):
        """Initialize pass predictor with TLE lines."""
        self.ts = timescale or load.timescale()
        self.satellite = EarthSatellite(line1, line2, name, self.ts)
        self.ephemeris = AnalyticalSolarEphemeris()

    def compute_passes(
        self,
        lat: float,
        lon: float,
        days: int = 7,
        start_time: Optional[datetime] = None,
        min_altitude: float = 10.0,
        max_sun_altitude: float = -6.0,
        filter_visible_only: bool = True,
    ) -> List[PassRecord]:
        """Compute passes over the given latitude and longitude.

        Args:
            lat: Observer latitude in degrees (North positive).
            lon: Observer longitude in degrees (East positive).
            days: Number of days forward to compute.
            start_time: Beginning of prediction window (defaults to UTC now).
            min_altitude: Minimum pass elevation in degrees (default 10.0).
            max_sun_altitude: Maximum Sun elevation for dark sky (default -6.0).
            filter_visible_only: If True, returns only visible passes.

        Returns:
            List of PassRecord objects.
        """
        topos = wgs84.latlon(lat, lon)

        if start_time is None:
            now = datetime.now(timezone.utc)
        else:
            if start_time.tzinfo is None:
                now = start_time.replace(tzinfo=timezone.utc)
            else:
                now = start_time.astimezone(timezone.utc)

        t0 = self.ts.utc(now.year, now.month, now.day, now.hour, now.minute, now.second)
        
        # Calculate t1 using UTC timestamp math
        t1_dt = datetime.fromtimestamp(now.timestamp() + (days * 86400), tz=timezone.utc)
        t1 = self.ts.utc(t1_dt.year, t1_dt.month, t1_dt.day, t1_dt.hour, t1_dt.minute, t1_dt.second)

        # Skyfield find_events: 0=rise, 1=culminate, 2=set
        t_events, events = self.satellite.find_events(
            topos, t0, t1, altitude_degrees=min_altitude
        )

        # Pair events into discrete passes
        raw_passes: List[dict] = []
        current: dict = {}
        for t_evt, evt_code in zip(t_events, events):
            if evt_code == 0:
                current = {"rise": t_evt}
            elif evt_code == 1 and "rise" in current:
                current["culminate"] = t_evt
            elif evt_code == 2 and "culminate" in current:
                current["set"] = t_evt
                raw_passes.append(current)
                current = {}

        results: List[PassRecord] = []
        for p in raw_passes:
            t_rise = p["rise"]
            t_culm = p["culminate"]
            t_set = p["set"]

            # Altitude & Azimuth at culmination
            diff_culm = (self.satellite - topos).at(t_culm)
            alt_culm, az_culm, _ = diff_culm.altaz()

            # Azimuth at rise and set
            diff_rise = (self.satellite - topos).at(t_rise)
            _, az_rise, _ = diff_rise.altaz()

            diff_set = (self.satellite - topos).at(t_set)
            _, az_set, _ = diff_set.altaz()

            # Solar conditions at culmination
            sun_alt_culm = sun_altitude_at_observer(topos, t_culm)

            # Check satellite illumination
            sat_at_culm = self.satellite.at(t_culm)
            is_sunlit_culm = bool(sat_at_culm.is_sunlit(self.ephemeris))

            # Also check if sunlit at rise or set in case culmination is eclipsed
            is_sunlit_any = (
                is_sunlit_culm
                or bool(self.satellite.at(t_rise).is_sunlit(self.ephemeris))
                or bool(self.satellite.at(t_set).is_sunlit(self.ephemeris))
            )

            is_vis = evaluate_visibility(
                max_altitude=alt_culm.degrees,
                sun_altitude=sun_alt_culm,
                is_sunlit=is_sunlit_culm or is_sunlit_any,
                min_altitude=min_altitude,
                max_sun_altitude=max_sun_altitude,
            )

            dt_rise = t_rise.utc_datetime()
            dt_culm = t_culm.utc_datetime()
            dt_set = t_set.utc_datetime()
            dur = (dt_set - dt_rise).total_seconds()

            record = PassRecord(
                rise_time=dt_rise,
                culminate_time=dt_culm,
                set_time=dt_set,
                rise_azimuth=az_rise.degrees,
                rise_compass=azimuth_to_compass(az_rise.degrees),
                max_altitude=alt_culm.degrees,
                culminate_azimuth=az_culm.degrees,
                culminate_compass=azimuth_to_compass(az_culm.degrees),
                set_azimuth=az_set.degrees,
                set_compass=azimuth_to_compass(az_set.degrees),
                duration_seconds=dur,
                sun_altitude_culmination=sun_alt_culm,
                is_sunlit=is_sunlit_culm or is_sunlit_any,
                is_visible=is_vis,
                satellite_name=self.satellite.name,
            )

            if not filter_visible_only or is_vis:
                results.append(record)

        return results


def format_coordinates(lat: float, lon: float) -> str:
    """Format observer coordinates with correct hemisphere suffixes.

    Args:
        lat: Latitude in degrees (North positive, South negative).
        lon: Longitude in degrees (East positive, West negative).

    Returns:
        String like "6.5244°N, 3.3792°E" or "26.2041°S, 28.0473°E".
    """
    lat_hemi = "N" if lat >= 0 else "S"
    lon_hemi = "E" if lon >= 0 else "W"
    return f"{abs(lat):.4f}°{lat_hemi}, {abs(lon):.4f}°{lon_hemi}"
