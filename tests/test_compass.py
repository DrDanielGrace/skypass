"""Unit tests for compass direction conversion."""

import pytest
from skypass.compass import azimuth_to_compass


class TestAzimuthToCompass:
    """Test azimuth to compass conversion for 16-point and 8-point compasses."""

    def test_cardinal_directions_16(self):
        assert azimuth_to_compass(0.0) == "N"
        assert azimuth_to_compass(90.0) == "E"
        assert azimuth_to_compass(180.0) == "S"
        assert azimuth_to_compass(270.0) == "W"

    def test_intercardinal_directions_16(self):
        assert azimuth_to_compass(45.0) == "NE"
        assert azimuth_to_compass(135.0) == "SE"
        assert azimuth_to_compass(225.0) == "SW"
        assert azimuth_to_compass(315.0) == "NW"

    def test_half_winds_16(self):
        assert azimuth_to_compass(22.5) == "NNE"
        assert azimuth_to_compass(67.5) == "ENE"
        assert azimuth_to_compass(112.5) == "ESE"
        assert azimuth_to_compass(157.5) == "SSE"
        assert azimuth_to_compass(202.5) == "SSW"
        assert azimuth_to_compass(247.5) == "WSW"
        assert azimuth_to_compass(292.5) == "WNW"
        assert azimuth_to_compass(337.5) == "NNW"

    def test_boundaries_and_wrapping(self):
        assert azimuth_to_compass(350.0) == "N"
        assert azimuth_to_compass(359.9) == "N"
        assert azimuth_to_compass(360.0) == "N"
        assert azimuth_to_compass(0.1) == "N"
        assert azimuth_to_compass(720.0) == "N"
        assert azimuth_to_compass(-90.0) == "W"
        assert azimuth_to_compass(11.0) == "N"
        assert azimuth_to_compass(12.0) == "NNE"

    def test_8_point_compass(self):
        assert azimuth_to_compass(0.0, points=8) == "N"
        assert azimuth_to_compass(45.0, points=8) == "NE"
        assert azimuth_to_compass(90.0, points=8) == "E"
        assert azimuth_to_compass(135.0, points=8) == "SE"
        assert azimuth_to_compass(180.0, points=8) == "S"
        assert azimuth_to_compass(225.0, points=8) == "SW"
        assert azimuth_to_compass(270.0, points=8) == "W"
        assert azimuth_to_compass(315.0, points=8) == "NW"

    def test_invalid_points(self):
        with pytest.raises(ValueError):
            azimuth_to_compass(90.0, points=12)
