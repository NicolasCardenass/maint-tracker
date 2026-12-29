from django.contrib import admin

from assets.models import Asset, Location


@admin.register(Location)
class LocationAdmin(admin.ModelAdmin):
    search_fields = ("name",)


@admin.register(Asset)
class AssetAdmin(admin.ModelAdmin):
    list_display = ("code", "name", "location", "criticality", "running_since", "retired_on")
    list_filter = ("location", "criticality")
    list_select_related = ("location",)
    search_fields = ("code", "name")
