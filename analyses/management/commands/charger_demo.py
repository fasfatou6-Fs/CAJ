from pathlib import Path

from django.conf import settings
from django.contrib.auth.models import User
from django.core.files import File
from django.core.management.base import BaseCommand

from analyses.models import DocumentPiece, DossierJuridique
from analyses.moteur import analyser_dossier, classifier
from analyses.services import enregistrer_resultat_json
from dossiers.extraction import extraire_texte


class Command(BaseCommand):
    help = "Crée un dossier de démonstration (licenciement fictif) avec les 3 pièces de documents_test/."

    def add_arguments(self, parser):
        parser.add_argument("--utilisateur", default="demo")

    def handle(self, *args, **opts):
        user, cree = User.objects.get_or_create(username=opts["utilisateur"])
        if cree:
            user.set_password("demo1234")
            user.save()
            self.stdout.write("Utilisateur créé : %s / demo1234 (à changer)" % user.username)
        dossier = DossierJuridique.objects.create(
            proprietaire=user, titre="Litige de licenciement — dossier fictif", domaine="travail",
            resume="Dossier de démonstration : salarié licencié avec effet immédiat malgré un préavis contractuel.")
        for f in sorted((Path(settings.BASE_DIR) / "documents_test").iterdir()):
            with open(f, "rb") as fh:
                doc = DocumentPiece(dossier=dossier, nom=f.name)
                doc.fichier.save(f.name, File(fh), save=True)
            doc.contenu_extrait = extraire_texte(doc.fichier.path)
            doc.type_document = classifier(doc.contenu_extrait)
            doc.save()
        enregistrer_resultat_json(dossier, analyser_dossier(dossier))
        self.stdout.write(self.style.SUCCESS(f"Dossier de démonstration créé (id {dossier.pk})."))
