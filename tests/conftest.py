from unittest.mock import Mock

import pytest
from django.core.cache import cache

from fuelroute.models import City, FuelStation
from fuelroute.utils.services import routing
from tests.helpers import encode_polyline, point_at


@pytest.fixture(autouse=True)
def clear_cache():
    cache.clear()
    yield
    cache.clear()


@pytest.fixture
def make_city(db):
    def _make_city(name="Start City", state="TX", mile=0.0):
        latitude, longitude = point_at(mile)
        key = City.make_key(name)
        return City.objects.create(name=name, state=state, key=key, latitude=latitude, longitude=longitude)

    return _make_city


@pytest.fixture
def make_station(db):
    _counter = {"count": 0}

    def _make_station(mile=0.0, price="3.000", offset=0.0, **kwargs):
        _counter["count"] += 1
        latitude, longitude = point_at(mile, offset)
        kwargs.setdefault("name", f"Station {_counter['count']}")
        return FuelStation.objects.create(
            opis_id=_counter["count"],
            address="I-40, EXIT 1",
            city="Test City",
            state="TX",
            rack_id=1,
            retail_price=price,
            latitude=latitude,
            longitude=longitude,
            **kwargs,
        )

    return _make_station


@pytest.fixture
def mock_route(monkeypatch):
    """Replace the routing API with a straight road of the given length, driven at 60 mph."""

    def _mock_route(distance=600.0):
        polyline = encode_polyline([point_at(0), point_at(distance)])
        fetch_route = Mock(return_value=routing.Route(polyline, distance, distance / 60))
        monkeypatch.setattr(routing, "fetch_route", fetch_route)
        return fetch_route

    return _mock_route
