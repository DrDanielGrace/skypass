"""Unit tests for optical satellite visibility filtering."""

from skypass.predictor import evaluate_visibility


class TestVisibilityFilter:
    """Test the physical criteria required for a satellite pass to be visible."""

    def test_ideal_visible_pass(self):
        # High elevation (45 deg), deep twilight (sun -18 deg), fully sunlit
        assert evaluate_visibility(
            max_altitude=45.0,
            sun_altitude=-18.0,
            is_sunlit=True,
            min_altitude=10.0,
            max_sun_altitude=-6.0,
        ) is True

    def test_daytime_pass_invisible(self):
        # High elevation, sunlit, but Sun is above the horizon (+30 deg)
        assert evaluate_visibility(
            max_altitude=75.0,
            sun_altitude=30.0,
            is_sunlit=True,
            min_altitude=10.0,
            max_sun_altitude=-6.0,
        ) is False

    def test_civil_twilight_boundary(self):
        # Exactly at civil twilight boundary (-6.0 deg)
        assert evaluate_visibility(
            max_altitude=30.0,
            sun_altitude=-6.0,
            is_sunlit=True,
            max_sun_altitude=-6.0,
        ) is True

        # Just above twilight threshold (-5.9 deg) -> sky too bright
        assert evaluate_visibility(
            max_altitude=30.0,
            sun_altitude=-5.9,
            is_sunlit=True,
            max_sun_altitude=-6.0,
        ) is False

    def test_eclipsed_pass_invisible(self):
        # Middle of the night (Sun at -50 deg), but ISS is eclipsed in Earth's shadow
        assert evaluate_visibility(
            max_altitude=65.0,
            sun_altitude=-50.0,
            is_sunlit=False,
            min_altitude=10.0,
            max_sun_altitude=-6.0,
        ) is False

    def test_low_altitude_invisible(self):
        # Dark sky and sunlit, but satellite only reaches 8 deg (below 10 deg horizon threshold)
        assert evaluate_visibility(
            max_altitude=8.0,
            sun_altitude=-20.0,
            is_sunlit=True,
            min_altitude=10.0,
            max_sun_altitude=-6.0,
        ) is False

    def test_exact_minimum_altitude_threshold(self):
        assert evaluate_visibility(
            max_altitude=10.0,
            sun_altitude=-12.0,
            is_sunlit=True,
            min_altitude=10.0,
        ) is True

    def test_custom_thresholds(self):
        # Custom min altitude of 20 deg, custom sun altitude of -12 deg (nautical twilight)
        assert evaluate_visibility(
            max_altitude=25.0,
            sun_altitude=-13.0,
            is_sunlit=True,
            min_altitude=20.0,
            max_sun_altitude=-12.0,
        ) is True

        assert evaluate_visibility(
            max_altitude=15.0,
            sun_altitude=-13.0,
            is_sunlit=True,
            min_altitude=20.0,
            max_sun_altitude=-12.0,
        ) is False
