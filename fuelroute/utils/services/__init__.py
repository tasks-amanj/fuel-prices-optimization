import requests
from rest_framework import status
from rest_framework.exceptions import APIException

from fuelroute.settings import route_setting

# A shared session keeps connections alive, saving a TLS handshake on every call after the first
session = requests.Session()


class ServiceUnavailable(APIException):
    status_code = status.HTTP_503_SERVICE_UNAVAILABLE
    default_detail = "An external service is unavailable. Please try again later."


def request(url: str, params: dict | None = None, **kwargs):
    """Send a GET request to an external service and return the decoded JSON response."""
    kwargs.setdefault("timeout", route_setting.SERVICE_REQUEST_TIMEOUT)
    kwargs.setdefault("headers", {})["User-Agent"] = route_setting.SERVICE_USER_AGENT
    try:
        response = session.get(url, params=params, **kwargs)
        # Client errors are returned as they describe the problem, e.g. when no route exists
        if response.status_code >= 500 or response.status_code == status.HTTP_429_TOO_MANY_REQUESTS:
            raise ServiceUnavailable()
        return response.json()
    except requests.exceptions.Timeout as e:
        raise ServiceUnavailable("Request timed out") from e
    except requests.exceptions.RequestException as e:
        raise ServiceUnavailable() from e
