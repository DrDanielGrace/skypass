"""End-to-end tests for PassPredictor and solar ephemeris."""

from datetime import datetime, timedelta, timezone
from skyfield.api import load
from skyfield.positionlib import ICRF
from skypass.predictor import PassPredictor
from skypass.sun import AnalyticalSolarEphemeris, sun_altitude_at_observer, sun_gcrs_position_au

SAMPLE_TLE_LINE1 = "1 25544U 98067A   26322.88247297  .00013130  00000+0  24193-3 0  9991"
SAMPLE_TLE_LINE2 = "2 25544  51.6316 254.5600 0007402  41.0373 319.1171 15.49470553595732"


class TestPassPredictor:
    """Test full orbit propagation pass prediction over geographical coordinates."""

    def test_compute_all_passes_for_lagos(self):
        predictor = PassPredictor(SAMPLE_TLE_LINE1, SAMPLE_TLE_LINE2, "ISS (ZARYA)")
        start = datetime(2026, 11, 19, 0, 0, 0, tzinfo=timezone.utc)

        # Compute all passes (including daytime and eclipsed) over 7 days
        all_passes = predictor.compute_passes(
            lat=6.5244,
            lon=3.3792,
            days=7,
            start_time=start,
            min_altitude=10.0,
            filter_visible_only=False,
        )

        assert len(all_passes) > 0
        for p in all_passes:
            assert p.max_altitude >= 10.0
            assert p.duration_seconds > 0
            assert p.rise_compass in [
                "N", "NNE", "NE", "ENE", "E", "ESE", "SE", "SSE",
                "S", "SSW", "SW", "WSW", "W", "WNW", "NW", "NNW"
            ]
            assert p.set_compass in [
                "N", "NNE", "NE", "ENE", "E", "ESE", "SE", "SSE",
                "S", "SSW", "SW", "WSW", "W", "WNW", "NW", "NNW"
            ]
            local_wat = p.local_culminate_time("Africa/Lagos")
            assert local_wat.tzinfo is not None

    def test_compute_visible_pass_in_extended_window(self):
        predictor = PassPredictor(SAMPLE_TLE_LINE1, SAMPLE_TLE_LINE2, "ISS (ZARYA)")
        start = datetime(2026, 11, 19, 0, 0, 0, tzinfo=timezone.utc)

        # Extended 20 days window finds the December visible passes
        visible_passes = predictor.compute_passes(
            lat=6.5244,
            lon=3.3792,
            days=20,
            start_time=start,
            filter_visible_only=True,
        )

        assert len(visible_passes) >= 1
        first_vis = visible_passes[0]
        assert first_vis.is_visible is True
        assert first_vis.is_sunlit is True
        assert first_vis.sun_altitude_culmination <= -6.0
        assert first_vis.max_altitude >= 10.0

    def test_visibility_uses_illumination_at_reported_time(self, monkeypatch):
        predictor = PassPredictor(SAMPLE_TLE_LINE1, SAMPLE_TLE_LINE2)
        start = datetime(2026, 11, 19, tzinfo=timezone.utc)
        inputs = {"lat": 6.5244, "lon": 3.3792, "days": 1,
                  "start_time": start, "filter_visible_only": False}
        first = predictor.compute_passes(**inputs)[0]
        monkeypatch.setattr("skypass.predictor.sun_altitude_at_observer", lambda *_: -30.0)
        monkeypatch.setattr(ICRF, "is_sunlit",
                            lambda position, _: position.t.utc_datetime() != first.culminate_time)
        eclipse = predictor.compute_passes(**inputs)[0]
        assert eclipse.culminate_time == first.culminate_time
        assert eclipse.sun_altitude_culmination == -30.0
        assert eclipse.is_sunlit is False
        assert eclipse.is_visible is False

    def test_partial_passes_are_kept_at_both_window_edges(self):
        predictor = PassPredictor(SAMPLE_TLE_LINE1, SAMPLE_TLE_LINE2)
        inputs = {"lat": 6.5244, "lon": 3.3792, "days": 1, "filter_visible_only": False}
        start = datetime(2026, 11, 19, tzinfo=timezone.utc)
        full = predictor.compute_passes(start_time=start, **inputs)[0]

        start = full.culminate_time + timedelta(seconds=30)
        clipped_start = predictor.compute_passes(start_time=start, **inputs)[0]
        assert clipped_start.starts_before_window and not clipped_start.ends_after_window
        assert abs(clipped_start.rise_time - start) < timedelta(milliseconds=1)
        assert clipped_start.culminate_time == clipped_start.rise_time
        assert abs(clipped_start.set_time - full.set_time) < timedelta(seconds=2)

        end = full.culminate_time - timedelta(seconds=30)
        clipped_end = predictor.compute_passes(start_time=end - timedelta(days=1), **inputs)[-1]
        assert clipped_end.ends_after_window and not clipped_end.starts_before_window
        assert abs(clipped_end.set_time - end) < timedelta(milliseconds=1)
        assert clipped_end.culminate_time == clipped_end.set_time
        assert abs(clipped_end.rise_time - full.rise_time) < timedelta(seconds=2)


class TestSolarCalculations:
    """Test analytical solar calculations."""

    def test_sun_gcrs_position(self):
        ts = load.timescale()
        t = ts.utc(2026, 6, 21, 12, 0, 0)  # Summer solstice
        pos = sun_gcrs_position_au(t)
        # Distance should be ~1.016 AU near aphelion
        distance = (pos[0] ** 2 + pos[1] ** 2 + pos[2] ** 2) ** 0.5
        assert 0.98 < distance < 1.03

    def test_sun_altitude_equator_noon(self):
        from skyfield.api import wgs84
        ts = load.timescale()
        # Equinox noon at (0, 0)
        t_noon = ts.utc(2026, 3, 20, 12, 0, 0)
        topos = wgs84.latlon(0.0, 0.0)
        alt = sun_altitude_at_observer(topos, t_noon)
        assert 80.0 < alt <= 90.0

    def test_solar_ephemeris_indexing(self):
        eph = AnalyticalSolarEphemeris()
        sun = eph["sun"]
        earth = eph["earth"]
        diff = sun - earth
        ts = load.timescale()
        t = ts.now()
        res = diff.at(t)
        assert hasattr(res.xyz, "m")
        assert hasattr(res.xyz, "au")
        assert hasattr(res.xyz, "km")
