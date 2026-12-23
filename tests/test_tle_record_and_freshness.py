"""Tests for TLERecord serialization and TLECache metadata/freshness edge paths."""

import os
import time
from pathlib import Path

from skypass.tle import TLECache, TLERecord
from tests.test_tle_cache import SAMPLE_TLE_2LINE, SAMPLE_TLE_3LINE


def _sample_record(**overrides) -> TLERecord:
    line1, line2 = SAMPLE_TLE_2LINE.splitlines()
    defaults = dict(
        name="ISS (ZARYA)",
        line1=line1,
        line2=line2,
        cached_at=1700000000.0,
    )
    defaults.update(overrides)
    return TLERecord(**defaults)


class TestTLERecordAsLines:
    """Test TLERecord.as_lines tuple access."""

    def test_returns_name_and_lines_in_order(self):
        rec = _sample_record()
        name, line1, line2 = rec.as_lines()
        assert name == "ISS (ZARYA)"
        assert line1.startswith("1 25544U")
        assert line2.startswith("2 25544")

    def test_round_trips_record_fields(self):
        rec = _sample_record(
            name="CSS (TIANHE)", is_stale=True, source="stale_cache_fallback"
        )
        assert rec.as_lines() == (rec.name, rec.line1, rec.line2)
        assert rec.is_stale is True
        assert rec.source == "stale_cache_fallback"


class TestReadMeta:
    """Test TLECache.read_meta handling of missing and corrupt metadata."""

    def test_missing_meta_file_returns_empty_dict(self, tmp_path: Path):
        cache = TLECache(cache_dir=tmp_path)
        assert cache.read_meta() == {}

    def test_corrupt_meta_json_returns_empty_dict(self, tmp_path: Path):
        cache = TLECache(cache_dir=tmp_path)
        cache.meta_file.write_text("{not valid json", encoding="utf-8")
        assert cache.read_meta() == {}

    def test_reads_written_metadata(self, tmp_path: Path):
        cache = TLECache(cache_dir=tmp_path)
        cache.write_cache(
            SAMPLE_TLE_3LINE,
            etag='"etag-1"',
            last_modified="Mon, 10 Nov 2026 00:00:00 GMT",
        )
        meta = cache.read_meta()
        assert meta["etag"] == '"etag-1"'
        assert meta["last_modified"] == "Mon, 10 Nov 2026 00:00:00 GMT"
        assert meta["url"] == cache.url


class TestIsCacheFresh:
    """Test TLECache.is_cache_fresh freshness checks and mtime fallback."""

    def test_returns_false_when_no_cached_file(self, tmp_path: Path):
        cache = TLECache(cache_dir=tmp_path)
        assert cache.is_cache_fresh() is False

    def test_falls_back_to_file_mtime_without_meta(self, tmp_path: Path):
        cache = TLECache(cache_dir=tmp_path, ttl_seconds=60)
        cache.tle_file.write_text(SAMPLE_TLE_3LINE, encoding="utf-8")
        # No metadata file: freshness is judged by the TLE file's mtime
        assert cache.is_cache_fresh() is True

    def test_expired_mtime_fallback_reports_stale(self, tmp_path: Path):
        cache = TLECache(cache_dir=tmp_path, ttl_seconds=60)
        cache.tle_file.write_text(SAMPLE_TLE_3LINE, encoding="utf-8")
        old = time.time() - 3600
        os.utime(cache.tle_file, (old, old))
        assert cache.is_cache_fresh() is False
