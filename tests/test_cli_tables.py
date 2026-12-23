"""Tests for CLI table formatting: visible-pass table and all-passes status table."""

from datetime import datetime, timezone

from skypass.cli import format_all_passes_table, format_table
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


class TestFormatTable:
    """Test format_table rendering with and without the cloud-cover column."""

    def test_basic_columns_without_cloud(self):
        table = format_table([_make_pass()], "Africa/Lagos")
        lines = table.splitlines()
        assert "Local Time (Africa/Lagos)" in lines[0]
        assert "Cloud" not in lines[0]
        assert "Quality" in lines[0]
        # Culmination 04:33 UTC is 05:33 in Lagos (UTC+1)
        assert "2026-12-20 05:33:00" in table
        assert "ISS (ZARYA)" in table
        assert "62.0°" in table
        assert "6m 00s" in table
        assert "Excellent" in table
        assert "WNW" in table and "SE" in table

    def test_cloud_column_renders_values(self):
        p = _make_pass()
        table = format_table([p], "Africa/Lagos", cloud={id(p): 42})
        lines = table.splitlines()
        assert "Cloud" in lines[0]
        assert "42%" in lines[2]

    def test_cloud_column_none_renders_placeholder(self):
        p = _make_pass()
        table = format_table([p], "Africa/Lagos", cloud={id(p): None})
        assert table.splitlines()[2].rstrip().endswith("--")

    def test_empty_passes_list_renders_header_only(self):
        table = format_table([], "Africa/Lagos")
        lines = table.splitlines()
        assert len(lines) == 2
        assert lines[1] == "-" * len(lines[0])


class TestFormatAllPassesTable:
    """Test format_all_passes_table optical status column branches."""

    def test_status_visible(self):
        table = format_all_passes_table([_make_pass()], "Africa/Lagos")
        assert "Status" in table.splitlines()[0]
        assert "VISIBLE" in table.splitlines()[2]

    def test_status_daylight(self):
        p = _make_pass(is_visible=False, sun_altitude_culmination=12.3)
        table = format_all_passes_table([p], "Africa/Lagos")
        assert "Day (12°)" in table.splitlines()[2]

    def test_status_eclipsed(self):
        p = _make_pass(
            is_visible=False, sun_altitude_culmination=-10.0, is_sunlit=False
        )
        table = format_all_passes_table([p], "Africa/Lagos")
        assert "Eclipsed" in table.splitlines()[2]

    def test_status_low_altitude(self):
        p = _make_pass(
            is_visible=False, sun_altitude_culmination=-25.0, is_sunlit=True
        )
        table = format_all_passes_table([p], "Africa/Lagos")
        assert "Low Alt" in table.splitlines()[2]
