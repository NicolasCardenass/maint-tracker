from django.contrib import admin
from django.urls import include, path
from rest_framework.routers import SimpleRouter

from assets.views import AssetViewSet, LocationViewSet
from config.health import HealthView

router = SimpleRouter(trailing_slash=False)
router.register("locations", LocationViewSet)
router.register("assets", AssetViewSet)

urlpatterns = [
    path("admin/", admin.site.urls),
    path("api/health", HealthView.as_view()),
    path("api/", include(router.urls)),
]
