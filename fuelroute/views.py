from rest_framework import generics

from fuelroute import serializers
from fuelroute.renderers import RouteMapRenderer


class RoutePlanView(generics.RetrieveAPIView):
    """Returns the route between two locations, where to fuel up along it and what the fuel will cost."""

    serializer_class = serializers.RoutePlanSerializer
    query_serializer_class = serializers.RouteQuerySerializer

    def get_object(self):
        serializer = self.query_serializer_class(data=self.request.query_params)
        serializer.is_valid(raise_exception=True)
        return serializer.save()


class RouteMapView(RoutePlanView):
    """Draws the same plan, or the errors of the request, on an interactive map."""

    renderer_classes = [RouteMapRenderer]
