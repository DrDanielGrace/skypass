"""Tests for PassRecord duration formatting and local-time conversion methods."""

from datetime import datetime, timedelta, timezone

from skypass.predictor import PassRecord


def _make_pass(**overrides) -> PassRecord:
    defaults = dict(
        rise_time=datetime(2026, 12, 20, 4, 30, 0, tzinfo=timezone.utc),
        culminate_time=datetime(2026, 12, 20, 4, 33, 0, tzinfo=timezone.utc),
        set_time=datetime(2026, 12, 20, 4, 36, 0, tzinfo=timezone.utc),
        rise_azimuth=290.0,
        rise_compass="WNW",
        max_altitude=62.0,
        culminate_azimuth=210.0,
        culminate_compass="SW",
        set_azimuth=120.0,
        set_compass="SE",
        duration_seconds=360.0,
        sun_altitude_culmination=-15.0,
        is_sunlit=True,
        is_visible=True,
        satellite_name="ISS (ZARYA)",
    )
    defaults.update(overrides)
    return PassRecord(**defaults)


class TestDurationFormatted:
    """Test PassRecord.duration_formatted minute/second rendering."""

    def test_exact_minutes(self):
        assert _make_pass(duration_seconds=360.0).duration_formatted == "6m 00s"

    def test_seconds_rounding(self):
        assert _make_pass(duration_seconds=61.4).duration_formatted == "1m 01s"
        assert _make_pass(duration_seconds=359.6).duration_formatted == "6m 00s"

    def test_rounds_up_across_minute_boundary(self):
        assert _make_pass(duration_seconds=59.9).duration_formatted == "1m 00s"

    def test_zero_duration(self):
        assert _make_pass(duration_seconds=0.0).duration_formatted == "0m 00s"


class TestLocalTimes:
    """Test PassRecord local rise/set/culminate timezone conversion."""

    def test_local_rise_and_set_lagos(self):
        p = _make_pass()
        rise = p.local_rise_time("Africa/Lagos")
        set_time = p.local_set_time("Africa/Lagos")
        # Lagos is UTC+1 year-round: 04:30Z -> 05:30, 04:36Z -> 05:36
        assert rise.tzinfo is not None and set_time.tzinfo is not None
        assert (rise.hour, rise.minute) == (5, 30)
        assert rise.utcoffset() == timedelta(hours=1)
        assert (set_time.hour, set_time.minute) == (5, 36)
        assert set_time.utcoffset() == timedelta(hours=1)

    def test_local_times_non_default_timezone(self):
        p = _make_pass()
        # London is on GMT (UTC+0) in late December
        assert p.local_rise_time("Europe/London").hour == 4
        assert p.local_set_time("Europe/London").replace(tzinfo=None) == datetime(
            2026, 12, 20, 4, 36
        )
        assert p.local_culminate_time("Europe/London").utcoffset() == timedelta(0)
