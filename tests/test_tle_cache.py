"""Unit tests for TLE downloading, 24-hour caching, and offline fallback."""

from datetime import datetime, timezone
import json
from pathlib import Path
import time
from unittest.mock import MagicMock, patch
import pytest

from skypass.tle import (
    DEFAULT_CACHE_TTL_SECONDS,
    TLECache,
    TLEDownloadError,
    TLERecord,
    TLEValidationError,
    parse_tle_text,
)

SAMPLE_TLE_2LINE = (
    "1 25544U 98067A   26322.88247297  .00013130  00000+0  24193-3 0  9991\n"
    "2 25544  51.6316 254.5600 0007402  41.0373 319.1171 15.49470553595732\n"
)

SAMPLE_TLE_3LINE = (
    "ISS (ZARYA)\n"
    "1 25544U 98067A   26322.88247297  .00013130  00000+0  24193-3 0  9991\n"
    "2 25544  51.6316 254.5600 0007402  41.0373 319.1171 15.49470553595732\n"
)
SAMPLE_EPOCH = datetime(2026, 11, 18, 21, 10, 45, 664608, tzinfo=timezone.utc)


@pytest.fixture(autouse=True)
def tle_clock():
    with patch("skypass.tle.time", wraps=time) as clock:
        clock.time.return_value = SAMPLE_EPOCH.timestamp() + 86400
        yield clock


def with_checksum(line):
    checksum = sum(int(c) if c.isdigit() else c == "-" for c in line[:-1]) % 10
    return f"{line[:-1]}{checksum}"


class TestParseTLEText:
    """Test TLE line parsing and validation."""

    def test_parse_3line(self):
        name, l1, l2 = parse_tle_text(SAMPLE_TLE_3LINE)
        assert name == "ISS (ZARYA)"
        assert l1.startswith("1 25544U")
        assert l2.startswith("2 25544")

    def test_parse_2line(self):
        name, l1, l2 = parse_tle_text(SAMPLE_TLE_2LINE)
        assert name == "ISS (ZARYA)"
        assert l1.startswith("1 25544U")
        assert l2.startswith("2 25544")

    def test_invalid_line_count(self):
        with pytest.raises(TLEValidationError):
            parse_tle_text("Just one line\n")

    def test_corrupt_line_prefixes(self):
        with pytest.raises(TLEValidationError):
            parse_tle_text("ISS\n3 25544\n4 25544")

    def test_invalid_structure_with_valid_prefixes(self):
        with pytest.raises(TLEValidationError, match="structure"):
            parse_tle_text("1 25544\n2 25544")

    def test_invalid_checksum(self):
        line1, line2 = SAMPLE_TLE_2LINE.splitlines()
        with pytest.raises(TLEValidationError, match="checksum"):
            parse_tle_text(f"{line1[:-1]}0\n{line2}")

    def test_mismatched_catalog_ids_with_valid_checksums(self):
        line1, line2 = SAMPLE_TLE_2LINE.splitlines()
        line2 = with_checksum(line2.replace("25544", "25545", 1))
        with pytest.raises(TLEValidationError, match="catalog IDs"):
            parse_tle_text(f"{line1}\n{line2}")


class TestTLECache:
    """Test caching, TTL expiry, conditional HTTP headers, and offline fallback."""

    def test_cache_miss_downloads_and_caches(self, tmp_path: Path):
        cache = TLECache(cache_dir=tmp_path)
        mock_resp = MagicMock()
        mock_resp.status_code = 200
        mock_resp.text = SAMPLE_TLE_3LINE
        mock_resp.headers = {"ETag": '"abc123etag"', "Last-Modified": "Wed, 19 Nov 2026 08:00:00 GMT"}

        with patch("requests.get", return_value=mock_resp) as mock_get:
            tle = cache.get_tle()

            assert tle.source == "network"
            assert tle.is_stale is False
            assert tle.name == "ISS (ZARYA)"
            assert mock_get.called

            # Verify files were created on disk
            assert cache.tle_file.exists()
            assert cache.meta_file.exists()

            meta = json.loads(cache.meta_file.read_text())
            assert meta["etag"] == '"abc123etag"'
            assert meta["last_modified"] == "Wed, 19 Nov 2026 08:00:00 GMT"

    def test_cache_hit_within_24h_avoids_network(self, tmp_path: Path):
        cache = TLECache(cache_dir=tmp_path)
        # Prepopulate cache
        cache.write_cache(SAMPLE_TLE_3LINE, etag='"etag1"')

        with patch("requests.get") as mock_get:
            tle = cache.get_tle()

            assert tle.source == "cache"
            assert tle.is_stale is False
            assert mock_get.call_count == 0

    def test_expired_cache_sends_conditional_get_and_handles_304(self, tmp_path: Path):
        cache = TLECache(cache_dir=tmp_path, ttl_seconds=10)
        cache.write_cache(SAMPLE_TLE_3LINE, etag='"my-etag"', last_modified="Mon, 10 Nov 2026 00:00:00 GMT")

        # Age the metadata by 20 seconds
        meta = cache.read_meta()
        meta["cached_at"] -= 20
        cache.meta_file.write_text(json.dumps(meta))

        mock_resp = MagicMock()
        mock_resp.status_code = 304  # Not Modified

        with patch("requests.get", return_value=mock_resp) as mock_get:
            tle = cache.get_tle()

            assert mock_get.called
            sent_headers = mock_get.call_args[1]["headers"]
            assert sent_headers["If-None-Match"] == '"my-etag"'
            assert sent_headers["If-Modified-Since"] == "Mon, 10 Nov 2026 00:00:00 GMT"
            assert tle.source == "revalidated_304"
            assert tle.is_stale is False

    def test_offline_fallback_on_network_error(self, tmp_path: Path):
        cache = TLECache(cache_dir=tmp_path, ttl_seconds=1)
        cache.write_cache(SAMPLE_TLE_3LINE)

        # Force cache to appear expired
        meta = cache.read_meta()
        meta["cached_at"] -= 100
        cache.meta_file.write_text(json.dumps(meta))

        # Network throws connection error
        with patch("requests.get", side_effect=Exception("Connection refused")):
            tle = cache.get_tle()

            assert tle.source == "stale_cache_fallback"
            assert tle.is_stale is True
            assert tle.name == "ISS (ZARYA)"

    def test_network_failure_without_cache_raises_error(self, tmp_path: Path):
        cache = TLECache(cache_dir=tmp_path)
        with patch("requests.get", side_effect=Exception("Network down")):
            with pytest.raises(TLEDownloadError):
                cache.get_tle()

    def test_force_refresh_bypasses_fresh_cache(self, tmp_path: Path):
        cache = TLECache(cache_dir=tmp_path)
        cache.write_cache(SAMPLE_TLE_3LINE)

        name, line1, line2 = SAMPLE_TLE_3LINE.splitlines()
        new_tle = "\n".join((name, with_checksum(line1.replace("24193-3", "25000-3")), line2))
        mock_resp = MagicMock()
        mock_resp.status_code = 200
        mock_resp.text = new_tle
        mock_resp.headers = {"ETag": '"new-etag"'}

        with patch("requests.get", return_value=mock_resp) as mock_get:
            tle = cache.get_tle(force_refresh=True)
            assert mock_get.called
            assert tle.source == "network"
            assert "25000-3" in tle.line1

    @pytest.mark.parametrize("metadata", [[], {"cached_at": "today"}, {"cached_at": float("nan")}])
    def test_bad_metadata_recovers_via_offline_cache(self, tmp_path, metadata):
        cache = TLECache(cache_dir=tmp_path)
        cache.write_cache(SAMPLE_TLE_3LINE)
        cache.meta_file.write_text(json.dumps(metadata))
        with patch("requests.get", side_effect=Exception("Offline")) as mock_get:
            tle = cache.get_tle()
        mock_get.assert_called_once()
        assert tle.source == "stale_cache_fallback"
        assert tle.cached_at == cache.tle_file.stat().st_mtime

    def test_old_epoch_is_rejected_even_when_cache_timestamp_is_fresh(self, tmp_path, tle_clock):
        tle_clock.time.return_value = SAMPLE_EPOCH.timestamp() + 30 * 86400
        cache = TLECache(cache_dir=tmp_path)
        cache.write_cache(SAMPLE_TLE_3LINE)
        with patch("requests.get", side_effect=Exception("Offline")):
            with pytest.raises(TLEValidationError, match="30.0 days old"):
                cache.get_tle()
            tle = cache.get_tle(allow_stale=True)
        assert tle.epoch == SAMPLE_EPOCH
        assert tle.is_stale
