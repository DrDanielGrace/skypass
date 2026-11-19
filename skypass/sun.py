"""Analytical Solar position and illumination provider.

Provides high-accuracy (~0.01 degree) geocentric solar coordinates and
observer alt/az without requiring massive 16MB+ JPL BSP downloads over
cellular connections. Fully offline-first and compatible with Skyfield.
"""

from typing import Any
import numpy as np
from skyfield.constants import AU_KM, AU_M
from skyfield.positionlib import Geometric


def sun_gcrs_position_au(t: Any) -> np.ndarray:
    """Compute the Sun's position vector in GCRS (J2000) equatorial coordinates.

    Uses the standard USNO / Astronomical Almanac algorithm (accurate to within
    ~0.01 degrees for centuries around J2000).

    Args:
        t: Skyfield Time object.

    Returns:
        np.ndarray of shape (3,) with [X, Y, Z] in Astronomical Units (AU).
    """
    jd = t.tt
    # Julian centuries since J2000.0 (JD 2451545.0)
    T = (jd - 2451545.0) / 36525.0

    # Geometric mean longitude of the Sun (degrees)
    L0 = 280.46646 + 36000.76983 * T + 0.0003032 * (T ** 2)

    # Mean anomaly of the Sun (degrees)
    M = 357.52911 + 35999.05029 * T - 0.0001537 * (T ** 2)
    M_rad = np.radians(M % 360.0)

    # Sun's equation of the center
    C = (
        (1.914602 - 0.004817 * T - 0.000014 * (T ** 2)) * np.sin(M_rad)
        + (0.019993 - 0.000101 * T) * np.sin(2.0 * M_rad)
        + 0.000289 * np.sin(3.0 * M_rad)
    )

    # Sun's true longitude (degrees)
    true_long = (L0 + C) % 360.0
    true_long_rad = np.radians(true_long)

    # Mean obliquity of the ecliptic (degrees)
    eps = 23.439291 - 0.0130042 * T
    eps_rad = np.radians(eps)

    # Sun-Earth distance in AU
    R = 1.00014 - 0.01671 * np.cos(M_rad) - 0.00014 * np.cos(2.0 * M_rad)

    # Equatorial Cartesian coordinates (AU)
    x = R * np.cos(true_long_rad)
    y = R * np.sin(true_long_rad) * np.cos(eps_rad)
    z = R * np.sin(true_long_rad) * np.sin(eps_rad)

    return np.array([x, y, z])


class _SunVectorResult:
    """Wrapper exposing xyz.m, xyz.au, and xyz.km for Skyfield compatibility."""

    def __init__(self, au_vec: np.ndarray):
        class XYZ:
            au = au_vec
            km = au_vec * AU_KM
            m = au_vec * AU_M

        self.xyz = XYZ()


class _SunVector:
    """Callable vector that evaluates Sun position at Time t."""

    def at(self, t: Any) -> _SunVectorResult:
        au_vec = sun_gcrs_position_au(t)
        return _SunVectorResult(au_vec)


class AnalyticalSolarEphemeris:
    """Lightweight ephemeris satisfying Skyfield's satellite.is_sunlit interface.

    Skyfield's `ICRF.is_sunlit(ephemeris)` executes:
        `sun_m = (ephemeris['sun'] - ephemeris['earth']).at(self.t).xyz.m`

    This class provides that exact interface analytically without downloading
    NASA BSP files.
    """

    def __getitem__(self, key: str) -> Any:
        if key == "sun":
            class _Target:
                def __sub__(self, other: Any) -> _SunVector:
                    return _SunVector()
            return _Target()
        elif key == "earth":
            return object()
        raise KeyError(f"Unknown ephemeris body: {key}")


def sun_altitude_at_observer(topos: Any, t: Any) -> float:
    """Compute topocentric Sun altitude in degrees relative to the horizon.

    Args:
        topos: Skyfield GeographicPosition (e.g. wgs84.latlon(lat, lon)).
        t: Skyfield Time object.

    Returns:
        Altitude in degrees (-90 to +90).
    """
    sun_pos_km = sun_gcrs_position_au(t) * AU_KM
    obs_pos = topos.at(t)
    diff_km = sun_pos_km - obs_pos.position.km

    geom = Geometric(diff_km, None, t, center=topos)
    alt, _, _ = geom.altaz()
    return float(alt.degrees)
