from django.conf import settings
from django.contrib import admin
from django.urls import include, path, re_path
from django.views.static import serve

from app.health import health_live, health_ready

FRONTEND_DIR = settings.BASE_DIR.parent / "frontend"


def serve_frontend(request, path="index.html"):
    resp = serve(request, path=path, document_root=FRONTEND_DIR)
    resp["Cache-Control"] = "no-store, no-cache, must-revalidate, max-age=0"
    return resp


urlpatterns = [
    path("health/live/", health_live, name="health-live"),
    path("health/ready/", health_ready, name="health-ready"),
    path("admin/", admin.site.urls),
    path("api/v1/", include("users.urls")),
    path("api/v1/", include("sector.urls")),
    path("api/v1/", include("reports.urls")),
    path("api/v1/", include("ai_docs.urls")),
    path("", serve_frontend, {"path": "index.html"}),
    re_path(
        r"^(?P<path>(?!api/|admin/|health/|static/).+)$",
        serve_frontend,
    ),
]
