"""Command line interface for SkyPass."""

import argparse
from datetime import datetime, timedelta, timezone
import json
import sys
from typing import List
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from skypass.predictor import PassPredictor, PassRecord
from skypass.tle import MAX_TLE_AGE_DAYS, TLECache, TLEError


def _duration_label(record: PassRecord) -> str:
    partial = record.starts_before_window or record.ends_after_window
    return record.duration_formatted + ("*" if partial else "")


def _append_partial_legend(rows: List[str], passes: List[PassRecord]) -> None:
    if any(p.starts_before_window or p.ends_after_window for p in passes):
        rows.append("* Pass clipped to the prediction window.")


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
            f"{_duration_label(p):<10}"
        )
    _append_partial_legend(rows, passes)
    return "\n".join(rows)


def format_all_passes_table(
    passes: List[PassRecord], tz_name: str, max_sun_altitude: float
) -> str:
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
        elif p.sun_altitude_culmination > max_sun_altitude:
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
            f"{_duration_label(p):<10} "
            f"{status:<15}"
        )
    _append_partial_legend(rows, passes)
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
        "--allow-stale-tle",
        action="store_true",
        help=f"Use orbital elements older than {MAX_TLE_AGE_DAYS} days despite reduced accuracy",
    )
    parser.add_argument(
        "--look-ahead-days",
        type=int,
        default=0,
        help="Extra days to search after an empty visible-pass window (text mode only; default: 0)",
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

    for flag, value, minimum, maximum in (
        ("--lat", args.lat, -90, 90),
        ("--lon", args.lon, -180, 180),
        ("--min-alt", args.min_alt, -90, 90),
        ("--max-sun-alt", args.max_sun_alt, -90, 90),
    ):
        if not minimum <= value <= maximum:
            parser.error(f"{flag} must be between {minimum} and {maximum} degrees")
    if args.days < 1:
        parser.error("--days must be at least 1")
    if args.look_ahead_days < 0:
        parser.error("--look-ahead-days cannot be negative")
    if args.look_ahead_days and (args.all or args.json):
        parser.error("--look-ahead-days requires visible-pass text output")
    try:
        ZoneInfo(args.tz)
    except (ZoneInfoNotFoundError, ValueError):
        parser.error(f"unknown time zone: {args.tz}")
    now = datetime.now(timezone.utc)
    try:
        look_ahead_start = now + timedelta(days=args.days)
        look_ahead_start + timedelta(days=args.look_ahead_days)
    except OverflowError:
        parser.error("prediction window exceeds the supported date range")

    # 1. Fetch or load cached TLE
    cache = TLECache(cache_dir=args.cache_dir)
    try:
        tle = cache.get_tle(force_refresh=args.refresh, allow_stale=args.allow_stale_tle)
    except TLEError as err:
        sys.stderr.write(f"Error fetching TLE: {err}\n")
        return 1

    # 2. Initialize predictor
    predictor = PassPredictor(
        line1=tle.line1,
        line2=tle.line2,
        name=tle.name,
    )

    tle_age_days = (now - tle.epoch).total_seconds() / 86400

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
            "tle_epoch": tle.epoch.isoformat(),
            "tle_age_days": round(tle_age_days, 2),
            "tle_is_stale": tle.is_stale,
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
                    "starts_before_window": p.starts_before_window,
                    "ends_after_window": p.ends_after_window,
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
    print(f" Orbital epoch: {tle.epoch:%Y-%m-%d %H:%M UTC} ({tle_age_days:.1f} days old)")
    print(f" Observer: {args.lat:.4f}°N, {args.lon:.4f}°E | Window: {args.days} days")
    print(f"============================================================\n")

    if args.all:
        print(f"Total overhead passes detected (alt > {args.min_alt}°): {len(all_passes)}\n")
        print(format_all_passes_table(all_passes, args.tz, args.max_sun_alt))
        return 0

    if visible_passes:
        print(f"Found {len(visible_passes)} VISIBLE pass(es) over the next {args.days} days:\n")
        print(format_table(visible_passes, args.tz))
    else:
        print(f"No visible passes found in the next {args.days} days.")
        print(f"({len(all_passes)} overhead passes computed)\n")

        if args.look_ahead_days:
            print(f"Looking ahead for {args.look_ahead_days} more day(s)...")
            extended_passes = predictor.compute_passes(
                lat=args.lat,
                lon=args.lon,
                days=args.look_ahead_days,
                start_time=look_ahead_start,
                min_altitude=args.min_alt,
                max_sun_altitude=args.max_sun_alt,
                filter_visible_only=True,
            )
            if extended_passes:
                print("Next upcoming visible pass:\n")
                print(format_table(extended_passes[:1], args.tz))
            else:
                print("No visible passes found in the additional window.")

    return 0


if __name__ == "__main__":
    sys.exit(main())
