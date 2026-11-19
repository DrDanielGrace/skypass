"""Compass direction conversion utilities."""

from typing import List

COMPASS_16: List[str] = [
    "N", "NNE", "NE", "ENE",
    "E", "ESE", "SE", "SSE",
    "S", "SSW", "SW", "WSW",
    "W", "WNW", "NW", "NNW",
]

COMPASS_8: List[str] = [
    "N", "NE", "E", "SE",
    "S", "SW", "W", "NW",
]


def azimuth_to_compass(azimuth_degrees: float, points: int = 16) -> str:
    """Convert an azimuth angle in degrees (0..360) to a compass direction.

    Args:
        azimuth_degrees: Angle in degrees, where 0/360 is North, 90 is East,
            180 is South, and 270 is West.
        points: Number of compass points to use (16 or 8). Default is 16.

    Returns:
        Compass direction string, e.g. "NW", "NNE", "E".
    """
    if points == 8:
        directions = COMPASS_8
        step = 360.0 / 8.0  # 45.0
    elif points == 16:
        directions = COMPASS_16
        step = 360.0 / 16.0  # 22.5
    else:
        raise ValueError(f"points must be 8 or 16, got {points}")

    # Normalize angle to [0, 360)
    normalized = float(azimuth_degrees) % 360.0
    index = int(round(normalized / step)) % len(directions)
    return directions[index]
