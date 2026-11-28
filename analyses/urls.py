from django.urls import path
from . import views

app_name = "analyses"

urlpatterns = [
    path("dossier/<int:pk>/analyser/", views.lancer_analyse, name="lancer"),
    path("bibliotheque/ajouter/", views.ajouter_source, name="ajouter_source"),
    path("dossier/<int:pk>/demo/", views.lancer_analyse_demo, name="lancer_demo"),
    path("dossier/<int:pk>/comparaison/", views.comparaison, name="comparaison"),
    path("dossier/<int:pk>/rapport.pdf", views.rapport_pdf, name="rapport"),
    path("recherche/", views.recherche_juridique, name="recherche"),
    path("tableau-de-bord/", views.tableau_de_bord, name="tableau_de_bord"),
]
