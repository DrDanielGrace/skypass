"""SkyPass: Real-time, offline-first visible satellite pass prediction."""

from skypass.compass import azimuth_to_compass
from skypass.predictor import PassPredictor, PassRecord, evaluate_visibility
from skypass.sun import AnalyticalSolarEphemeris, sun_altitude_at_observer, sun_gcrs_position_au
from skypass.tle import TLECache, TLERecord

__version__ = "0.1.0"
__all__ = [
    "azimuth_to_compass",
    "PassPredictor",
    "PassRecord",
    "evaluate_visibility",
    "AnalyticalSolarEphemeris",
    "sun_altitude_at_observer",
    "sun_gcrs_position_au",
    "TLECache",
    "TLERecord",
]
