from urllib.parse import urlencode

from django.urls import reverse
from rest_framework import serializers

from fuelroute import planner
from fuelroute.fields import LocationField
from fuelroute.models import FuelStation


class RouteQuerySerializer(serializers.Serializer):
    """Validates the `start` and `finish` locations of a trip and plans the route between them."""

    start = LocationField(max_length=200)
    finish = LocationField(max_length=200)

    def validate(self, attrs):
        start, finish = attrs["start"], attrs["finish"]
        if (start.latitude, start.longitude) == (finish.latitude, finish.longitude):
            raise serializers.ValidationError({"finish": ["Start and finish must be different locations."]})
        return attrs

    def create(self, validated_data):
        try:
            return planner.plan_route(**validated_data)
        except planner.PlanningError as e:
            raise serializers.ValidationError({"route": [str(e)]}) from e


class LocationSerializer(serializers.Serializer):
    name = serializers.CharField(read_only=True)
    latitude = serializers.FloatField(read_only=True)
    longitude = serializers.FloatField(read_only=True)


class FuelStationSerializer(serializers.ModelSerializer):
    # A float, as the map page embeds the plan as JSON, where a decimal would turn into a string
    retail_price = serializers.FloatField(read_only=True)

    class Meta:
        model = FuelStation
        fields = ["opis_id", "name", "address", "city", "state", "retail_price", "latitude", "longitude"]
        read_only_fields = fields


class FuelStopSerializer(serializers.Serializer):
    station = FuelStationSerializer(read_only=True)
    mile_marker = serializers.FloatField(read_only=True)
    gallons = serializers.FloatField(read_only=True)
    cost = serializers.FloatField(read_only=True)


class RoutePlanSerializer(serializers.Serializer):
    """Read-only serializer for a planned route. Distances are in miles and money in dollars."""

    start = LocationSerializer(read_only=True)
    finish = LocationSerializer(read_only=True)
    distance_miles = serializers.FloatField(read_only=True)
    duration_hours = serializers.FloatField(read_only=True)
    fuel_stops = FuelStopSerializer(many=True, read_only=True)
    total_gallons = serializers.FloatField(read_only=True)
    total_cost = serializers.FloatField(read_only=True)
    polyline = serializers.CharField(read_only=True)
    map_url = serializers.SerializerMethodField()

    def get_map_url(self, plan):
        request = self.context["request"]
        # The map is given the locations as they were requested, so that it resolves them the same way
        query = urlencode({field: request.query_params[field] for field in ("start", "finish")})
        return request.build_absolute_uri(f"{reverse('route_map')}?{query}")
