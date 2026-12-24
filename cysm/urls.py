from django.conf import settings
from django.contrib import admin
from django.urls import include, path, re_path
from django.views.static import serve
from drf_spectacular.views import (
    SpectacularAPIView,
    SpectacularRedocView,
    SpectacularSwaggerView,
)

from registeration.urls import urlpatterns as reg_urls
from program.urls import urlpatterns as program_urls
from userauth.urls import urlpatterns as userauth_urls

def serve_media(request, path):
    return serve(request, path, document_root=settings.MEDIA_ROOT)


urlpatterns = [
   
    # YOUR PATTERNS
    path("api/schema/", SpectacularAPIView.as_view(), name="schema"),
    # Optional UI:
    path("", SpectacularSwaggerView.as_view(url_name="schema"), name="swagger-ui"),
    path(
        "api/schema/redoc/",
        SpectacularRedocView.as_view(url_name="schema"),
        name="redoc",
    ),

    path("admin/", admin.site.urls),
    path("reg/", include(reg_urls)),
    path("program/", include(program_urls)),
    path("blog/", include("blog.urls")),
    path("user_auth/", include(userauth_urls)),
    re_path(r"^media/(?P<path>.*)$", serve_media),
]