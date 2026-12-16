from django.core.cache import cache

from fuelroute.settings import route_setting
from fuelroute.utils import generate_key
from fuelroute.utils.geometry import Location
from fuelroute.utils.services import request


def search_place(query: str) -> Location | None:
    """Search the Nominatim API for a place in the USA matching the given text."""
    url = f"{route_setting.GEOCODING_URL.rstrip('/')}/search"
    results = request(url, {"q": query, "countrycodes": "us", "format": "jsonv2", "limit": 1})
    if not results:
        return None
    return Location(results[0]["display_name"], float(results[0]["lat"]), float(results[0]["lon"]))


def geocode(query: str) -> Location | None:
    """Find a place from free text. Results are cached, so a place is only ever searched once."""
    cache_key = generate_key("GEOCODE", query.lower())
    return cache.get_or_set(cache_key, lambda: search_place(query), route_setting.GEOCODING_CACHE_TIMEOUT)
