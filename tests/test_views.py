import json
import re
from unittest.mock import Mock

import pytest
from rest_framework.test import APIClient

from fuelroute.utils.geometry import Location
from fuelroute.utils.services import ServiceUnavailable, geocoding
from fuelroute.utils.services.geocoding import Place
from tests.helpers import point_at


@pytest.fixture
def mock_geocoder(monkeypatch):
    """Replace the geocoding API, which must only be reached for locations that are not known locally."""
    search_place = Mock(return_value=None)
    monkeypatch.setattr(geocoding, "search_place", search_place)
    return search_place


class BaseRouteTestCase:
    url: str
    query = {"start": "Start City, TX", "finish": "Finish City, OK"}

    @pytest.fixture(autouse=True)
    def base_setup(self, db, make_city, make_station, mock_route, mock_geocoder):
        self.client = APIClient()
        self.geocoder = mock_geocoder
        self.fetch_route = mock_route(distance=600)
        make_city("Start City", "TX", mile=0)
        make_city("Finish City", "OK", mile=600)
        # The trip must start at the first station and can only be completed by stopping at one of the others
        self.first = make_station(mile=10, price="3.000", name="First Stop")
        self.cheap = make_station(mile=300, price="2.500", name="Cheap Stop")
        self.costly = make_station(mile=300, price="3.500", name="Costly Stop")
        self.remote = make_station(mile=310, price="1.000", offset=20, name="Remote Stop")


class TestRoutePlanView(BaseRouteTestCase):
    url = "/api/v1/route"

    def test_plan(self):
        response = self.client.get(self.url, self.query)
        assert response.status_code == 200
        data = response.json()
        assert data["start"] == {"name": "Start City, TX", "latitude": 35.0, "longitude": -100.0}
        assert data["finish"]["name"] == "Finish City, OK"
        assert (data["distance_miles"], data["duration_hours"]) == (600, 10)
        assert (data["total_gallons"], data["total_cost"]) == (60, 165)
        assert data["polyline"] == self.fetch_route.return_value.polyline
        assert data["map_url"] == "http://testserver/api/v1/route/map?start=Start+City%2C+TX&finish=Finish+City%2C+OK"

    def test_fuel_stops(self):
        first, cheap = self.client.get(self.url, self.query).json()["fuel_stops"]
        assert first["station"] == {
            "opis_id": self.first.opis_id,
            "name": "First Stop",
            "address": "I-40, EXIT 1",
            "city": "Test City",
            "state": "TX",
            "retail_price": 3.0,
            "latitude": self.first.latitude,
            "longitude": self.first.longitude,
        }
        assert (first["mile_marker"], first["gallons"], first["cost"]) == (10, 30, 90)
        assert cheap["station"]["name"] == "Cheap Stop"
        assert (cheap["mile_marker"], cheap["gallons"], cheap["cost"]) == (300, 30, 75)

    def test_plan_is_cached(self):
        first = self.client.get(self.url, self.query)
        second = self.client.get(self.url, {"start": "start city tx", "finish": "FINISH CITY, OK"})
        assert first.json()["fuel_stops"] == second.json()["fuel_stops"]
        self.fetch_route.assert_called_once()

    def test_cities_are_resolved_without_geocoding(self):
        assert self.client.get(self.url, self.query).status_code == 200
        self.geocoder.assert_not_called()

    def test_coordinates(self):
        start, finish = point_at(0), point_at(600)
        query = {"start": f"{start[0]},{start[1]}", "finish": f"{finish[0]}, {finish[1]}"}
        response = self.client.get(self.url, query)
        assert response.status_code == 200
        assert response.json()["start"] == {"name": "35.0,-100.0", "latitude": 35.0, "longitude": -100.0}
        self.geocoder.assert_not_called()

    def test_other_locations_are_geocoded_once(self):
        self.geocoder.return_value = Place(Location("Somewhere, Texas, United States", *point_at(0)), "TX")
        query = {**self.query, "start": "somewhere in texas"}
        for _ in range(2):
            response = self.client.get(self.url, query)
            assert response.json()["start"]["name"] == "Somewhere, Texas, United States"
        self.geocoder.assert_called_once_with("somewhere in texas")

    def test_city_without_its_state_is_the_same_place(self):
        # The geocoder puts the city a few miles away from where the local table has it
        self.geocoder.return_value = Place(Location("Start City, Texas, United States", *point_at(5)), "TX")
        response = self.client.get(self.url, {**self.query, "start": "start city"})
        assert response.json()["start"] == {"name": "Start City, TX", "latitude": 35.0, "longitude": -100.0}
        # The plan is shared with the request that gives the state
        assert self.client.get(self.url, self.query).json()["fuel_stops"] == response.json()["fuel_stops"]
        self.fetch_route.assert_called_once()

    def test_city_of_the_same_name_in_another_state(self):
        self.geocoder.return_value = Place(Location("Start City, Kansas, United States", *point_at(5)), "KS")
        response = self.client.get(self.url, {**self.query, "start": "start city"})
        assert response.json()["start"]["name"] == "Start City, Kansas, United States"

    @pytest.mark.parametrize(
        "query, errors",
        [
            ({}, {"start": ["This field is required."], "finish": ["This field is required."]}),
            (
                {"start": "Start City, TX", "finish": "Atlantis"},
                {"finish": ['"Atlantis" could not be found in the USA.']},
            ),
            (
                {"start": "95.0,-100.0", "finish": "Finish City, OK"},
                {"start": ["Latitude must be between -90 and 90 and longitude between -180 and 180."]},
            ),
            (
                {"start": "Start City, TX", "finish": "35.0,-100.0"},
                {"finish": ["Start and finish must be different locations."]},
            ),
        ],
    )
    def test_invalid_locations(self, query, errors):
        response = self.client.get(self.url, query)
        assert response.status_code == 400
        assert response.json() == errors
        self.fetch_route.assert_not_called()

    def test_map_url_only_passes_on_the_locations(self):
        response = self.client.get(self.url, {**self.query, "format": "json"})
        assert response.json()["map_url"].endswith("/api/v1/route/map?start=Start+City%2C+TX&finish=Finish+City%2C+OK")

    def test_no_drivable_route(self):
        self.fetch_route.return_value = None
        response = self.client.get(self.url, self.query)
        assert response.status_code == 400
        assert response.json() == {"route": ["No drivable route found between the given locations."]}

    def test_no_station_within_range(self):
        self.cheap.delete()
        self.costly.delete()
        response = self.client.get(self.url, self.query)
        assert response.status_code == 400
        assert response.json() == {
            "route": ["No fuel station is listed within the vehicle's range after mile 10 of this route."]
        }

    def test_routing_service_unavailable(self):
        self.fetch_route.side_effect = ServiceUnavailable()
        response = self.client.get(self.url, self.query)
        assert response.status_code == 503
        # Failures are not cached, so the next request tries again
        self.fetch_route.side_effect = None
        assert self.client.get(self.url, self.query).status_code == 200


class TestRouteMapView(BaseRouteTestCase):
    url = "/api/v1/route/map"

    @staticmethod
    def get_embedded_json(response, element_id: str):
        """Read the JSON that the page script receives from the element with the given ID."""
        pattern = rf'<script id="{element_id}" type="application/json">(.*?)</script>'
        return json.loads(re.search(pattern, response.content.decode(), re.DOTALL).group(1))

    def test_map(self):
        response = self.client.get(self.url, self.query)
        assert response.status_code == 200
        assert response["Content-Type"].startswith("text/html")
        content = response.content.decode()
        assert "Start City, TX" in content
        assert "Cheap Stop" in content
        assert "Costly Stop" not in content
        assert "$165.00" in content
        # The tile server only answers requests that carry a referrer
        assert 'referrerPolicy: "strict-origin-when-cross-origin"' in content

    def test_map_draws_the_same_plan_as_the_api(self):
        plan = self.client.get("/api/v1/route", self.query).json()
        response = self.client.get(self.url, self.query)
        assert self.get_embedded_json(response, "plan") == plan
        assert self.get_embedded_json(response, "error") is None

    def test_map_reports_validation_errors(self):
        response = self.client.get(self.url, {"start": "Start City, TX"})
        assert response.status_code == 400
        assert response["Content-Type"].startswith("text/html")
        assert self.get_embedded_json(response, "plan") is None
        assert self.get_embedded_json(response, "error") == {"finish": ["This field is required."]}

    def test_map_reports_service_errors(self):
        self.fetch_route.side_effect = ServiceUnavailable()
        response = self.client.get(self.url, self.query)
        assert response.status_code == 503
        assert response["Content-Type"].startswith("text/html")
        assert self.get_embedded_json(response, "error") == {
            "detail": "An external service is unavailable. Please try again later."
        }
