from rest_framework import serializers

from fuelroute.fields import LocationField
from fuelroute.models import FuelStation


class RouteQuerySerializer(serializers.Serializer):
    start = LocationField(max_length=200)
    finish = LocationField(max_length=200)

    def validate(self, attrs):
        start, finish = attrs["start"], attrs["finish"]
        if (start.latitude, start.longitude) == (finish.latitude, finish.longitude):
            raise serializers.ValidationError({"finish": "Start and finish must be different locations."})
        return attrs


class LocationSerializer(serializers.Serializer):
    name = serializers.CharField(read_only=True)
    latitude = serializers.FloatField(read_only=True)
    longitude = serializers.FloatField(read_only=True)


class FuelStationSerializer(serializers.ModelSerializer):
    # Plans are cached and embedded in the map page, so they only hold plain JSON types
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
