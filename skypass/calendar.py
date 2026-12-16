"""RFC 5545 iCalendar (.ics) export for visible satellite passes."""

import hashlib
from typing import Iterable, List

from skypass.predictor import PassRecord


def _escape_ics(text: str) -> str:
    """Escape text per RFC 5545 section 3.3.11."""
    return (
        text.replace("\\", "\\\\")
        .replace(";", "\\;")
        .replace(",", "\\,")
        .replace("\n", "\\n")
    )


def _fmt_dt(dt) -> str:
    """Format a timezone-aware datetime as UTC ICS DTSTAMP/DTSTART value."""
    from datetime import timezone
    return dt.astimezone(timezone.utc).strftime("%Y%m%dT%H%M%SZ")


def _fold_line(line: str, limit: int = 75) -> List[str]:
    """Fold a content line to 75 octets with CRLF + single-space continuation."""
    out = [line[:limit]]
    rest = line[limit:]
    while rest:
        out.append(" " + rest[: limit - 1])
        rest = rest[limit - 1:]
    return out


def export_passes_ics(
    passes: Iterable[PassRecord],
    observer_label: str,
    tz_name: str,
    reminder_minutes: int = 10,
) -> str:
    """Export visible passes to an RFC 5545 iCalendar string.

    Args:
        passes: Iterable of PassRecord objects (typically visible passes).
        observer_label: Human label for the observer location (e.g. "Lagos, Nigeria").
        tz_name: IANA timezone name used for local-time display in DESCRIPTION.
        reminder_minutes: Minutes before pass rise for the VALARM trigger.

    Returns:
        Complete VCALENDAR text with CRLF line endings.
    """
    passes = list(passes)
    lines: List[str] = [
        "BEGIN:VCALENDAR",
        "VERSION:2.0",
        "PRODID:-//SkyPass//Satellite Passes//EN",
        "CALSCALE:GREGORIAN",
        "METHOD:PUBLISH",
    ]

    for p in passes:
        uid_src = f"skypass:{p.satellite_name}:{_fmt_dt(p.rise_time)}:{observer_label}"
        uid = hashlib.sha256(uid_src.encode("utf-8")).hexdigest()[:24] + "@skypass"
        summary = f"{p.satellite_name} Visible Pass (Max {p.max_altitude:.0f} deg)"
        description = (
            f"Visible pass over {_escape_ics(observer_label)} ({tz_name}). "
            f"Rise {_escape_ics(p.rise_compass)} ({p.rise_azimuth:.0f} deg), "
            f"peak {_escape_ics(p.culminate_compass)} at {p.max_altitude:.0f} deg, "
            f"set {_escape_ics(p.set_compass)} ({p.set_azimuth:.0f} deg). "
            f"Duration {p.duration_formatted}. Quality: {p.quality}."
        )
        lines.append("BEGIN:VEVENT")
        lines.append(f"UID:{uid}")
        lines.append(f"DTSTAMP:{_fmt_dt(p.rise_time)}")
        lines.append(f"DTSTART:{_fmt_dt(p.rise_time)}")
        lines.append(f"DTEND:{_fmt_dt(p.set_time)}")
        lines.append(f"SUMMARY:{_escape_ics(summary)}")
        lines.append(f"DESCRIPTION:{description}")
        lines.append(f"LOCATION:{_escape_ics(observer_label)}")
        lines.append("BEGIN:VALARM")
        lines.append(f"TRIGGER:-PT{int(reminder_minutes)}M")
        lines.append("ACTION:DISPLAY")
        lines.append(f"DESCRIPTION:{_escape_ics(summary)}")
        lines.append("END:VALARM")
        lines.append("END:VEVENT")

    lines.append("END:VCALENDAR")

    folded: List[str] = []
    for line in lines:
        folded.extend(_fold_line(line))
    return "\r\n".join(folded) + "\r\n"
