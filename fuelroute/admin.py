from django.contrib import admin

from fuelroute import models


class ReadOnlyAdmin(admin.ModelAdmin):
    """Records are imported with management commands, so the admin is only used to browse them."""

    list_filter = ("state",)

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False


class CityAdmin(ReadOnlyAdmin):
    list_display = ("name", "state", "latitude", "longitude")
    search_fields = ("name",)


class FuelStationAdmin(ReadOnlyAdmin):
    list_display = ("opis_id", "name", "city", "state", "retail_price")
    search_fields = ("=opis_id", "name", "city")


admin.site.register(models.City, CityAdmin)
admin.site.register(models.FuelStation, FuelStationAdmin)
