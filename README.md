# Fuel Route API

A Django API that plans a road trip between two locations in the USA. For a start and a finish it returns the
driving route, the most cost effective places to fuel up along it and the total money spent on fuel.

![Route from New York to Los Angeles with its fuel stops](docs/route-map.jpg)

## Quick start

Requires Python 3.12+ and [uv](https://docs.astral.sh/uv/). Dependencies are declared in `pyproject.toml`
(`requirements.txt` holds the assignment brief).

```bash
make setup   # install dependencies, create the database, load the cities and the fuel prices
make run     # start the server on http://127.0.0.1:8000
```

<details>
<summary>The same steps without <code>make</code></summary>

```bash
uv sync
uv run python manage.py migrate
uv run python manage.py loadcities
uv run python manage.py loadfuelprices
uv run python manage.py runserver
```

</details>

Then open <http://127.0.0.1:8000/api/v1/route/map?start=New+York,+NY&finish=Los+Angeles,+CA> in a browser, or import
[`postman/fuelroute.postman_collection.json`](postman/fuelroute.postman_collection.json) into Postman.

## API

### `GET /api/v1/route`

| Parameter | Description                                                                                         |
|-----------|-----------------------------------------------------------------------------------------------------|
| `start`   | Where the trip begins: `City, ST`, `latitude,longitude` or any other address or place in the USA.   |
| `finish`  | Where the trip ends, in any of the same formats.                                                    |

```
GET /api/v1/route?start=Chicago, IL&finish=Houston, TX
```

```json
{
  "start": {"name": "Chicago, IL", "latitude": 41.85, "longitude": -87.6861},
  "finish": {"name": "Houston, TX", "latitude": 29.834, "longitude": -95.4342},
  "distance_miles": 1082.5,
  "duration_hours": 19.86,
  "fuel_stops": [
    {
      "station": {
        "opis_id": 70108,
        "name": "RICKY ROCKETS FUEL CENTER",
        "address": "SR-50 & SR-83",
        "city": "Midlothian",
        "state": "IL",
        "retail_price": 3.149,
        "latitude": 41.635,
        "longitude": -87.7362
      },
      "mile_marker": 18.0,
      "gallons": 44.87,
      "cost": 141.3
    },
    {"station": {"name": "DEERFIELD TRAVEL CENTER", "...": "..."}, "mile_marker": 448.7, "gallons": 34.28, "cost": 102.01},
    {"station": {"name": "Quiktrip #7900", "...": "..."}, "mile_marker": 791.5, "gallons": 29.11, "cost": 83.15}
  ],
  "total_gallons": 108.26,
  "total_cost": 326.46,
  "polyline": "{yl~FbeevO?a@O?Q??_@?c@PAh@?D?h@AR?D?`@?...",
  "map_url": "http://127.0.0.1:8000/api/v1/route/map?start=Chicago%2C+IL&finish=Houston%2C+TX"
}
```

- `fuel_stops` are in driving order. Each one has the `gallons` to buy there and their `cost`, the price being the
  station's `retail_price` per gallon. `mile_marker` is where the route passes the station.
- `total_cost` is the total money spent on fuel, in dollars.
- `polyline` is the route as an [encoded polyline](https://developers.google.com/maps/documentation/utilities/polylinealgorithm)
  with 5 decimals of precision.

### `GET /api/v1/route/map`

Takes the same parameters and returns the plan as an HTML page: the route on an interactive map, a marker for
every fuel stop and a summary of the costs. Every JSON response links to it in `map_url`.

### Errors

A trip that cannot be planned is answered with `400` and the messages for what is wrong with it, such as
`{"finish": ["This field is required."]}`.

| Status | Messages for      | When                                                                                    |
|--------|-------------------|-----------------------------------------------------------------------------------------|
| `400`  | `start`, `finish` | The location is missing or cannot be found in the USA, or both are the same.            |
| `400`  | `route`           | No road connects the two locations, or the vehicle would run dry: the price list has no station within range of some point of the route. |
| `503`  | `detail`          | The routing or geocoding service cannot be reached.                                     |

The map answers with the same status and shows the messages on the page.

## How it works

1. **Locations are resolved without an API call.** `City, ST` is looked up in a local table of 29,541 US cities,
   ignoring case, punctuation and abbreviations (`St. Louis, MO`, `ft worth tx`). Coordinates are used as they
   are. Only other inputs, such as street addresses, are sent to a geocoder, once each. A city given without its
   state (`New York`) is only geocoded to find that state and is then taken from the same table, so it is the
   same place, with the same plan, as `New York, NY`.
2. **The route comes from a single call** to the free [OSRM](https://project-osrm.org/) API, which returns the
   distance, the driving time and the full geometry of the road.
3. **Stations along the route are found locally.** The price list has no coordinates, so every station is placed
   at the coordinates of its city when the file is imported. The route is cut into mile markers held in a grid,
   which finds the stations within 5 miles of the road, and the mile at which each is passed, without comparing
   every station with every point of the route.
4. **The stops are chosen with dynamic programming.** Every stop buys just enough fuel to reach the next one,
   so the cheapest plan is a shortest path over the stations in route order, with legs of at most 500 miles.
   A $5 penalty per stop keeps the plan from pulling over to save a few cents.
5. **Plans are cached**, so repeating a request makes no external call at all.

"Optimal" here means cost effective, not the absolute minimum, for two reasons: cheap fuel is never carried past
the next stop, and the penalty gives up a few dollars for fewer stops. From New York to Los Angeles the lowest cost
any plan could reach is $856.40, which takes 16 stops. The plan returned costs $868.33 (1.4% more) with 7 stops,
and over six long routes it stayed within 1.4% of that minimum. Setting `STOP_PENALTY` to `0` removes the penalty:
the same trip then costs $865.44 with 11 stops.

## Assumptions

- The vehicle drives 500 miles on a full tank at 10 miles per gallon, so the tank holds 50 gallons.
- The tank starts empty, apart from a reserve to reach a first station within 25 miles. That first stop also pays
  for the miles driven to reach it, so the fuel bought always equals the fuel burned: `distance / 10` gallons.
  When there is no station that close to the start, the first stop is the nearest one down the route.
- A station within 5 miles of the route counts as being on it, and the detour to reach it is not counted.
- A station listed several times in the price list gets the average of its prices. The 112 Canadian stations are
  left out.
- The price list only has 8 stations in California, all in the desert of its south-east corner. Routes that stay
  on the West Coast for more than 500 miles therefore cannot be planned and answer `400`.

## Performance

Measured on a laptop with the development server.

| Request                       | Time                                                                    |
|-------------------------------|-------------------------------------------------------------------------|
| Repeated route (cached)       | 2 to 6 ms                                                               |
| New route, work done locally  | 30 to 80 ms, the latter for a coast to coast route                      |
| New route, in total           | typically 0.5 to 2 s, nearly all of it waiting for the public OSRM server |

| Input                                    | External calls                                                          |
|------------------------------------------|-------------------------------------------------------------------------|
| Two cities as `City, ST`, or coordinates | 1 (routing)                                                             |
| Two addresses, or cities without a state | 3 at most (routing and one geocoding call per location, the first time) |
| A route planned before                   | 0                                                                       |

The public OSRM server is a shared demo without any guarantee. `ROUTING_URL` can point to any other OSRM instance.

## Configuration

The defaults live in [`fuelroute/settings.py`](fuelroute/settings.py) and can be overridden with the `FUELROUTE`
setting of the project.

| Setting                 | Default                               | Description                                             |
|-------------------------|---------------------------------------|---------------------------------------------------------|
| `VEHICLE_RANGE`         | `500`                                 | Miles driven on a full tank.                            |
| `VEHICLE_MPG`           | `10`                                  | Miles driven per gallon.                                |
| `RESERVE_RANGE`         | `25`                                  | Miles the vehicle can drive to reach its first stop.    |
| `STATION_SEARCH_RADIUS` | `5`                                   | Miles a station can be away from the route.             |
| `STOP_PENALTY`          | `5`                                   | Dollars an extra stop must save to be worth making.     |
| `ROUTING_URL`           | `https://router.project-osrm.org`     | OSRM server, also read from the environment.            |
| `GEOCODING_URL`         | `https://nominatim.openstreetmap.org` | Nominatim server.                                       |
| `ROUTE_CACHE_TIMEOUT`   | `3600`                                | Seconds a plan is kept in the cache.                    |

## Project layout

```
backend/                  Django project (settings, URLs)
fuelroute/
  models.py               City and FuelStation, both built on an abstract GeoModel
  fields.py               LocationField, which turns the text of a request into coordinates
  serializers.py          Request validation, its errors and the response format
  views.py                The JSON and the map views, which only call the serializers
  renderers.py            Draws the plan, or the errors of a request, on the map page
  planner.py              Finds the stations along a route, chooses the stops and caches the plan
  settings.py             Defaults of the FUELROUTE setting
  management/             CSV import commands, sharing one base command
  utils/geometry.py       Polyline decoding and the grid of mile markers
  utils/services/         Clients of the routing and geocoding APIs
  templates/              The map page
data/                     The supplied fuel prices and the US city coordinates
postman/                  Postman collection
tests/                    Test suite, which never calls the external services
```

## Development

```bash
make test     # run the tests
make format   # lint and format with ruff
```

Stations and cities can be browsed in the Django admin at `/admin/`, after creating a user with
`uv run python manage.py createsuperuser`.

## Data and attribution

- `data/fuel-prices.csv` is the price list supplied with the assignment, unchanged.
- `data/us-cities.csv` is derived from the [GeoNames](https://www.geonames.org/) postal code data, licensed under
  [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). Each city is placed at the median of its ZIP codes.
- Routing by [OSRM](https://project-osrm.org/). Map tiles and geocoding © [OpenStreetMap](https://www.openstreetmap.org/copyright) contributors.
