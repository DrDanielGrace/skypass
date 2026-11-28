"""Tests for the SkyPass CLI."""

from datetime import datetime, timedelta
import json
from types import SimpleNamespace
from unittest.mock import MagicMock, patch
import pytest
from skypass.cli import main
from tests.test_tle_cache import SAMPLE_EPOCH, SAMPLE_TLE_3LINE, tle_clock


@pytest.fixture(autouse=True)
def cli_clock():
    with patch("skypass.cli.datetime", wraps=datetime) as clock:
        clock.now.return_value = SAMPLE_EPOCH + timedelta(days=1)
        yield clock


class TestCLI:
    """Test CLI commands and flags."""

    @patch("requests.get")
    def test_cli_default_run(self, mock_get, capsys, tmp_path):
        mock_resp = MagicMock()
        mock_resp.status_code = 200
        mock_resp.text = SAMPLE_TLE_3LINE
        mock_resp.headers = {"ETag": '"test-etag"'}
        mock_get.return_value = mock_resp

        code = main(["--lat", "6.5244", "--lon", "3.3792", "--days", "7", "--cache-dir", str(tmp_path)])
        assert code == 0
        captured = capsys.readouterr().out
        assert "SkyPass - Visible Satellite Pass Predictor" in captured
        assert "ISS (ZARYA)" in captured

    @patch("requests.get")
    def test_cli_json_output(self, mock_get, capsys, tmp_path):
        mock_resp = MagicMock()
        mock_resp.status_code = 200
        mock_resp.text = SAMPLE_TLE_3LINE
        mock_resp.headers = {"ETag": '"test-etag"'}
        mock_get.return_value = mock_resp

        code = main([
            "--lat", "6.5244",
            "--lon", "3.3792",
            "--days", "7",
            "--json",
            "--cache-dir", str(tmp_path),
        ])
        assert code == 0
        captured = capsys.readouterr().out
        data = json.loads(captured)
        assert data["satellite"] == "ISS (ZARYA)"
        assert data["observer"]["latitude"] == 6.5244
        assert "passes" in data
        assert data["tle_epoch"] == SAMPLE_EPOCH.isoformat()
        assert data["tle_age_days"] == 1.0
        assert data["tle_is_stale"] is False

    @patch("requests.get")
    def test_cli_all_flag(self, mock_get, capsys, tmp_path):
        mock_resp = MagicMock()
        mock_resp.status_code = 200
        mock_resp.text = SAMPLE_TLE_3LINE
        mock_resp.headers = {"ETag": '"test-etag"'}
        mock_get.return_value = mock_resp

        code = main([
            "--lat", "6.5244",
            "--lon", "3.3792",
            "--days", "3",
            "--all",
            "--cache-dir", str(tmp_path),
        ])
        assert code == 0
        captured = capsys.readouterr().out
        assert "Total overhead passes detected" in captured
        assert "Status" in captured

    @patch("requests.get")
    @patch("skypass.cli.PassPredictor.compute_passes")
    def test_custom_twilight_diagnostic(self, compute, mock_get, capsys, tmp_path):
        mock_get.return_value = MagicMock(status_code=200, text=SAMPLE_TLE_3LINE, headers={})
        compute.return_value = [SimpleNamespace(
            local_culminate_time=lambda _: SAMPLE_EPOCH,
            max_altitude=35.0, sun_altitude_culmination=-9.0, is_visible=False, is_sunlit=True,
            rise_compass="N", set_compass="S", duration_formatted="3m 00s",
            starts_before_window=True, ends_after_window=False,
        )]
        assert main(["--all", "--max-sun-alt", "-12", "--cache-dir", str(tmp_path)]) == 0
        output = capsys.readouterr().out
        assert "Day (-9°)" in output
        assert "Low Alt" not in output
        assert "3m 00s*" in output and "Pass clipped to the prediction window." in output

    @pytest.mark.parametrize("extra_days", [0, 4])
    @patch("requests.get")
    @patch("skypass.cli.PassPredictor.compute_passes", return_value=[])
    def test_look_ahead_is_opt_in_and_extends_from_end(self, compute, mock_get,
                                                      extra_days, capsys, tmp_path):
        mock_get.return_value = MagicMock(status_code=200, text=SAMPLE_TLE_3LINE, headers={})
        args = ["--days", "7", "--cache-dir", str(tmp_path)]
        if extra_days:
            args += ["--look-ahead-days", str(extra_days)]
        assert main(args) == 0
        assert compute.call_count == 1 + bool(extra_days)
        if extra_days:
            initial, following = (call.kwargs for call in compute.call_args_list)
            assert following["start_time"] == initial["start_time"] + timedelta(days=7)
            assert following["days"] == extra_days
        assert ("Looking ahead" in capsys.readouterr().out) is bool(extra_days)

    @pytest.mark.parametrize("args", [
        ["--tz", "Not/AZone"], ["--lat", "nan"], ["--lon", "181"], ["--days", "0"],
        ["--min-alt", "91"], ["--max-sun-alt", "-91"], ["--look-ahead-days", "-1"],
        ["--days", "1000000000"], ["--json", "--look-ahead-days", "1"],
    ])
    @patch("skypass.cli.TLECache")
    def test_invalid_inputs_fail_before_accessing_tle_cache(self, cache, args):
        with pytest.raises(SystemExit) as err:
            main(args)
        assert err.value.code == 2
        cache.assert_not_called()
