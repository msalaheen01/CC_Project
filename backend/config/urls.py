from django.contrib import admin
from django.urls import include, path

from api.views import health

urlpatterns = [
    path("api/", include("api.urls")),
    path("admin/", admin.site.urls),
    path("api/health/", health, name="health"),
]
