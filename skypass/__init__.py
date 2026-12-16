"""SkyPass: Real-time, offline-first visible satellite pass prediction."""

from skypass.calendar import export_passes_ics
from skypass.catalog import SatelliteSpec, list_satellites, resolve_satellite
from skypass.cities import City, list_cities, resolve_city
from skypass.compass import azimuth_to_compass
from skypass.predictor import (
    PassPredictor,
    PassRecord,
    evaluate_visibility,
    format_coordinates,
)
from skypass.sun import AnalyticalSolarEphemeris, sun_altitude_at_observer, sun_gcrs_position_au
from skypass.tle import TLECache, TLERecord
from skypass.weather import fetch_cloud_cover

__version__ = "2.0.0"
__all__ = [
    "azimuth_to_compass",
    "PassPredictor",
    "PassRecord",
    "evaluate_visibility",
    "format_coordinates",
    "AnalyticalSolarEphemeris",
    "sun_altitude_at_observer",
    "sun_gcrs_position_au",
    "TLECache",
    "TLERecord",
    "SatelliteSpec",
    "list_satellites",
    "resolve_satellite",
    "City",
    "list_cities",
    "resolve_city",
    "export_passes_ics",
    "fetch_cloud_cover",
]
