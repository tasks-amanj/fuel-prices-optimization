from itertools import pairwise

import pytest

from fuelroute.utils.geometry import RouteLine, decode_polyline
from tests.helpers import encode_polyline, point_at


def test_decode_polyline():
    points = decode_polyline("_p~iF~ps|U_ulLnnqC_mqNvxq`@")
    assert points == [(38.5, -120.2), (40.7, -120.95), (43.252, -126.453)]


def test_decode_polyline_reverses_encoding():
    points = [(35.0, -100.0), (35.12345, -99.54321), (34.99999, -99.0)]
    assert decode_polyline(encode_polyline(points)) == points


class TestRouteLine:
    @pytest.fixture(autouse=True)
    def setup(self):
        self.line = RouteLine([point_at(0), point_at(120), point_at(300)], distance=300, radius=5)

    def test_markers_cover_the_whole_route(self):
        miles = [marker.mile for marker in self.line.markers]
        assert miles[0] == 0
        assert miles[-1] == pytest.approx(300)
        assert all(later - earlier <= 1.01 for earlier, later in pairwise(miles))

    def test_markers_are_scaled_to_the_driving_distance(self):
        # The road is longer than the straight line between its points
        line = RouteLine([point_at(0), point_at(300)], distance=330, radius=5)
        assert line.markers[-1].mile == pytest.approx(330)
        assert line.locate(*point_at(150)) == pytest.approx(165, abs=1)

    @pytest.mark.parametrize("mile, offset", [(0, 0), (150.4, 0), (300, 0), (75, 4.9), (220, -3)])
    def test_locate_point_near_the_route(self, mile, offset):
        assert self.line.locate(*point_at(mile, offset)) == pytest.approx(mile, abs=0.6)

    @pytest.mark.parametrize("mile, offset", [(150, 5.5), (150, -40), (-20, 0), (330, 0)])
    def test_locate_point_away_from_the_route(self, mile, offset):
        assert self.line.locate(*point_at(mile, offset)) is None

    def test_bounds_include_everything_within_reach(self):
        south, west, north, east = self.line.bounds
        for mile, offset in [(0, -4.9), (0, 4.9), (300, -4.9), (300, 4.9), (-4.9, 0), (304.9, 0)]:
            latitude, longitude = point_at(mile, offset)
            assert south <= latitude <= north
            assert west <= longitude <= east
