from django.core.cache import cache
from django.urls import reverse
from rest_framework.exceptions import APIException
from rest_framework.generics import GenericAPIView
from rest_framework.renderers import TemplateHTMLRenderer
from rest_framework.response import Response

from fuelroute import planner, serializers
from fuelroute.settings import route_setting
from fuelroute.utils import generate_key


class RoutePlanMixin:
    """Mixin to plan the route between the `start` and `finish` locations given in the query string"""

    serializer_class = serializers.RouteQuerySerializer
    plan_serializer_class = serializers.RoutePlanSerializer

    def get_route_plan(self) -> dict:
        serializer = self.get_serializer(data=self.request.query_params)
        serializer.is_valid(raise_exception=True)
        start, finish = serializer.validated_data["start"], serializer.validated_data["finish"]
        # Roads and prices rarely change, so a plan is reused by every request between the same two locations
        return cache.get_or_set(
            generate_key("PLAN", f"{start}:{finish}"),
            lambda: self.plan_serializer_class(planner.plan_route(start, finish)).data,
            route_setting.ROUTE_CACHE_TIMEOUT,
        )


class RoutePlanView(RoutePlanMixin, GenericAPIView):
    """Returns the route between two locations, where to fuel up along it and what the fuel will cost."""

    def get(self, request, *args, **kwargs):
        map_url = f"{reverse('route_map')}?{request.query_params.urlencode()}"
        return Response({**self.get_route_plan(), "map_url": request.build_absolute_uri(map_url)})


class RouteMapView(RoutePlanMixin, GenericAPIView):
    """Renders the planned route and its fuel stops on an interactive map."""

    renderer_classes = [TemplateHTMLRenderer]
    template_name = "fuelroute/map.html"

    def get(self, request, *args, **kwargs):
        try:
            return Response({"plan": self.get_route_plan(), "error": None})
        except APIException as e:
            # Errors are shown on the page itself, as a browser has no use for a JSON error body
            return Response({"plan": None, "error": e.detail}, status=e.status_code)
