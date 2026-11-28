from django.urls import path
from . import views

app_name = "dossiers"

urlpatterns = [
    path("", views.accueil, name="accueil"),
    path("dossiers/", views.liste_dossiers, name="liste"),
    path("nouveau/", views.creer_dossier, name="creer"),
    path("<int:pk>/", views.detail_dossier, name="detail"),
]
