import re

from django.utils.translation import gettext_lazy as _
from rest_framework import serializers

from fuelroute.models import City
from fuelroute.utils.geometry import Location
from fuelroute.utils.services import geocoding

COORDINATES_REGEX = re.compile(r"(-?\d+(?:\.\d+)?)\s*,\s*(-?\d+(?:\.\d+)?)")
CITY_STATE_REGEX = re.compile(r"(.+?)[\s,]+([A-Za-z]{2})")


class LocationField(serializers.CharField):
    """A custom field to resolve `latitude,longitude`, `City, ST` or any other place description into a `Location`"""

    default_error_messages = {
        "not_found": _('"{input}" could not be found in the USA.'),
        "invalid_coordinates": _("Latitude must be between -90 and 90 and longitude between -180 and 180."),
    }

    def to_representation(self, value):
        return value.name

    def to_internal_value(self, data):
        value = super().to_internal_value(data)
        if match := COORDINATES_REGEX.fullmatch(value):
            latitude, longitude = map(float, match.groups())
            if abs(latitude) > 90 or abs(longitude) > 180:
                self.fail("invalid_coordinates")
            return Location(f"{latitude},{longitude}", latitude, longitude)

        # Cities are looked up locally, so that most requests need no geocoding call at all
        if (match := CITY_STATE_REGEX.fullmatch(value)) and (city := self.find_city(*match.groups())):
            return city

        if place := geocoding.geocode(value):
            # A city given without its state is taken from the local table too, once the geocoder has found its
            # state, so that `New York` and `New York, NY` are the same place
            return self.find_city(value, place.state) or place.location
        self.fail("not_found", input=value)

    @staticmethod
    def find_city(name: str, state: str) -> Location | None:
        """Find a city in the local table by its name and two-letter state code."""
        if city := City.objects.lookup(name, state):
            return Location(str(city), city.latitude, city.longitude)
        return None
