"""Settings for the route planner are all namespaced in the FUELROUTE setting.
For example your project's `settings.py` file might look like this:

FUELROUTE = {
    'VEHICLE_RANGE': 500,
}

This module provides the `route_setting` object, that is used to access
the settings, checking for user settings first, then falling back to the defaults.
"""

from django.conf import settings
from django.test.signals import setting_changed
from rest_framework.settings import APISettings

ROUTE_DEFAULTS = {
    # Vehicle Assumptions
    "VEHICLE_RANGE": 500,  # MILES
    "VEHICLE_MPG": 10,
    "RESERVE_RANGE": 25,  # MILES
    # Fuel Stop Selection
    "STATION_SEARCH_RADIUS": 5,  # MILES
    "STOP_PENALTY": 5,  # DOLLARS
    # Routing API (OSRM)
    "ROUTING_URL": "https://router.project-osrm.org",
    # Geocoding API (Nominatim), only called for locations that cannot be resolved locally
    "GEOCODING_URL": "https://nominatim.openstreetmap.org",
    # Common Settings for External Services
    "SERVICE_REQUEST_TIMEOUT": 20,
    "SERVICE_USER_AGENT": "fuelroute/1.0",
    # Cache
    "ROUTE_CACHE_TIMEOUT": 60 * 60,  # 1 HOUR
    "GEOCODING_CACHE_TIMEOUT": 24 * 60 * 60,  # 1 DAY
}


class NamespaceSettings(APISettings):
    """A settings object that allows dynamic namespace settings to be accessed as properties."""

    def __init__(self, namespace: str, user_settings=None, defaults=None, import_strings=None):
        if user_settings:
            self._user_settings = user_settings

        self.namespace = namespace
        self.defaults = defaults or {}
        self.import_strings = import_strings or []
        self._cached_attrs = set()

    @property
    def user_settings(self):
        if not hasattr(self, "_user_settings"):
            self._user_settings = getattr(settings, self.namespace, {})
        return self._user_settings


route_setting = NamespaceSettings("FUELROUTE", None, ROUTE_DEFAULTS)


def reload_api_settings(*args, **kwargs):
    if kwargs["setting"] == "FUELROUTE":
        route_setting.reload()


setting_changed.connect(reload_api_settings)
