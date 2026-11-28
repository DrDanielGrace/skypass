"""Satellite pass prediction and visibility calculation engine."""

from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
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
    starts_before_window: bool = False
    ends_after_window: bool = False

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

        Passes in progress at either end are clipped to the prediction window.
        Visibility is evaluated at the highest point within that window.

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

        t0 = self.ts.from_datetime(now)
        t1 = self.ts.from_datetime(now + timedelta(days=days))

        # Skyfield find_events: 0=rise, 1=culminate, 2=set
        t_events, events = self.satellite.find_events(
            topos, t0, t1, altitude_degrees=min_altitude
        )

        relative_position = self.satellite - topos
        raw_passes: list[tuple[Time, list[Time], Time, bool, bool]] = []
        starts_before_window = relative_position.at(t0).altaz()[0].degrees > min_altitude
        rise = t0 if starts_before_window else None
        peaks: list[Time] = []
        for t_evt, evt_code in zip(t_events, events):
            if evt_code == 0:
                rise, peaks, starts_before_window = t_evt, [], False
            elif evt_code == 1 and rise is not None:
                peaks.append(t_evt)
            elif evt_code == 2 and rise is not None:
                if t_evt - rise > 0:
                    raw_passes.append((rise, peaks, t_evt, starts_before_window, False))
                rise, peaks = None, []
        if rise is not None and t1 - rise > 0:
            raw_passes.append((rise, peaks, t1, starts_before_window, True))

        results: List[PassRecord] = []
        for t_rise, peaks, t_set, clipped_start, clipped_end in raw_passes:
            alt_rise, az_rise, _ = relative_position.at(t_rise).altaz()
            alt_set, az_set, _ = relative_position.at(t_set).altaz()
            candidates = [(t_rise, alt_rise, az_rise), (t_set, alt_set, az_set)]
            for peak in peaks:
                altitude, azimuth, _ = relative_position.at(peak).altaz()
                candidates.append((peak, altitude, azimuth))
            t_culm, alt_culm, az_culm = max(candidates, key=lambda item: item[1].degrees)

            # Solar conditions at culmination
            sun_alt_culm = sun_altitude_at_observer(topos, t_culm)

            # Check satellite illumination
            sat_at_culm = self.satellite.at(t_culm)
            is_sunlit_culm = bool(sat_at_culm.is_sunlit(self.ephemeris))

            is_vis = evaluate_visibility(
                max_altitude=alt_culm.degrees,
                sun_altitude=sun_alt_culm,
                is_sunlit=is_sunlit_culm,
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
                is_sunlit=is_sunlit_culm,
                is_visible=is_vis,
                starts_before_window=clipped_start,
                ends_after_window=clipped_end,
            )

            if not filter_visible_only or is_vis:
                results.append(record)

        return results
