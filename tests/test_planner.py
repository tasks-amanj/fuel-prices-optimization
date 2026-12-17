import pytest

from fuelroute.planner import Candidate, PlanningError, select_stops


def make_candidates(*stations: tuple[float, float]) -> list[Candidate]:
    return [Candidate(mile, price, index) for index, (mile, price) in enumerate(stations, start=1)]


def get_plan(purchases: list[tuple[Candidate, float]]) -> list[tuple[int, float]]:
    return [(candidate.station_id, miles) for candidate, miles in purchases]


class TestSelectStops:
    def test_short_trip_needs_a_single_stop(self):
        purchases = select_stops(make_candidates((0, 3.0)), distance=200)
        assert get_plan(purchases) == [(1, 200)]

    def test_starts_at_the_cheapest_station_within_the_reserve(self):
        purchases = select_stops(make_candidates((2, 3.5), (20, 3.0), (30, 3.2)), distance=200)
        assert get_plan(purchases) == [(2, 200)]

    def test_starts_at_the_nearest_station_when_none_is_within_the_reserve(self):
        # The first stop also pays for the miles driven to reach it
        purchases = select_stops(make_candidates((100, 3.0), (150, 3.0)), distance=300)
        assert get_plan(purchases) == [(1, 300)]

    def test_legs_never_exceed_the_vehicle_range(self):
        candidates = make_candidates(*((mile, 3.0) for mile in range(0, 1200, 100)))
        purchases = select_stops(candidates, distance=1200)
        assert len(purchases) == 3
        assert all(miles <= 500 for _, miles in purchases)

    @pytest.mark.parametrize("distance", [90, 480, 1234.5, 2799])
    def test_buys_all_the_fuel_burned_on_the_trip(self, distance):
        candidates = make_candidates(*((mile, 3.0 + (mile % 7) / 10) for mile in range(0, 2800, 40)))
        purchases = select_stops(candidates, distance=distance)
        assert sum(miles for _, miles in purchases) == pytest.approx(distance)

    def test_buys_just_enough_to_reach_cheaper_fuel(self):
        candidates = make_candidates((0, 3.5), (200, 2.5), (450, 3.5))
        purchases = select_stops(candidates, distance=900)
        assert get_plan(purchases) == [(1, 200), (2, 250), (3, 450)]

    def test_skips_stops_with_marginal_savings(self):
        # Stopping at the second station saves 30 cents, less than the penalty for an extra stop
        purchases = select_stops(make_candidates((0, 3.0), (100, 2.99)), distance=400)
        assert get_plan(purchases) == [(1, 400)]

    def test_stops_for_any_saving_without_a_penalty(self, settings):
        settings.FUELROUTE = {"STOP_PENALTY": 0}
        purchases = select_stops(make_candidates((0, 3.0), (100, 2.99)), distance=400)
        assert get_plan(purchases) == [(1, 100), (2, 300)]

    def test_respects_vehicle_settings(self, settings):
        settings.FUELROUTE = {"VEHICLE_RANGE": 200}
        candidates = make_candidates((0, 3.0), (150, 3.0), (300, 3.0))
        assert len(select_stops(candidates, distance=450)) == 3

    @pytest.mark.parametrize(
        "stations, distance, mile",
        [
            ([], 100, 0),  # No stations at all
            ([(600, 3.0)], 700, 0),  # First station is out of reach
            ([(0, 3.0), (300, 3.0), (900, 3.0)], 1000, 300),  # Gap in the middle
            ([(0, 3.0), (300, 3.0)], 900, 300),  # Finish is out of reach
        ],
    )
    def test_no_station_within_range(self, stations, distance, mile):
        with pytest.raises(PlanningError, match=f"after mile {mile} of this route"):
            select_stops(make_candidates(*stations), distance=distance)
