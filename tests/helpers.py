from math import cos, radians

from fuelroute.utils.geometry import MILES_PER_DEGREE

# Test routes are straight roads running east along this parallel, which makes mile markers easy to reason about
ROUTE_LATITUDE = 35.0
ROUTE_LONGITUDE = -100.0
MILES_PER_LONGITUDE = MILES_PER_DEGREE * cos(radians(ROUTE_LATITUDE))


def point_at(mile: float, offset: float = 0.0) -> tuple[float, float]:
    """Coordinates of the given mile of the test road, optionally `offset` miles north of it."""
    return ROUTE_LATITUDE + offset / MILES_PER_DEGREE, ROUTE_LONGITUDE + mile / MILES_PER_LONGITUDE


def encode_polyline(points: list[tuple[float, float]], precision: int = 5) -> str:
    """Encode (latitude, longitude) pairs, the inverse of `decode_polyline`."""
    characters, previous, factor = [], (0, 0), 10**precision
    for latitude, longitude in points:
        current = (round(latitude * factor), round(longitude * factor))
        for delta in (current[0] - previous[0], current[1] - previous[1]):
            value = ~(delta << 1) if delta < 0 else delta << 1
            while value >= 0x20:
                characters.append(chr((0x20 | (value & 0x1F)) + 63))
                value >>= 5
            characters.append(chr(value + 63))
        previous = current
    return "".join(characters)
