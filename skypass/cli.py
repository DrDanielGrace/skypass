"""Command line interface for SkyPass."""

import argparse
from datetime import datetime, timezone
import json
from pathlib import Path
import sys
from typing import Dict, List, Optional

from skypass.calendar import export_passes_ics
from skypass.catalog import SatelliteSpec, list_satellites, resolve_satellite
from skypass.cities import City, list_cities, resolve_city
from skypass.predictor import PassPredictor, PassRecord, format_coordinates
from skypass.tle import TLECache, TLEError
from skypass.weather import fetch_cloud_cover

DEFAULT_LAT = 6.5244
DEFAULT_LON = 3.3792
DEFAULT_TZ = "Africa/Lagos"


def format_table(passes: List[PassRecord], tz_name: str,
                 cloud: Optional[Dict[int, Optional[int]]] = None) -> str:
    """Format a list of visible passes into a human-readable table."""
    header = (
        f"{'Local Time (' + tz_name + ')':<25} "
        f"{'Satellite':<15} "
        f"{'Rise':<6} "
        f"{'Max Alt':<9} "
        f"{'Set':<6} "
        f"{'Duration':<10} "
        f"{'Quality':<10}"
    )
    if cloud is not None:
        header += f" {'Cloud':<6}"
    separator = "-" * len(header)
    rows = [header, separator]

    for p in passes:
        local_time_str = p.local_culminate_time(tz_name).strftime("%Y-%m-%d %H:%M:%S %Z")
        alt_str = f"{p.max_altitude:.1f}°"
        row = (
            f"{local_time_str:<25} "
            f"{p.satellite_name:<15.15} "
            f"{p.rise_compass:<6} "
            f"{alt_str:<9} "
            f"{p.set_compass:<6} "
            f"{p.duration_formatted:<10} "
            f"{p.quality:<10}"
        )
        if cloud is not None:
            val = cloud.get(id(p))
            row += f" {('%d%%' % val) if val is not None else '--':<6}"
        rows.append(row)
    return "\n".join(rows)


def format_all_passes_table(passes: List[PassRecord], tz_name: str) -> str:
    """Format all passes with their optical visibility status."""
    header = (
        f"{'Local Time (' + tz_name + ')':<25} "
        f"{'Satellite':<15} "
        f"{'Rise':<6} "
        f"{'Max Alt':<9} "
        f"{'Set':<6} "
        f"{'Duration':<10} "
        f"{'Quality':<10} "
        f"{'Status':<15}"
    )
    separator = "-" * len(header)
    rows = [header, separator]

    for p in passes:
        local_time_str = p.local_culminate_time(tz_name).strftime("%Y-%m-%d %H:%M:%S %Z")
        alt_str = f"{p.max_altitude:.1f}°"

        if p.is_visible:
            status = "VISIBLE"
        elif p.sun_altitude_culmination > -6.0:
            status = f"Day ({p.sun_altitude_culmination:.0f}°)"
        elif not p.is_sunlit:
            status = "Eclipsed"
        else:
            status = "Low Alt"

        rows.append(
            f"{local_time_str:<25} "
            f"{p.satellite_name:<15.15} "
            f"{p.rise_compass:<6} "
            f"{alt_str:<9} "
            f"{p.set_compass:<6} "
            f"{p.duration_formatted:<10} "
            f"{p.quality:<10} "
            f"{status:<15}"
        )
    return "\n".join(rows)


def _resolve_observer(args) -> tuple:
    """Resolve (lat, lon, tz, label) from --city/--lat/--lon/--tz flags."""
    city: Optional[City] = None
    if args.city:
        try:
            city = resolve_city(args.city)
        except ValueError as err:
            sys.stderr.write(f"Error: {err}\n")
            raise SystemExit(2)

    lat = args.lat if args.lat is not None else (city.lat if city else DEFAULT_LAT)
    lon = args.lon if args.lon is not None else (city.lon if city else DEFAULT_LON)
    tz = args.tz if args.tz is not None else (city.tz if city else DEFAULT_TZ)
    label = f"{city.name}, {city.country}" if city else f"{lat:.4f}, {lon:.4f}"
    return lat, lon, tz, label


def _resolve_satellites(query: str) -> List[SatelliteSpec]:
    """Resolve --sat value to a list of SatelliteSpec."""
    if query.strip().lower() == "all":
        return list_satellites()
    try:
        return [resolve_satellite(query)]
    except ValueError as err:
        sys.stderr.write(f"Error: {err}\n")
        raise SystemExit(2)


def _get_tle(spec: SatelliteSpec, cache_dir, refresh: bool):
    """Fetch TLE for a satellite; returns (TLERecord, None) or (None, error)."""
    cache = TLECache(cache_dir=cache_dir, norad_id=spec.norad_id, url=spec.url)
    try:
        return cache.get_tle(force_refresh=refresh), None
    except TLEError as err:
        return None, err


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(
        prog="skypass",
        description="SkyPass: Offline-first visible satellite pass predictor for Africa and the world.",
    )
    parser.add_argument(
        "--lat",
        type=float,
        default=None,
        help=f"Observer latitude in degrees (default: {DEFAULT_LAT} for Lagos, Nigeria)",
    )
    parser.add_argument(
        "--lon",
        type=float,
        default=None,
        help=f"Observer longitude in degrees (default: {DEFAULT_LON} for Lagos, Nigeria)",
    )
    parser.add_argument(
        "--city",
        type=str,
        default=None,
        help="Observer city name (e.g. 'lagos', 'nairobi'); sets --lat/--lon/--tz",
    )
    parser.add_argument(
        "--sat",
        type=str,
        default="iss",
        help="Satellite: alias (iss, tiangong, hubble, noaa19, noaa20), "
             "NORAD ID, or 'all' (default: iss)",
    )
    parser.add_argument(
        "--days",
        type=int,
        default=7,
        help="Number of days forward to compute passes (default: 7)",
    )
    parser.add_argument(
        "--tz",
        type=str,
        default=None,
        help=f"Timezone for output display (default: {DEFAULT_TZ} / WAT)",
    )
    parser.add_argument(
        "--min-alt",
        type=float,
        default=10.0,
        help="Minimum satellite elevation in degrees (default: 10.0)",
    )
    parser.add_argument(
        "--max-sun-alt",
        type=float,
        default=-6.0,
        help="Maximum Sun elevation for dark sky in degrees (default: -6.0, civil twilight)",
    )
    parser.add_argument(
        "--refresh",
        action="store_true",
        help="Force refreshing TLE from CelesTrak network",
    )
    parser.add_argument(
        "--all",
        action="store_true",
        help="Display all passes, including daylight and eclipsed passes",
    )
    parser.add_argument(
        "--json",
        action="store_true",
        help="Output results in JSON format",
    )
    parser.add_argument(
        "--ics",
        type=str,
        default=None,
        metavar="PATH",
        help="Export visible passes to an .ics calendar file",
    )
    parser.add_argument(
        "--weather",
        action="store_true",
        help="Annotate passes with Open-Meteo cloud cover (requires network)",
    )
    parser.add_argument(
        "--list-cities",
        action="store_true",
        help="List built-in observer cities and exit",
    )
    parser.add_argument(
        "--list-sats",
        action="store_true",
        help="List curated satellites and exit",
    )
    parser.add_argument(
        "--cache-dir",
        type=str,
        default=None,
        help="Custom directory for caching TLE data",
    )

    args = parser.parse_args(argv)

    if args.list_cities:
        for c in list_cities():
            print(f"{c.name:<20} {c.country:<18} {c.lat:>9.4f}, {c.lon:>10.4f}  {c.tz}")
        return 0

    if args.list_sats:
        for s in list_satellites():
            print(f"{s.key:<10} NORAD {s.norad_id:<6} {s.name:<16} {s.description}")
        return 0

    lat, lon, tz_name, obs_label = _resolve_observer(args)
    specs = _resolve_satellites(args.sat)

    now = datetime.now(timezone.utc)

    # 1. Fetch TLEs and compute passes per satellite
    all_passes: List[PassRecord] = []
    tle_sources: List[str] = []
    first_err: Optional[Exception] = None
    for spec in specs:
        tle, err = _get_tle(spec, args.cache_dir, args.refresh)
        if tle is None:
            sys.stderr.write(f"Warning: {spec.name}: {err}\n")
            first_err = first_err or err
            continue
        tle_sources.append(f"{tle.name}:{tle.source}")
        predictor = PassPredictor(line1=tle.line1, line2=tle.line2, name=tle.name)
        all_passes.extend(predictor.compute_passes(
            lat=lat, lon=lon, days=args.days, start_time=now,
            min_altitude=args.min_alt, max_sun_altitude=args.max_sun_alt,
            filter_visible_only=False,
        ))

    if not all_passes and first_err is not None:
        return 1

    all_passes.sort(key=lambda p: p.rise_time)
    visible_passes = [p for p in all_passes if p.is_visible]

    # Optional weather annotation
    cloud_map: Optional[Dict[int, Optional[int]]] = None
    cloud_by_time: Dict[datetime, Optional[int]] = {}
    if args.weather:
        shown = all_passes if args.all else visible_passes
        cloud_by_time = fetch_cloud_cover(lat, lon, [p.culminate_time for p in shown])
        cloud_map = {id(p): cloud_by_time.get(p.culminate_time) for p in shown}

    sat_label = " + ".join(s.name for s in specs) if len(specs) > 1 else specs[0].name

    # 2. ICS export
    if args.ics:
        ics_text = export_passes_ics(
            visible_passes, observer_label=obs_label,
            tz_name=tz_name, reminder_minutes=10,
        )
        Path(args.ics).write_text(ics_text, encoding="utf-8")
        print(f"Wrote {len(visible_passes)} visible pass(es) to {args.ics}", file=sys.stderr if args.json else sys.stdout)

    # 3. JSON output mode
    if args.json:
        data = {
            "satellite": sat_label,
            "satellites": [s.name for s in specs],
            "tle_source": ";".join(tle_sources),
            "observer": {
                "latitude": lat,
                "longitude": lon,
                "timezone": tz_name,
            },
            "parameters": {
                "days": args.days,
                "min_altitude": args.min_alt,
                "max_sun_altitude": args.max_sun_alt,
            },
            "total_overhead_passes": len(all_passes),
            "visible_passes_count": len(visible_passes),
            "passes": [
                {
                    "satellite": p.satellite_name,
                    "local_time": p.local_culminate_time(tz_name).isoformat(),
                    "rise_time": p.local_rise_time(tz_name).isoformat(),
                    "set_time": p.local_set_time(tz_name).isoformat(),
                    "rise_compass": p.rise_compass,
                    "rise_azimuth": round(p.rise_azimuth, 1),
                    "max_altitude": round(p.max_altitude, 1),
                    "quality": p.quality,
                    "set_compass": p.set_compass,
                    "set_azimuth": round(p.set_azimuth, 1),
                    "duration_seconds": round(p.duration_seconds),
                    "duration_formatted": p.duration_formatted,
                    "sun_altitude": round(p.sun_altitude_culmination, 1),
                    "is_sunlit": p.is_sunlit,
                    "is_visible": p.is_visible,
                    "cloud_cover": (cloud_by_time.get(p.culminate_time)
                                    if args.weather else None),
                }
                for p in (all_passes if args.all else visible_passes)
            ],
        }
        print(json.dumps(data, indent=2))
        return 0

    # 4. Human-readable CLI output
    coords = format_coordinates(lat, lon)
    print(f"============================================================")
    print(f" SkyPass - Visible Satellite Pass Predictor")
    print(f" Target: {sat_label} | TLE: {'; '.join(tle_sources)}")
    print(f" Observer: {coords} | {obs_label} | Window: {args.days} days")
    print(f"============================================================\n")

    if args.all:
        print(f"Total overhead passes detected (alt > {args.min_alt}°): {len(all_passes)}\n")
        print(format_all_passes_table(all_passes, tz_name))
        return 0

    if visible_passes:
        print(f"Found {len(visible_passes)} VISIBLE pass(es) over the next {args.days} days:\n")
        print(format_table(visible_passes, tz_name, cloud=cloud_map))
    else:
        print(f"No visible passes found in the next {args.days} days.")
        print(f"({len(all_passes)} overhead passes computed: daytime passes washed out by sun; night passes eclipsed in Earth's shadow)\n")

        # Automatically look ahead to find the next visible pass
        print("Looking ahead for the next visible pass...")
        upcoming: List[PassRecord] = []
        for spec in specs:
            tle, err = _get_tle(spec, args.cache_dir, args.refresh)
            if tle is None:
                continue
            predictor = PassPredictor(line1=tle.line1, line2=tle.line2, name=tle.name)
            upcoming.extend(predictor.compute_passes(
                lat=lat, lon=lon, days=30, start_time=now,
                min_altitude=args.min_alt, max_sun_altitude=args.max_sun_alt,
                filter_visible_only=True,
            ))
        upcoming.sort(key=lambda p: p.rise_time)
        if upcoming:
            print(f"Next upcoming visible pass:\n")
            print(format_table(upcoming[:1], tz_name))
        else:
            print("No visible passes found in the next 30 days.")

    return 0


if __name__ == "__main__":
    sys.exit(main())
