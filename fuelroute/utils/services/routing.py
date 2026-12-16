from typing import NamedTuple

from rest_framework.exceptions import NotFound

from fuelroute.settings import route_setting
from fuelroute.utils.geometry import MILES_PER_METER, Location
from fuelroute.utils.services import ServiceUnavailable, request

# Error codes returned when the points cannot be connected by road
NO_ROUTE_CODES = ("NoRoute", "NoSegment")


class Route(NamedTuple):
    polyline: str
    distance: float  # MILES
    duration: float  # HOURS


def fetch_route(start: Location, finish: Location) -> Route:
    """Fetch the driving route between two locations with a single call to the OSRM API."""
    coordinates = f"{start.longitude},{start.latitude};{finish.longitude},{finish.latitude}"
    url = f"{route_setting.ROUTING_URL.rstrip('/')}/route/v1/driving/{coordinates}"
    # The full geometry is needed to tell which stations are really along the road
    data = request(url, {"overview": "full", "geometries": "polyline", "steps": "false", "alternatives": "false"})
    if data.get("code") in NO_ROUTE_CODES:
        raise NotFound({"route": "No drivable route found between the given locations."})
    if data.get("code") != "Ok":
        raise ServiceUnavailable()
    route = data["routes"][0]
    return Route(route["geometry"], route["distance"] * MILES_PER_METER, route["duration"] / 3600)
