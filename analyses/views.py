from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.db.models import Count, Q
from django.http import HttpResponse
from django.shortcuts import redirect, render
from django.views.decorators.http import require_POST

from analyses.forms import SourceJuridiqueForm
from analyses.models import ResultatAnalyse, SourceJuridique
from analyses.moteur import analyser_dossier
from analyses.rapport import generer_rapport_pdf
from analyses.services import enregistrer_resultat_json, generer_json_demonstration
from dossiers.views import dossier_autorise, dossiers_de


@login_required
@require_POST
def lancer_analyse_demo(request, pk):
    dossier = dossier_autorise(request, pk)
    payload = generer_json_demonstration(dossier)
    resultat = enregistrer_resultat_json(dossier, payload)
    messages.success(request, f"Analyse (#{resultat.pk}) enregistrée pour ce dossier.")
    return redirect("dossiers:detail", pk=dossier.pk)


@login_required
@require_POST
def lancer_analyse(request, pk):
    dossier = dossier_autorise(request, pk)
    if not dossier.documents.exists():
        messages.warning(request, "Importez au moins une pièce avant de lancer l'analyse.")
        return redirect("dossiers:detail", pk=dossier.pk)
    resultat = enregistrer_resultat_json(dossier, analyser_dossier(dossier))
    messages.success(request, f"Analyse #{resultat.pk} terminée.")
    return redirect("dossiers:detail", pk=dossier.pk)


@login_required
def ajouter_source(request):
    form = SourceJuridiqueForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        form.save()
        messages.success(request, "Texte juridique ajouté à la bibliothèque.")
        return redirect("analyses:recherche")
    return render(request, "analyses/source_form.html", {"form": form})


@login_required
def comparaison(request, pk):
    dossier = dossier_autorise(request, pk)
    documents = list(dossier.documents.all())
    ids = {str(d.pk): d for d in documents}
    gauche = ids.get(request.GET.get("a")) or (documents[0] if documents else None)
    droite = ids.get(request.GET.get("b")) or (documents[1] if len(documents) > 1 else gauche)
    analyse = dossier.analyses.first()
    incoherences = (analyse.donnees_json.get("incoherences", []) if analyse else [])
    return render(request, "analyses/comparaison.html", {
        "dossier": dossier, "documents": documents, "gauche": gauche, "droite": droite,
        "incoherences": incoherences,
    })


@login_required
def recherche_juridique(request):
    q = request.GET.get("q", "").strip()
    resultats = SourceJuridique.objects.all()[:100]
    if q:
        resultats = SourceJuridique.objects.filter(
            Q(titre__icontains=q) | Q(article__icontains=q) | Q(contenu__icontains=q) | Q(reference__icontains=q)
        )
    return render(request, "analyses/recherche.html", {"q": q, "resultats": resultats})


@login_required
def tableau_de_bord(request):
    dossiers = dossiers_de(request.user)
    analyses = ResultatAnalyse.objects.filter(dossier__in=dossiers)
    nb_incoh = nb_risques = 0
    for a in analyses:
        nb_incoh += len(a.donnees_json.get("incoherences", []))
        nb_risques += len(a.donnees_json.get("audit", {}).get("risques", []))
    par_domaine = dossiers.values("domaine").annotate(n=Count("id")).order_by("-n")
    libelles = dict(dossiers.model.DOMAINE_CHOICES)
    return render(request, "analyses/tableau_de_bord.html", {
        "nb_dossiers": dossiers.count(),
        "nb_documents": sum(d.documents.count() for d in dossiers),
        "nb_analyses": analyses.count(),
        "nb_incoh": nb_incoh,
        "nb_risques": nb_risques,
        "nb_sources": SourceJuridique.objects.count(),
        "par_domaine": [(libelles.get(x["domaine"], x["domaine"]), x["n"]) for x in par_domaine],
        "recents": dossiers[:5],
    })


@login_required
def rapport_pdf(request, pk):
    dossier = dossier_autorise(request, pk)
    analyse = dossier.analyses.first()
    if not analyse:
        messages.warning(request, "Lancez d'abord l'analyse avant de générer le rapport.")
        return redirect("dossiers:detail", pk=dossier.pk)
    pdf = generer_rapport_pdf(dossier, analyse.donnees_json)
    rep = HttpResponse(pdf, content_type="application/pdf")
    rep["Content-Disposition"] = f'inline; filename="rapport_caj_{dossier.pk}.pdf"'
    return rep
