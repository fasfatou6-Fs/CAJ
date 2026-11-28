from pathlib import Path

from django.contrib.auth.models import User
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase, override_settings
import tempfile

from analyses.models import DossierJuridique

DOCS = Path(__file__).resolve().parent.parent / "documents_test"


@override_settings(MEDIA_ROOT=tempfile.mkdtemp())
class ParcoursCAJ(TestCase):
    def setUp(self):
        self.u1 = User.objects.create_user("fatou", password="x")
        self.u2 = User.objects.create_user("autre", password="x")
        self.client.login(username="fatou", password="x")

    def _fichier(self, nom):
        return SimpleUploadedFile(nom, (DOCS / nom).read_bytes())

    def test_parcours_complet(self):
        r = self.client.post("/nouveau/", {
            "titre": "Litige", "domaine": "travail",
            "fichiers": [self._fichier("contrat_travail_fictif.pdf"),
                         self._fichier("lettre_licenciement_fictive.pdf"),
                         self._fichier("echanges_ecrits_fictifs.docx")],
        })
        d = DossierJuridique.objects.get()
        self.assertEqual(d.proprietaire, self.u1)
        self.assertTrue(all(doc.contenu_extrait for doc in d.documents.all()))
        self.client.post(f"/analyses/dossier/{d.pk}/analyser/")
        self.assertIn("Préavis", self.client.get(f"/{d.pk}/").content.decode())
        for url in (f"/{d.pk}/", f"/analyses/dossier/{d.pk}/comparaison/",
                    "/analyses/tableau-de-bord/", "/analyses/recherche/?q=preavis"):
            self.assertEqual(self.client.get(url).status_code, 200, url)
        pdf = self.client.get(f"/analyses/dossier/{d.pk}/rapport.pdf")
        self.assertEqual(pdf["Content-Type"], "application/pdf")
        self.assertTrue(pdf.content.startswith(b"%PDF"))

    def test_acces_interdit_autre_utilisateur(self):
        d = DossierJuridique.objects.create(titre="Privé", proprietaire=self.u1)
        self.client.logout()
        self.client.login(username="autre", password="x")
        self.assertEqual(self.client.get(f"/{d.pk}/").status_code, 404)
        self.assertEqual(self.client.get(f"/analyses/dossier/{d.pk}/rapport.pdf").status_code, 404)

    def test_connexion_requise(self):
        self.client.logout()
        self.assertEqual(self.client.get("/dossiers/").status_code, 302)
        self.assertEqual(self.client.get("/").status_code, 200)

    def test_extension_refusee(self):
        self.client.post("/nouveau/", {"titre": "X", "fichiers": SimpleUploadedFile("a.exe", b"MZ")})
        self.assertEqual(DossierJuridique.objects.get().documents.count(), 0)
