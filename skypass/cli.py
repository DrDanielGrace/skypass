"""Command line interface for SkyPass."""

import argparse
from datetime import datetime, timezone
import json
import sys
from typing import List

from skypass.predictor import PassPredictor, PassRecord
from skypass.tle import TLECache, TLEError


def format_table(passes: List[PassRecord], tz_name: str) -> str:
    """Format a list of visible passes into a human-readable table."""
    header = (
        f"{'Local Time (' + tz_name + ')':<25} "
        f"{'Rise':<6} "
        f"{'Max Alt':<9} "
        f"{'Set':<6} "
        f"{'Duration':<10}"
    )
    separator = "-" * len(header)
    rows = [header, separator]

    for p in passes:
        local_time_str = p.local_culminate_time(tz_name).strftime("%Y-%m-%d %H:%M:%S %Z")
        alt_str = f"{p.max_altitude:.1f}°"
        rows.append(
            f"{local_time_str:<25} "
            f"{p.rise_compass:<6} "
            f"{alt_str:<9} "
            f"{p.set_compass:<6} "
            f"{p.duration_formatted:<10}"
        )
    return "\n".join(rows)


def format_all_passes_table(passes: List[PassRecord], tz_name: str) -> str:
    """Format all passes with their optical visibility status."""
    header = (
        f"{'Local Time (' + tz_name + ')':<25} "
        f"{'Rise':<6} "
        f"{'Max Alt':<9} "
        f"{'Set':<6} "
        f"{'Duration':<10} "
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
            f"{p.rise_compass:<6} "
            f"{alt_str:<9} "
            f"{p.set_compass:<6} "
            f"{p.duration_formatted:<10} "
            f"{status:<15}"
        )
    return "\n".join(rows)


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(
        prog="skypass",
        description="SkyPass: Offline-first visible satellite pass predictor for Africa and the world.",
    )
    parser.add_argument(
        "--lat",
        type=float,
        default=6.5244,
        help="Observer latitude in degrees (default: 6.5244 for Lagos, Nigeria)",
    )
    parser.add_argument(
        "--lon",
        type=float,
        default=3.3792,
        help="Observer longitude in degrees (default: 3.3792 for Lagos, Nigeria)",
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
        default="Africa/Lagos",
        help="Timezone for output display (default: Africa/Lagos / WAT)",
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
        "--cache-dir",
        type=str,
        default=None,
        help="Custom directory for caching TLE data",
    )

    args = parser.parse_args(argv)

    # 1. Fetch or load cached TLE
    cache = TLECache(cache_dir=args.cache_dir)
    try:
        tle = cache.get_tle(force_refresh=args.refresh)
    except TLEError as err:
        sys.stderr.write(f"Error fetching TLE: {err}\n")
        return 1

    # 2. Initialize predictor
    predictor = PassPredictor(
        line1=tle.line1,
        line2=tle.line2,
        name=tle.name,
    )

    now = datetime.now(timezone.utc)

    # 3. Compute passes
    all_passes = predictor.compute_passes(
        lat=args.lat,
        lon=args.lon,
        days=args.days,
        start_time=now,
        min_altitude=args.min_alt,
        max_sun_altitude=args.max_sun_alt,
        filter_visible_only=False,
    )

    visible_passes = [p for p in all_passes if p.is_visible]

    # JSON output mode
    if args.json:
        data = {
            "satellite": tle.name,
            "tle_source": tle.source,
            "tle_cached_at": tle.cached_at,
            "observer": {
                "latitude": args.lat,
                "longitude": args.lon,
                "timezone": args.tz,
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
                    "local_time": p.local_culminate_time(args.tz).isoformat(),
                    "rise_time": p.local_rise_time(args.tz).isoformat(),
                    "set_time": p.local_set_time(args.tz).isoformat(),
                    "rise_compass": p.rise_compass,
                    "rise_azimuth": round(p.rise_azimuth, 1),
                    "max_altitude": round(p.max_altitude, 1),
                    "set_compass": p.set_compass,
                    "set_azimuth": round(p.set_azimuth, 1),
                    "duration_seconds": round(p.duration_seconds),
                    "duration_formatted": p.duration_formatted,
                    "sun_altitude": round(p.sun_altitude_culmination, 1),
                    "is_sunlit": p.is_sunlit,
                    "is_visible": p.is_visible,
                }
                for p in (all_passes if args.all else visible_passes)
            ],
        }
        print(json.dumps(data, indent=2))
        return 0

    # Human-readable CLI output
    print(f"============================================================")
    print(f" SkyPass - Visible Satellite Pass Predictor")
    print(f" Target: {tle.name} | TLE: {tle.source} ({datetime.fromtimestamp(tle.cached_at, tz=timezone.utc).strftime('%Y-%m-%d %H:%M UTC')})")
    print(f" Observer: {args.lat:.4f}°N, {args.lon:.4f}°E | Window: {args.days} days")
    print(f"============================================================\n")

    if args.all:
        print(f"Total overhead passes detected (alt > {args.min_alt}°): {len(all_passes)}\n")
        print(format_all_passes_table(all_passes, args.tz))
        return 0

    if visible_passes:
        print(f"Found {len(visible_passes)} VISIBLE pass(es) over the next {args.days} days:\n")
        print(format_table(visible_passes, args.tz))
    else:
        print(f"No visible passes found in the next {args.days} days.")
        print(f"({len(all_passes)} overhead passes computed: daytime passes washed out by sun; night passes eclipsed in Earth's shadow)\n")

        # Automatically look ahead to find the next visible pass
        print("Looking ahead for the next visible pass...")
        extended_passes = predictor.compute_passes(
            lat=args.lat,
            lon=args.lon,
            days=30,
            start_time=now,
            min_altitude=args.min_alt,
            max_sun_altitude=args.max_sun_alt,
            filter_visible_only=True,
        )
        if extended_passes:
            print(f"Next upcoming visible pass:\n")
            print(format_table(extended_passes[:1], args.tz))
        else:
            print("No visible passes found in the next 30 days.")

    return 0


if __name__ == "__main__":
    sys.exit(main())
