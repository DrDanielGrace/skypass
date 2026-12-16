"""Tests for ICS calendar export, weather lookup, and new CLI flags."""

from datetime import datetime, timezone
import json
from pathlib import Path
from unittest.mock import MagicMock, patch

import pytest

from skypass.calendar import export_passes_ics
from skypass.cli import main
from skypass.predictor import PassRecord
from skypass.weather import fetch_cloud_cover
from tests.test_tle_cache import SAMPLE_TLE_3LINE


def _sample_pass():
    return PassRecord(
        rise_time=datetime(2026, 12, 20, 4, 30, 0, tzinfo=timezone.utc),
        culminate_time=datetime(2026, 12, 20, 4, 33, 0, tzinfo=timezone.utc),
        set_time=datetime(2026, 12, 20, 4, 36, 0, tzinfo=timezone.utc),
        rise_azimuth=290.0, rise_compass="WNW",
        max_altitude=62.0, culminate_azimuth=210.0, culminate_compass="SW",
        set_azimuth=120.0, set_compass="SE",
        duration_seconds=360.0, sun_altitude_culmination=-15.0,
        is_sunlit=True, is_visible=True, satellite_name="ISS (ZARYA)",
    )


class TestICSExport:
    def test_valid_vcalendar_structure(self):
        ics = export_passes_ics([_sample_pass()], "Lagos, Nigeria", "Africa/Lagos")
        assert ics.startswith("BEGIN:VCALENDAR")
        assert ics.rstrip().endswith("END:VCALENDAR")
        assert "VERSION:2.0" in ics
        assert "BEGIN:VEVENT" in ics and "END:VEVENT" in ics

    def test_event_fields(self):
        ics = export_passes_ics([_sample_pass()], "Lagos, Nigeria", "Africa/Lagos")
        assert "DTSTART:20261220T043000Z" in ics
        assert "DTEND:20261220T043600Z" in ics
        assert "SUMMARY:ISS (ZARYA) Visible Pass (Max 62 deg)" in ics
        assert "TRIGGER:-PT10M" in ics
        assert "BEGIN:VALARM" in ics
        assert "UID:" in ics
        assert "WNW" in ics and "SW" in ics and "SE" in ics

    def test_deterministic_uid(self):
        a = export_passes_ics([_sample_pass()], "Lagos", "Africa/Lagos")
        b = export_passes_ics([_sample_pass()], "Lagos", "Africa/Lagos")
        assert a == b

    def test_custom_reminder(self):
        ics = export_passes_ics([_sample_pass()], "Lagos", "Africa/Lagos",
                               reminder_minutes=30)
        assert "TRIGGER:-PT30M" in ics


class TestWeather:
    def test_returns_empty_on_network_error(self):
        with patch("requests.get", side_effect=Exception("offline")):
            out = fetch_cloud_cover(6.5, 3.4, [datetime.now(timezone.utc)])
        assert out == {}

    def test_maps_hours(self):
        ts = datetime(2026, 12, 20, 4, 33, 0, tzinfo=timezone.utc)
        mock_resp = MagicMock()
        mock_resp.status_code = 200
        mock_resp.json.return_value = {
            "hourly": {"time": ["2026-12-20T04:00"], "cloud_cover": [42]}
        }
        mock_resp.raise_for_status = lambda: None
        with patch("requests.get", return_value=mock_resp):
            out = fetch_cloud_cover(6.5, 3.4, [ts])
        assert out[ts] == 42

    def test_empty_input(self):
        assert fetch_cloud_cover(0, 0, []) == {}


class TestCLINewFlags:
    @patch("requests.get")
    def test_list_cities(self, mock_get, capsys):
        assert main(["--list-cities"]) == 0
        out = capsys.readouterr().out
        assert "Lagos" in out and "Nairobi" in out and "London" in out
        assert mock_get.call_count == 0

    @patch("requests.get")
    def test_list_sats(self, mock_get, capsys):
        assert main(["--list-sats"]) == 0
        out = capsys.readouterr().out
        assert "ISS (ZARYA)" in out and "NOAA 20" in out
        assert mock_get.call_count == 0

    @patch("requests.get")
    def test_city_flag(self, mock_get, capsys, tmp_path):
        mock_resp = MagicMock()
        mock_resp.status_code = 200
        mock_resp.text = SAMPLE_TLE_3LINE
        mock_resp.headers = {}
        mock_get.return_value = mock_resp
        code = main(["--city", "lagos", "--days", "2",
                     "--cache-dir", str(tmp_path)])
        assert code == 0
        assert "Lagos, Nigeria" in capsys.readouterr().out

    @patch("requests.get")
    def test_sat_alias_and_json_quality(self, mock_get, capsys, tmp_path):
        mock_resp = MagicMock()
        mock_resp.status_code = 200
        mock_resp.text = SAMPLE_TLE_3LINE
        mock_resp.headers = {}
        mock_get.return_value = mock_resp
        code = main(["--city", "lagos", "--sat", "iss", "--days", "7",
                     "--json", "--cache-dir", str(tmp_path)])
        assert code == 0
        data = json.loads(capsys.readouterr().out)
        assert data["satellite"] == "ISS (ZARYA)"
        if data["passes"]:
            assert "quality" in data["passes"][0]
            assert "satellite" in data["passes"][0]

    @patch("requests.get")
    def test_ics_export(self, mock_get, capsys, tmp_path):
        mock_resp = MagicMock()
        mock_resp.status_code = 200
        mock_resp.text = SAMPLE_TLE_3LINE
        mock_resp.headers = {}
        mock_get.return_value = mock_resp
        ics_path = tmp_path / "out.ics"
        code = main(["--city", "lagos", "--days", "7",
                     "--ics", str(ics_path), "--cache-dir", str(tmp_path)])
        assert code == 0
        assert ics_path.exists()
        assert ics_path.read_text().startswith("BEGIN:VCALENDAR")

    @patch("requests.get")
    def test_sat_all_merges(self, mock_get, capsys, tmp_path):
        mock_resp = MagicMock()
        mock_resp.status_code = 200
        mock_resp.text = SAMPLE_TLE_3LINE
        mock_resp.headers = {}
        mock_get.return_value = mock_resp
        code = main(["--city", "lagos", "--sat", "all", "--days", "2",
                     "--json", "--cache-dir", str(tmp_path)])
        assert code == 0
        data = json.loads(capsys.readouterr().out)
        assert len(data["satellites"]) == 5
