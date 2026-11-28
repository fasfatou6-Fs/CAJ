from django.conf import settings
from django.db import models


class DossierJuridique(models.Model):
    DOMAINE_CHOICES = [
        ("travail", "Droit du travail"),
        ("civil", "Droit civil"),
        ("penal", "Droit pénal"),
        ("commercial", "Droit commercial et des affaires"),
        ("famille", "Droit de la famille"),
        ("administratif", "Droit administratif"),
        ("procedures", "Procédures civiles et pénales"),
        ("ohada", "Droit OHADA"),
    ]

    proprietaire = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="dossiers",
        null=True,
        blank=True,
    )
    titre = models.CharField(max_length=255)
    domaine = models.CharField(max_length=50, choices=DOMAINE_CHOICES, default="travail")
    resume = models.TextField(blank=True)
    date_creation = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-date_creation"]

    def __str__(self):
        return self.titre


class DocumentPiece(models.Model):
    TYPE_CHOICES = [
        ("contrat", "Contrat de travail"),
        ("licenciement", "Lettre de licenciement"),
        ("echange", "Échanges écrits"),
        ("autre", "Autre pièce"),
    ]

    dossier = models.ForeignKey(
        DossierJuridique,
        on_delete=models.CASCADE,
        related_name="documents",
    )
    nom = models.CharField(max_length=255)
    type_document = models.CharField(max_length=30, choices=TYPE_CHOICES, default="autre")
    fichier = models.FileField(upload_to="dossiers/%Y/%m/")
    contenu_extrait = models.TextField(blank=True)
    date_ajout = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"{self.nom} ({self.dossier.titre})"


class SourceJuridique(models.Model):
    titre = models.CharField(max_length=255)
    juridiction = models.CharField(max_length=100, default="Mali")
    reference = models.CharField(max_length=150, blank=True)
    article = models.CharField(max_length=100, blank=True)
    contenu = models.TextField()
    url = models.URLField(blank=True)
    version = models.CharField(max_length=100, blank=True)
    date_verification = models.DateField(null=True, blank=True)

    def __str__(self):
        return f"{self.titre} - {self.article}" if self.article else self.titre


class ResultatAnalyse(models.Model):
    dossier = models.ForeignKey(
        DossierJuridique,
        on_delete=models.CASCADE,
        related_name="analyses",
    )
    donnees_json = models.JSONField(default=dict, blank=True)
    observations = models.TextField(blank=True)
    incoherences = models.TextField(blank=True)
    risques = models.TextField(blank=True)
    recommandations = models.TextField(blank=True)
    sources_juridiques = models.ManyToManyField(SourceJuridique, blank=True)
    date_analyse = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-date_analyse"]

    def __str__(self):
        return f"Analyse #{self.pk} - {self.dossier.titre}"


class ReferenceDocumentaire(models.Model):
    resultat = models.ForeignKey(
        ResultatAnalyse,
        on_delete=models.CASCADE,
        related_name="references",
    )
    document = models.ForeignKey(
        DocumentPiece,
        on_delete=models.CASCADE,
        related_name="references",
    )
    page_ou_passage = models.CharField(max_length=255)
    extrait = models.TextField(blank=True)

    def __str__(self):
        return f"{self.document.nom} - {self.page_ou_passage}"
