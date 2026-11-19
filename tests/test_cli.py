"""Tests for the SkyPass CLI."""

import json
from unittest.mock import MagicMock, patch
from skypass.cli import main
from tests.test_tle_cache import SAMPLE_TLE_3LINE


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
