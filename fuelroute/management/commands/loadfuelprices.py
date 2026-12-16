from collections import defaultdict
from decimal import Decimal

from django.conf import settings
from django.core.management.base import CommandError

from fuelroute.management.base import CSVImportCommand
from fuelroute.models import City, FuelStation


class Command(CSVImportCommand):
    help = "Load fuel stations and their prices, placing each station at the coordinates of its city."
    model = FuelStation
    default_file = settings.BASE_DIR / "data" / "fuel-prices.csv"

    def build_instances(self, rows):
        cities = {
            (key, state): (latitude, longitude)
            for key, state, latitude, longitude in City.objects.values_list("key", "state", "latitude", "longitude")
        }
        if not cities:
            raise CommandError("No cities found. Run the `loadcities` command first.")

        # A station is listed once for every price quote it has
        quotes = defaultdict(list)
        for row in rows:
            quotes[row["OPIS Truckstop ID"]].append(row)

        skipped = 0
        for opis_id, records in quotes.items():
            record = records[0]
            state = record["State"].strip().upper()
            position = cities.get((City.make_key(record["City"]), state))
            if position is None:  # Stations outside the USA cannot be placed on the map
                skipped += 1
                continue
            prices = [Decimal(quote["Retail Price"]) for quote in records]
            yield FuelStation(
                opis_id=int(opis_id),
                name=record["Truckstop Name"].strip(),
                address=record["Address"].strip(),
                city=record["City"].strip(),
                state=state,
                rack_id=int(record["Rack ID"]),
                retail_price=round(sum(prices) / len(prices), 3),
                latitude=position[0],
                longitude=position[1],
            )
        self.stdout.write(f"Skipped {skipped} stations that are not in a known US city.")
