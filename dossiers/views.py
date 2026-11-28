from pathlib import Path

from django.contrib import messages
from django.contrib.auth import login
from django.contrib.auth.decorators import login_required
from django.contrib.auth.forms import UserCreationForm
from django.shortcuts import get_object_or_404, redirect, render

from analyses.models import DocumentPiece, DossierJuridique
from analyses.moteur import classifier
from dossiers.extraction import extraire_texte

EXTENSIONS_AUTORISEES = {".pdf", ".docx"}
TAILLE_MAX = 10 * 1024 * 1024  # 10 Mo


def dossiers_de(user):
    qs = DossierJuridique.objects.all()
    return qs if user.is_superuser else qs.filter(proprietaire=user)


def dossier_autorise(request, pk):
    return get_object_or_404(dossiers_de(request.user), pk=pk)


def importer_fichiers(request, dossier, fichiers, type_doc="autre"):
    ajoutes = 0
    for f in fichiers:
        ext = Path(f.name).suffix.lower()
        if ext not in EXTENSIONS_AUTORISEES:
            messages.warning(request, f"« {f.name} » ignoré : seuls .pdf et .docx sont acceptés.")
            continue
        if f.size > TAILLE_MAX:
            messages.warning(request, f"« {f.name} » ignoré : fichier supérieur à 10 Mo.")
            continue
        doc = DocumentPiece.objects.create(
            dossier=dossier, nom=f.name, type_document=type_doc, fichier=f
        )
        doc.contenu_extrait = extraire_texte(doc.fichier.path)
        if doc.type_document == "autre" and doc.contenu_extrait:
            doc.type_document = classifier(doc.contenu_extrait)
        doc.save(update_fields=["contenu_extrait", "type_document"])
        ajoutes += 1
    return ajoutes


@login_required
def liste_dossiers(request):
    dossiers = dossiers_de(request.user).prefetch_related("documents")
    return render(request, "dossiers/liste.html", {"dossiers": dossiers})


@login_required
def creer_dossier(request):
    ctx = {"domaines": DossierJuridique.DOMAINE_CHOICES, "types_doc": DocumentPiece.TYPE_CHOICES}
    if request.method == "POST":
        titre = request.POST.get("titre", "").strip()
        domaine = request.POST.get("domaine", "travail")
        resume = request.POST.get("resume", "").strip()
        if not titre:
            messages.error(request, "Le titre du dossier est obligatoire.")
            return render(request, "dossiers/creer.html", {**ctx, "titre": titre, "domaine": domaine, "resume": resume})
        dossier = DossierJuridique.objects.create(
            proprietaire=request.user, titre=titre, domaine=domaine, resume=resume
        )
        n = importer_fichiers(request, dossier, request.FILES.getlist("fichiers"))
        messages.success(request, f"Dossier créé avec succès ({n} pièce(s) importée(s)).")
        return redirect("dossiers:detail", pk=dossier.pk)
    return render(request, "dossiers/creer.html", ctx)


@login_required
def detail_dossier(request, pk):
    dossier = dossier_autorise(request, pk)
    if request.method == "POST":
        n = importer_fichiers(
            request, dossier, request.FILES.getlist("fichiers"), request.POST.get("type_document", "autre")
        )
        if n:
            messages.success(request, f"{n} nouvelle(s) pièce(s) ajoutée(s) au dossier.")
        return redirect("dossiers:detail", pk=dossier.pk)
    analyse = dossier.analyses.first()
    return render(
        request,
        "dossiers/detail.html",
        {
            "dossier": dossier,
            "documents": dossier.documents.all(),
            "analyse": analyse,
            "donnees": analyse.donnees_json if analyse else None,
            "types_doc": DocumentPiece.TYPE_CHOICES,
        },
    )


def accueil(request):
    ctx = {}
    if request.user.is_authenticated:
        d = dossiers_de(request.user)
        ctx = {"nb_dossiers": d.count(), "recents": d[:4],
               "nb_pieces": DocumentPiece.objects.filter(dossier__in=d).count()}
    return render(request, "accueil.html", ctx)


def inscription(request):
    if request.user.is_authenticated:
        return redirect("dossiers:liste")
    form = UserCreationForm(request.POST or None)
    for f in form.fields.values():
        f.widget.attrs["class"] = "form-control"
    if request.method == "POST" and form.is_valid():
        login(request, form.save())
        messages.success(request, "Compte créé. Bienvenue sur CAJ !")
        return redirect("dossiers:liste")
    return render(request, "registration/inscription.html", {"form": form})
