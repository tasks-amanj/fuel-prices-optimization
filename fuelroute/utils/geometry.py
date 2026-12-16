from collections import defaultdict
from itertools import accumulate, pairwise, product
from math import cos, hypot, radians
from typing import NamedTuple

MILES_PER_DEGREE = 69.09  # Length of one degree of latitude
MILES_PER_METER = 1 / 1609.344
MARKER_SPACING = 1.0  # MILES


class Location(NamedTuple):
    name: str
    latitude: float
    longitude: float


class Marker(NamedTuple):
    latitude: float
    longitude: float
    mile: float


def decode_polyline(encoded: str, precision: int = 5) -> list[tuple[float, float]]:
    """Decode an encoded polyline into (latitude, longitude) pairs."""
    deltas, shift, result = [], 0, 0
    for character in encoded:
        byte = ord(character) - 63
        result |= (byte & 0x1F) << shift
        shift += 5
        if byte < 0x20:  # Last chunk of the current number
            deltas.append(~(result >> 1) if result & 1 else result >> 1)
            shift = result = 0
    # Every coordinate is stored as the difference from the previous one
    factor = 10**precision
    latitudes, longitudes = accumulate(deltas[::2]), accumulate(deltas[1::2])
    return [(latitude / factor, longitude / factor) for latitude, longitude in zip(latitudes, longitudes, strict=True)]


class RouteLine:
    """A route as evenly spaced mile markers, indexed on a grid to quickly find what lies within `radius` miles."""

    def __init__(self, points: list[tuple[float, float]], distance: float, radius: float):
        self.radius = radius
        self.markers = self._place_markers(points, distance)
        # Cells are at least `radius` miles wide, so anything near a point is in the 3x3 block of cells around it
        highest_latitude = max(abs(marker.latitude) for marker in self.markers)
        self.cell_size = radius / (MILES_PER_DEGREE * cos(radians(highest_latitude)))
        self.grid = defaultdict(list)
        for marker in self.markers:
            self.grid[self._get_cell(marker.latitude, marker.longitude)].append(marker)

    @staticmethod
    def _place_markers(points: list[tuple[float, float]], distance: float) -> list[Marker]:
        """Walk the path dropping a marker every `MARKER_SPACING` miles, including both ends."""
        markers, travelled, target = [(*points[0], 0.0)], 0.0, MARKER_SPACING
        for (lat1, lng1), (lat2, lng2) in pairwise(points):
            length = hypot((lat2 - lat1) * MILES_PER_DEGREE, (lng2 - lng1) * MILES_PER_DEGREE * cos(radians(lat1)))
            while target <= travelled + length:
                ratio = (target - travelled) / length
                markers.append((lat1 + (lat2 - lat1) * ratio, lng1 + (lng2 - lng1) * ratio, target))
                target += MARKER_SPACING
            travelled += length
        markers.append((*points[-1], travelled))
        # The decoded path is slightly shorter than the road, so mileage is scaled to the driving distance
        scale = distance / travelled if travelled else 1
        return [Marker(latitude, longitude, mile * scale) for latitude, longitude, mile in markers]

    def _get_cell(self, latitude: float, longitude: float) -> tuple[int, int]:
        return int(latitude // self.cell_size), int(longitude // self.cell_size)

    @property
    def bounds(self) -> tuple[float, float, float, float]:
        """Bounding box as (south, west, north, east), padded to include everything within reach of the route."""
        latitudes = [marker.latitude for marker in self.markers]
        longitudes = [marker.longitude for marker in self.markers]
        return (
            min(latitudes) - self.cell_size,
            min(longitudes) - self.cell_size,
            max(latitudes) + self.cell_size,
            max(longitudes) + self.cell_size,
        )

    def locate(self, latitude: float, longitude: float) -> float | None:
        """Return the mile marker closest to a point, or None when the route is farther than the radius."""
        row, column = self._get_cell(latitude, longitude)
        longitude_miles = MILES_PER_DEGREE * cos(radians(latitude))
        closest, mile = self.radius, None
        for cell in product((row - 1, row, row + 1), (column - 1, column, column + 1)):
            for marker in self.grid.get(cell, ()):
                gap = hypot(
                    (marker.latitude - latitude) * MILES_PER_DEGREE,
                    (marker.longitude - longitude) * longitude_miles,
                )
                if gap <= closest:
                    closest, mile = gap, marker.mile
        return mile
