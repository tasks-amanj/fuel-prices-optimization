from unittest.mock import Mock

import pytest
import requests

from fuelroute.utils import services
from fuelroute.utils.geometry import Location
from fuelroute.utils.services import ServiceUnavailable, geocoding, routing

START = Location("Start", 35.0, -100.0)
FINISH = Location("Finish", 36.5, -95.25)


@pytest.fixture
def mock_session(monkeypatch):
    """Replace the HTTP session, answering every request with the given status code and JSON body."""

    def _mock_session(body=None, status_code=200, error=None):
        response = Mock(status_code=status_code, json=Mock(return_value=body))
        session = Mock(get=Mock(return_value=response, side_effect=error))
        monkeypatch.setattr(services, "session", session)
        return session.get

    return _mock_session


class TestFetchRoute:
    def test_route(self, mock_session):
        route = {"geometry": "_p~iF~ps|U", "distance": 160934.4, "duration": 5400}
        get = mock_session({"code": "Ok", "routes": [route]})
        assert routing.fetch_route(START, FINISH) == routing.Route("_p~iF~ps|U", pytest.approx(100), 1.5)

        # The whole route comes from a single call, with coordinates given as longitude,latitude
        get.assert_called_once()
        assert get.call_args.args == ("https://router.project-osrm.org/route/v1/driving/-100.0,35.0;-95.25,36.5",)
        assert get.call_args.kwargs["params"]["overview"] == "full"
        assert get.call_args.kwargs["headers"] == {"User-Agent": "fuelroute/1.0"}
        assert get.call_args.kwargs["timeout"] == 20

    @pytest.mark.parametrize("code", ["NoRoute", "NoSegment"])
    def test_no_route(self, mock_session, code):
        mock_session({"code": code, "message": "Impossible route between points"}, status_code=400)
        assert routing.fetch_route(START, FINISH) is None

    @pytest.mark.parametrize(
        "response",
        [
            {"body": {"code": "InvalidQuery"}, "status_code": 400},
            {"body": {"message": "Bad Gateway"}, "status_code": 502},
            {"body": {"message": "Too Many Requests"}, "status_code": 429},
            {"error": requests.exceptions.ConnectTimeout()},
            {"error": requests.exceptions.ConnectionError()},
            {"error": requests.exceptions.JSONDecodeError("Expecting value", "<html>", 0)},
        ],
    )
    def test_service_unavailable(self, mock_session, response):
        mock_session(**response)
        with pytest.raises(ServiceUnavailable):
            routing.fetch_route(START, FINISH)


class TestGeocode:
    def test_place_is_searched_within_the_usa(self, mock_session):
        result = {
            "display_name": "Saint Louis, Missouri, United States",
            "lat": "38.62",
            "lon": "-90.19",
            "address": {"city": "Saint Louis", "state": "Missouri", "ISO3166-2-lvl4": "US-MO"},
        }
        get = mock_session([result])
        location = Location("Saint Louis, Missouri, United States", 38.62, -90.19)
        assert geocoding.geocode("St. Louis") == geocoding.Place(location, "MO")
        assert get.call_args.args == ("https://nominatim.openstreetmap.org/search",)
        assert get.call_args.kwargs["params"] == {
            "q": "St. Louis",
            "countrycodes": "us",
            "format": "jsonv2",
            "limit": 1,
            "addressdetails": 1,
        }

    def test_place_outside_the_states(self, mock_session):
        address = {"country": "United States", "country_code": "us"}
        result = {"display_name": "Kingman Reef, United States", "lat": "6.39", "lon": "-162.41", "address": address}
        mock_session([result])
        assert geocoding.geocode("Kingman Reef").state == ""

    def test_results_are_cached(self, mock_session):
        get = mock_session([])
        assert geocoding.geocode("Atlantis") is None
        assert geocoding.geocode("atlantis") is None
        get.assert_called_once()
