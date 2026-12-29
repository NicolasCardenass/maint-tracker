from typing import Any

from django.db import transaction
from django.db.models import QuerySet
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.viewsets import ModelViewSet

from assets.models import Asset, Location
from assets.serializers import AssetSerializer, LocationSerializer


class LocationViewSet(ModelViewSet[Location]):
    queryset = Location.objects.all()
    serializer_class = LocationSerializer
    http_method_names = ("get", "post", "patch", "delete", "head", "options")


class AssetViewSet(ModelViewSet[Asset]):
    queryset = Asset.objects.select_related("location")
    serializer_class = AssetSerializer
    http_method_names = ("get", "post", "patch", "delete", "head", "options")

    def get_queryset(self) -> QuerySet[Asset]:
        queryset = super().get_queryset()
        if self.action == "partial_update":
            # Two people editing the same asset: the second waits and starts from what the first
            # saved, instead of writing the old values back.
            queryset = queryset.select_for_update(of=("self",), no_key=True)
        return queryset

    @transaction.atomic
    def partial_update(self, request: Request, *args: Any, **kwargs: Any) -> Response:
        return super().partial_update(request, *args, **kwargs)
