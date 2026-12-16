import re

from django.db import models

# Postal names spell these words out, while people usually abbreviate them
ABBREVIATIONS = {"ST": "SAINT", "STE": "SAINTE", "FT": "FORT", "MT": "MOUNT"}


class GeoQuerySet(models.QuerySet):
    def within(self, south: float, west: float, north: float, east: float):
        """Filter records located inside the given bounding box."""
        return self.filter(latitude__range=(south, north), longitude__range=(west, east))


class CityQuerySet(GeoQuerySet):
    def lookup(self, name: str, state: str):
        """Find a city by its name and two-letter state code."""
        return self.filter(key=self.model.make_key(name), state=state.upper()).first()


class GeoModel(models.Model):
    """Abstract model for records that can be placed on a map."""

    latitude = models.FloatField()
    longitude = models.FloatField()

    objects = GeoQuerySet.as_manager()

    class Meta:
        abstract = True


class City(GeoModel):
    """Gazetteer of US cities, used to geocode locations without calling an external service."""

    name = models.CharField(max_length=50)
    state = models.CharField(max_length=2)
    key = models.CharField(max_length=50, editable=False)

    objects = CityQuerySet.as_manager()

    class Meta:
        verbose_name_plural = "Cities"
        unique_together = ("key", "state")

    def __str__(self):
        return f"{self.name}, {self.state}"

    @staticmethod
    def make_key(name: str) -> str:
        """Normalize a name so that `St. Louis`, `Saint Louis` and `SAINT LOUIS` share the same key."""
        words = re.sub(r"[^A-Z0-9]+", " ", name.upper()).split()
        return "".join(ABBREVIATIONS.get(word, word) for word in words)


class FuelStation(GeoModel):
    """A truck stop from the fuel price list, placed at the coordinates of its city."""

    opis_id = models.PositiveIntegerField(unique=True)
    name = models.CharField(max_length=100)
    address = models.CharField(max_length=150)
    city = models.CharField(max_length=50)
    state = models.CharField(max_length=2)
    rack_id = models.PositiveIntegerField()
    retail_price = models.DecimalField(max_digits=6, decimal_places=3, help_text="Price per gallon in dollars.")

    class Meta:
        verbose_name = "Fuel Station"

    def __str__(self):
        return f"{self.name} ({self.city}, {self.state})"
