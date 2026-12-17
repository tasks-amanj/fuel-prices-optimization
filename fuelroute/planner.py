from dataclasses import dataclass
from math import inf
from typing import NamedTuple

from django.core.cache import cache

from fuelroute.models import FuelStation
from fuelroute.settings import route_setting
from fuelroute.utils import generate_key
from fuelroute.utils.geometry import Location, RouteLine, decode_polyline
from fuelroute.utils.services import routing

NO_ROUTE = "No drivable route found between the given locations."
OUT_OF_RANGE = "No fuel station is listed within the vehicle's range after mile {mile:.0f} of this route."


class PlanningError(Exception):
    """Raised with the reason why a route cannot be planned."""


class Candidate(NamedTuple):
    """A fuel station lying along the route."""

    mile: float
    price: float
    station_id: int


@dataclass
class FuelStop:
    station: FuelStation
    mile_marker: float
    gallons: float
    cost: float


@dataclass
class RoutePlan:
    start: Location
    finish: Location
    distance_miles: float
    duration_hours: float
    polyline: str
    fuel_stops: list[FuelStop]

    @property
    def total_gallons(self) -> float:
        return round(sum(stop.gallons for stop in self.fuel_stops), 2)

    @property
    def total_cost(self) -> float:
        return round(sum(stop.cost for stop in self.fuel_stops), 2)


def find_candidates(line: RouteLine) -> list[Candidate]:
    """List the fuel stations lying along the route, in the order they are passed."""
    stations = FuelStation.objects.within(*line.bounds).values_list("id", "latitude", "longitude", "retail_price")
    candidates = []
    for station_id, latitude, longitude, price in stations:
        if (mile := line.locate(latitude, longitude)) is not None:
            candidates.append(Candidate(mile, float(price), station_id))
    return sorted(candidates)


def select_stops(candidates: list[Candidate], distance: float) -> list[tuple[Candidate, float]]:
    """
    Choose where to fuel up, returning each stop with the miles of fuel to buy there.

    Every stop buys just enough fuel to reach the next one, which makes the cheapest plan a shortest path
    over the stations in route order. A fixed penalty per stop avoids pulling over for marginal savings.
    """
    max_range, mpg = route_setting.VEHICLE_RANGE, route_setting.VEHICLE_MPG
    penalty, reserve = route_setting.STOP_PENALTY, route_setting.RESERVE_RANGE
    if not candidates or candidates[0].mile > max_range:
        raise PlanningError(OUT_OF_RANGE.format(mile=0))

    # The tank starts empty, so the trip begins at a station within reach of the reserve, or else the nearest one.
    # These are treated as being at mile 0, so that they also pay for the few miles driven to reach them.
    first_stops = sum(candidate.mile <= reserve for candidate in candidates) or 1
    positions = [0.0] * first_stops + [candidate.mile for candidate in candidates[first_stops:]]
    costs = [float(penalty)] * first_stops + [inf] * (len(candidates) - first_stops)
    previous = [None] * len(candidates)

    best_cost, last_stop = inf, None
    for index, stop in enumerate(candidates):
        if costs[index] == inf:
            continue
        rate = stop.price / mpg
        for upcoming in range(index + 1, len(candidates)):
            leg = positions[upcoming] - positions[index]
            if leg > max_range:
                break
            cost = costs[index] + rate * leg + penalty
            if leg and cost < costs[upcoming]:
                costs[upcoming], previous[upcoming] = cost, index
        final_leg = distance - positions[index]
        if final_leg <= max_range and costs[index] + rate * final_leg < best_cost:
            best_cost, last_stop = costs[index] + rate * final_leg, index
    if last_stop is None:
        # Report the last station that can be reached, which is where the vehicle would run dry
        reached = max(stop.mile for stop, cost in zip(candidates, costs, strict=True) if cost < inf)
        raise PlanningError(OUT_OF_RANGE.format(mile=reached))

    path = []
    while last_stop is not None:
        path.append(last_stop)
        last_stop = previous[last_stop]
    path.reverse()
    targets = [*(positions[index] for index in path[1:]), distance]
    return [(candidates[index], target - positions[index]) for index, target in zip(path, targets, strict=True)]


def build_plan(start: Location, finish: Location) -> RoutePlan:
    """Plan the drive between two locations along with the cheapest places to fuel up on the way."""
    route = routing.fetch_route(start, finish)
    if route is None:
        raise PlanningError(NO_ROUTE)
    line = RouteLine(decode_polyline(route.polyline), route.distance, route_setting.STATION_SEARCH_RADIUS)
    purchases = select_stops(find_candidates(line), route.distance)

    stations = FuelStation.objects.in_bulk([candidate.station_id for candidate, _ in purchases])
    fuel_stops = []
    for candidate, miles in purchases:
        gallons = miles / route_setting.VEHICLE_MPG
        fuel_stops.append(
            FuelStop(
                station=stations[candidate.station_id],
                mile_marker=round(candidate.mile, 1),
                gallons=round(gallons, 2),
                cost=round(gallons * candidate.price, 2),
            )
        )
    return RoutePlan(
        start=start,
        finish=finish,
        distance_miles=round(route.distance, 1),
        duration_hours=round(route.duration, 2),
        polyline=route.polyline,
        fuel_stops=fuel_stops,
    )


def plan_route(start: Location, finish: Location) -> RoutePlan:
    """Plan a route once. Roads and prices rarely change, so every request between the same two locations reuses it."""
    cache_key = generate_key("PLAN", f"{start}:{finish}")
    return cache.get_or_set(cache_key, lambda: build_plan(start, finish), route_setting.ROUTE_CACHE_TIMEOUT)
