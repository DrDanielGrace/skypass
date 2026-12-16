"""Curated multi-satellite catalog for SkyPass.

Provides a small set of bright, reliably-visible satellites plus dynamic
resolution of arbitrary NORAD catalog numbers.
"""

from dataclasses import dataclass
from typing import Dict, List


@dataclass(frozen=True)
class SatelliteSpec:
    """Describes a trackable satellite and its CelesTrak TLE source."""

    key: str
    norad_id: int
    name: str
    description: str
    url: str


def _celestrak_url(norad_id: int) -> str:
    return (
        f"https://celestrak.org/NORAD/elements/gp.php"
        f"?CATNR={norad_id}&FORMAT=tle"
    )


_SATELLITE_DEFS = [
    ("iss", 25544, "ISS (ZARYA)",
     "International Space Station — brightest object in the night sky."),
    ("tiangong", 48274, "CSS (TIANHE)",
     "Chinese Space Station core module — bright and frequent over Africa."),
    ("hubble", 20580, "HST",
     "Hubble Space Telescope — bright, low-inclination passes."),
    ("noaa19", 33591, "NOAA 19",
     "NOAA polar weather satellite — near-polar dawn/dusk passes."),
    ("noaa20", 43013, "NOAA 20",
     "NOAA-20 (JPSS-1) polar weather satellite — near-polar passes."),
]

SATELLITES: Dict[str, SatelliteSpec] = {
    key: SatelliteSpec(
        key=key,
        norad_id=norad,
        name=name,
        description=desc,
        url=_celestrak_url(norad),
    )
    for key, norad, name, desc in _SATELLITE_DEFS
}


def list_satellites() -> List[SatelliteSpec]:
    """Return all curated bright satellites in catalog order."""
    return list(SATELLITES.values())


def resolve_satellite(query: str) -> SatelliteSpec:
    """Resolve a user query to a SatelliteSpec.

    Accepts a curated alias (case-insensitive, e.g. "iss", "Hubble") or a
    numeric NORAD catalog ID (e.g. "25544"). Unknown NORAD IDs build a
    SatelliteSpec dynamically.

    Raises:
        ValueError: If the query matches nothing.
    """
    q = query.strip().lower()
    if not q:
        raise ValueError("Empty satellite query")

    if q in SATELLITES:
        return SATELLITES[q]

    # Prefix / substring alias matching
    for key, spec in SATELLITES.items():
        if key.startswith(q) or spec.name.lower().startswith(q):
            return spec
    for key, spec in SATELLITES.items():
        if q in key or q in spec.name.lower():
            return spec

    if q.isdigit():
        norad_id = int(q)
        for spec in SATELLITES.values():
            if spec.norad_id == norad_id:
                return spec
        return SatelliteSpec(
            key=f"norad-{norad_id}",
            norad_id=norad_id,
            name=f"NORAD {norad_id}",
            description="Satellite resolved by NORAD catalog number.",
            url=_celestrak_url(norad_id),
        )

    known = ", ".join(sorted(SATELLITES)) + ", or a numeric NORAD ID"
    raise ValueError(f"Unknown satellite '{query}'. Try: {known}")
