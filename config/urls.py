from django.contrib import admin
from django.urls import include, path

from config.api import api
from config.health import health

urlpatterns = [
    path("health", health),
    path("admin/", admin.site.urls),
    path("_allauth/", include("allauth.headless.urls")),
    path("api/v1/", api.urls),
]
