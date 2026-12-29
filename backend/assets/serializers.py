from typing import Any

from rest_framework import serializers
from rest_framework.validators import UniqueValidator

from assets.models import Asset, Location


class LocationSerializer(serializers.ModelSerializer[Location]):
    name = serializers.CharField(
        max_length=100,
        validators=[
            UniqueValidator(
                Location.objects.all(),
                message="There is already a location with this name.",
                lookup="iexact",
            )
        ],
    )

    class Meta:
        model = Location
        fields = ("id", "name")


class AssetSerializer(serializers.ModelSerializer[Asset]):
    location_name = serializers.CharField(source="location.name", read_only=True)

    class Meta:
        model = Asset
        fields = (
            "id",
            "code",
            "name",
            "location",
            "location_name",
            "criticality",
            "running_since",
            "retired_on",
        )

    def validate(self, attrs: dict[str, Any]) -> dict[str, Any]:
        # A PATCH may bring only one of the dates; the other is the one already saved.
        running_since = attrs.get("running_since", getattr(self.instance, "running_since", None))
        retired_on = attrs.get("retired_on", getattr(self.instance, "retired_on", None))
        if running_since and retired_on and retired_on < running_since:
            raise serializers.ValidationError(
                {"retired_on": "An asset can't be retired before it starts running."}
            )
        return attrs
