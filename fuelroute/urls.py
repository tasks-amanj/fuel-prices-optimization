from django.urls import path

from fuelroute import views

urlpatterns = [
    path("route", views.RoutePlanView.as_view(), name="route_plan"),
    path("route/map", views.RouteMapView.as_view(), name="route_map"),
]
