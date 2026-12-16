"""Tests for satellite catalog and city gazetteer."""

import pytest

from skypass.catalog import (
    SATELLITES,
    SatelliteSpec,
    list_satellites,
    resolve_satellite,
)
from skypass.cities import CITIES, list_cities, resolve_city
from skypass.predictor import PassRecord, format_coordinates
from skypass.tle import TLECache


class TestCatalog:
    def test_curated_satellites_present(self):
        specs = {s.key: s for s in list_satellites()}
        assert specs["iss"].norad_id == 25544
        assert specs["tiangong"].norad_id == 48274
        assert specs["hubble"].norad_id == 20580
        assert specs["noaa19"].norad_id == 33591
        assert specs["noaa20"].norad_id == 43013

    def test_urls_are_celestrak_catnr(self):
        for s in list_satellites():
            assert f"CATNR={s.norad_id}" in s.url
            assert "FORMAT=tle" in s.url

    def test_resolve_alias_case_insensitive(self):
        assert resolve_satellite("ISS").norad_id == 25544
        assert resolve_satellite("Hubble").norad_id == 20580

    def test_resolve_numeric_norad_id(self):
        spec = resolve_satellite("25544")
        assert spec.norad_id == 25544
        spec2 = resolve_satellite("12345")
        assert spec2.norad_id == 12345
        assert "CATNR=12345" in spec2.url

    def test_resolve_unknown_raises(self):
        with pytest.raises(ValueError):
            resolve_satellite("notasatellite")


class TestCities:
    def test_at_least_120_cities(self):
        assert len(CITIES) >= 120

    def test_nigerian_coverage(self):
        names = {c.name for c in list_cities("nigeria")}
        for n in ["Lagos", "Abuja", "Kano", "Ibadan", "Enugu",
                  "Benin City", "Kaduna", "Jos", "Calabar"]:
            assert n in names

    def test_lagos_default(self):
        lagos = resolve_city("lagos")
        assert lagos.country == "Nigeria"
        assert lagos.tz == "Africa/Lagos"
        assert abs(lagos.lat - 6.5244) < 0.01
        assert abs(lagos.lon - 3.3792) < 0.01

    def test_resolve_prefix_and_substring(self):
        assert resolve_city("Nair").name == "Nairobi"
        assert resolve_city("johannes").name == "Johannesburg"
        assert resolve_city("kenya").country == "Kenya"

    def test_resolve_unknown_suggests(self):
        with pytest.raises(ValueError) as exc:
            resolve_city("zzzznotacity")
        assert "Did you mean" in str(exc.value)

    def test_list_cities_region(self):
        africa = list_cities("africa")
        assert any(c.name == "Lagos" for c in africa)
        assert all(c.name not in ("London", "Tokyo") for c in africa)
        assert len(list_cities()) == len(CITIES)


class TestTLEMultiSatellite:
    def test_default_norad_keeps_iss_filenames(self, tmp_path):
        cache = TLECache(cache_dir=tmp_path)
        assert cache.tle_file.name == "iss_tle.txt"
        assert cache.meta_file.name == "iss_tle_meta.json"
        assert "CATNR=25544" in cache.url

    def test_other_norad_uses_id_filenames(self, tmp_path):
        cache = TLECache(cache_dir=tmp_path, norad_id=43013)
        assert cache.tle_file.name == "tle_43013.txt"
        assert cache.meta_file.name == "tle_43013_meta.json"
        assert "CATNR=43013" in cache.url

    def test_explicit_url_overrides(self, tmp_path):
        cache = TLECache(cache_dir=tmp_path, norad_id=43013, url="https://example.com/tle")
        assert cache.url == "https://example.com/tle"


class TestPassRecord2:
    def test_quality_thresholds(self):
        base = dict(
            rise_time=None, culminate_time=None, set_time=None,
            rise_azimuth=0, rise_compass="N", culminate_azimuth=90,
            culminate_compass="E", set_azimuth=180, set_compass="S",
            duration_seconds=300, sun_altitude_culmination=-20,
            is_sunlit=True, is_visible=True,
        )
        assert PassRecord(max_altitude=60, **base).quality == "Excellent"
        assert PassRecord(max_altitude=30, **base).quality == "Good"
        assert PassRecord(max_altitude=15, **base).quality == "Fair"

    def test_satellite_name_default(self):
        base = dict(
            rise_time=None, culminate_time=None, set_time=None,
            rise_azimuth=0, rise_compass="N", max_altitude=40,
            culminate_azimuth=90, culminate_compass="E", set_azimuth=180,
            set_compass="S", duration_seconds=300,
            sun_altitude_culmination=-20, is_sunlit=True, is_visible=True,
        )
        assert PassRecord(**base).satellite_name == "ISS (ZARYA)"


class TestFormatCoordinates:
    def test_north_east(self):
        assert format_coordinates(6.5244, 3.3792) == "6.5244°N, 3.3792°E"

    def test_south_east(self):
        assert format_coordinates(-26.2041, 28.0473) == "26.2041°S, 28.0473°E"

    def test_north_west(self):
        assert format_coordinates(40.7128, -74.0060) == "40.7128°N, 74.0060°W"

    def test_zero_uses_north_east(self):
        assert format_coordinates(0.0, 0.0) == "0.0000°N, 0.0000°E"
