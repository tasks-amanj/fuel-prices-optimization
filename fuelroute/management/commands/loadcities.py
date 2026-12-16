from django.conf import settings

from fuelroute.management.base import CSVImportCommand
from fuelroute.models import City


class Command(CSVImportCommand):
    help = "Load the gazetteer of US cities used to geocode locations without calling an external service."
    model = City
    default_file = settings.BASE_DIR / "data" / "us-cities.csv"

    def build_instances(self, rows):
        for row in rows:
            yield City(
                name=row["city"],
                state=row["state"],
                key=City.make_key(row["city"]),
                latitude=float(row["latitude"]),
                longitude=float(row["longitude"]),
            )
