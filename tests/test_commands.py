from decimal import Decimal

import pytest
from django.core.management import call_command
from django.core.management.base import CommandError

from fuelroute.models import City, FuelStation

FUEL_PRICES = """OPIS Truckstop ID,Truckstop Name,Address,City,State,Rack ID,Retail Price
7,WOODSHED OF BIG CABIN,"I-44, EXIT 283 & US-69",Big Cabin,OK,307,3.00733333
105,TA SAGINAW TRAVEL CENTER ,"I-75, EXIT 144-B",Saint Louis                 ,MO,260,3.200
105,TA SAGINAW TRAVEL CENTER ,"I-75, EXIT 144-B",Saint Louis                 ,MO,260,3.300
105,TA SAGINAW TRAVEL CENTER ,"I-75, EXIT 144-B",Saint Louis                 ,MO,260,3.401
22,FLYING J #790,"SR-11, EXIT 2",Calgary,AB,999,1.459
31,NOWHERE FUEL,US-1,Atlantis,TX,100,2.999
"""


@pytest.fixture
def csv_file(tmp_path):
    def _csv_file(content: str):
        path = tmp_path / "import.csv"
        path.write_text(content, encoding="utf-8")
        return str(path)

    return _csv_file


@pytest.mark.django_db
class TestLoadCities:
    def test_import(self, csv_file):
        call_command("loadcities", file=csv_file("city,state,latitude,longitude\nSt. Louis,MO,38.6444,-90.2554\n"))
        city = City.objects.get()
        assert (city.name, city.state, city.key) == ("St. Louis", "MO", "SAINTLOUIS")
        assert (city.latitude, city.longitude) == (38.6444, -90.2554)

    def test_import_replaces_existing_records(self, csv_file, make_city):
        make_city("Old Town")
        call_command("loadcities", file=csv_file("city,state,latitude,longitude\nNew Town,TX,30.0,-95.0\n"))
        assert list(City.objects.values_list("name", flat=True)) == ["New Town"]

    def test_missing_file(self):
        with pytest.raises(CommandError, match="does not exist"):
            call_command("loadcities", file="missing.csv")

    @pytest.mark.parametrize(
        "name, state, expected",
        [
            ("saint louis", "mo", "Saint Louis, MO"),
            ("St. Louis", "MO", "Saint Louis, MO"),
            ("WINSTON SALEM", "NC", "Winston-Salem, NC"),
            ("Saint Louis", "TX", None),
            ("Springfield", "MO", None),
        ],
    )
    def test_lookup(self, make_city, name, state, expected):
        make_city("Saint Louis", "MO")
        make_city("Winston-Salem", "NC")
        city = City.objects.lookup(name, state)
        assert (str(city) if city else None) == expected


@pytest.mark.django_db
class TestLoadFuelPrices:
    @pytest.fixture(autouse=True)
    def setup(self, make_city):
        self.big_cabin = make_city("Big Cabin", "OK", mile=10)
        self.saint_louis = make_city("Saint Louis", "MO", mile=20)

    def test_import(self, csv_file):
        call_command("loadfuelprices", file=csv_file(FUEL_PRICES))
        # Canadian stations and unknown cities cannot be placed on the map
        assert set(FuelStation.objects.values_list("opis_id", flat=True)) == {7, 105}

        station = FuelStation.objects.get(opis_id=7)
        assert (station.name, station.address) == ("WOODSHED OF BIG CABIN", "I-44, EXIT 283 & US-69")
        assert (station.city, station.state, station.rack_id) == ("Big Cabin", "OK", 307)
        assert station.retail_price == Decimal("3.007")
        assert (station.latitude, station.longitude) == (self.big_cabin.latitude, self.big_cabin.longitude)

    def test_price_quotes_are_averaged(self, csv_file):
        call_command("loadfuelprices", file=csv_file(FUEL_PRICES))
        station = FuelStation.objects.get(opis_id=105)
        assert (station.name, station.city) == ("TA SAGINAW TRAVEL CENTER", "Saint Louis")
        assert station.retail_price == Decimal("3.300")

    def test_import_replaces_existing_records(self, csv_file, make_station):
        make_station(name="Closed Station")
        call_command("loadfuelprices", file=csv_file(FUEL_PRICES))
        assert not FuelStation.objects.filter(name="Closed Station").exists()

    def test_cities_are_required(self, csv_file):
        City.objects.all().delete()
        with pytest.raises(CommandError, match="Run the `loadcities` command first"):
            call_command("loadfuelprices", file=csv_file(FUEL_PRICES))
