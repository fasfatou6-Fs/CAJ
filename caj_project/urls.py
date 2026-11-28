from django.conf import settings
from django.conf.urls.static import static
from django.contrib import admin
from django.contrib.auth import views as auth_views
from django.urls import include, path

from dossiers import views as dossier_views

urlpatterns = [
    path("connexion/", auth_views.LoginView.as_view(), name="login"),
    path("inscription/", dossier_views.inscription, name="inscription"),
    path("deconnexion/", auth_views.LogoutView.as_view(), name="logout"),
    path("admin/", admin.site.urls),
    path("analyses/", include("analyses.urls")),
    path("", include("dossiers.urls")),
]

if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)