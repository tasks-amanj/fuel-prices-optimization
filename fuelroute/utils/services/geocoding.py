from typing import NamedTuple

from django.core.cache import cache

from fuelroute.settings import route_setting
from fuelroute.utils import generate_key
from fuelroute.utils.geometry import Location
from fuelroute.utils.services import request


class Place(NamedTuple):
    """A geocoded location, along with the two-letter code of the state it lies in."""

    location: Location
    state: str


def search_place(query: str) -> Place | None:
    """Search the Nominatim API for a place in the USA matching the given text."""
    url = f"{route_setting.GEOCODING_URL.rstrip('/')}/search"
    params = {"q": query, "countrycodes": "us", "format": "jsonv2", "limit": 1, "addressdetails": 1}
    results = request(url, params)
    if not results:
        return None
    result = results[0]
    location = Location(result["display_name"], float(result["lat"]), float(result["lon"]))
    # The address gives the state as an ISO code, such as `US-NY`
    return Place(location, result["address"].get("ISO3166-2-lvl4", "").removeprefix("US-"))


def geocode(query: str) -> Place | None:
    """Find a place from free text. Results are cached, so a place is only ever searched once."""
    cache_key = generate_key("GEOCODE", query.lower())
    return cache.get_or_set(cache_key, lambda: search_place(query), route_setting.GEOCODING_CACHE_TIMEOUT)
