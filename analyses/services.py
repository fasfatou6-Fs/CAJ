import json
from pathlib import Path
from django.conf import settings
from analyses.models import (
    DocumentPiece,
    DossierJuridique,
    ReferenceDocumentaire,
    ResultatAnalyse,
    SourceJuridique,
)


def charger_exemple_json() -> dict:
    chemin = Path(settings.BASE_DIR) / "analyses" / "mock" / "exemple_analyse.json"
    with open(chemin, "r", encoding="utf-8") as f:
        return json.load(f)


def generer_json_demonstration(dossier: DossierJuridique) -> dict:
    try:
        payload = charger_exemple_json()
        payload["dossier_id"] = dossier.pk
        docs = list(dossier.documents.all())
        if docs:
            payload["documents"] = [
                {
                    "document_id": d.pk,
                    "nom": d.nom,
                    "categorie": d.get_type_document_display(),
                    "domaine": dossier.get_domaine_display(),
                    "texte_extrait": d.contenu_extrait or f"Extrait simulé de {d.nom}.",
                }
                for d in docs
            ]
        return payload
    except (OSError, json.JSONDecodeError):
        docs = list(dossier.documents.all())
        doc1 = docs[0] if len(docs) > 0 else None
        doc2 = docs[1] if len(docs) > 1 else doc1

        return {
            "dossier_id": dossier.pk,
            "statut": "termine",
            "documents": [
                {
                    "document_id": d.pk,
                    "nom": d.nom,
                    "categorie": d.get_type_document_display(),
                    "domaine": dossier.get_domaine_display(),
                    "texte_extrait": d.contenu_extrait or f"Extrait simulé de {d.nom}.",
                }
                for d in docs
            ],
            "entites_extraites": {
                "personnes": ["Amadou Traoré", "Faso Services SARL"],
                "dates": ["15 janvier 2024", "10 novembre 2026"],
                "lieux": ["Bamako"],
                "montants": ["300 000 FCFA"],
                "faits": [
                    "Embauche en CDI le 15 janvier 2024",
                    "Notification de licenciement avec effet immédiat le 10 novembre 2026",
                ],
            },
            "incoherences": [
                {
                    "titre": "Suppression du préavis contractuel",
                    "gravite": "elevee",
                    "description": "Le contrat prévoit 1 mois de préavis alors que la lettre impose un effet immédiat.",
                    "references_documentaires": [
                        {
                            "document_id": doc1.pk if doc1 else None,
                            "document_nom": doc1.nom if doc1 else "contrat_travail.pdf",
                            "page_ou_passage": "Article 9 — Préavis",
                            "extrait": "Un préavis réciproque d'un (1) mois devra être respecté.",
                        },
                        {
                            "document_id": doc2.pk if doc2 else None,
                            "document_nom": doc2.nom if doc2 else "lettre_licenciement.pdf",
                            "page_ou_passage": "Paragraphe 1",
                            "extrait": "Votre licenciement prend effet immédiatement.",
                        },
                    ],
                }
            ],
            "sources_juridiques": [
                {
                    "titre": "Code du travail de la République du Mali",
                    "juridiction": "Mali",
                    "reference": "Loi n°92-020 du 23 septembre 1992",
                    "article": "Article L.40",
                    "contenu": "Tout licenciement doit être fondé sur un motif légitime et notifié par écrit.",
                    "url": "https://sgg-mali.ml",
                    "version": "Version consolidée",
                    "date_verification": "2026-11-27",
                }
            ],
            "audit": {
                "observations": "Analyse de démonstration : rupture écrite mais préavis non respecté.",
                "points_favorables_salarie": ["Ancienneté supérieure à 2 ans", "Préavis prévu au contrat"],
                "points_defavorables_salarie": ["Motif écrit mentionné dans la lettre"],
                "risques": ["Risque de licenciement abusif", "Indemnité de préavis due"],
                "pieces_manquantes": ["Avertissements écrits antérieurs", "Certificat de travail"],
                "recommandations": ["Vérifier les échanges écrits avant le licenciement"],
            },
        }


def enregistrer_resultat_json(dossier: DossierJuridique, payload: dict) -> ResultatAnalyse:
    audit = payload.get("audit", {})
    incoherences_list = payload.get("incoherences", [])

    resultat = ResultatAnalyse.objects.create(
        dossier=dossier,
        donnees_json=payload,
        observations=audit.get("observations", ""),
        incoherences="\n".join(
            f"- {inc.get('titre', '')} : {inc.get('description', '')}" for inc in incoherences_list
        ),
        risques="\n".join(f"- {r}" for r in audit.get("risques", [])),
        recommandations="\n".join(f"- {rec}" for rec in audit.get("recommandations", [])),
    )

    for src in payload.get("sources_juridiques", []):
        source_obj, _ = SourceJuridique.objects.get_or_create(
            titre=src.get("titre", "Texte juridique"),
            article=src.get("article", ""),
            defaults={
                "juridiction": src.get("juridiction", "Mali"),
                "reference": src.get("reference", ""),
                "contenu": src.get("contenu", ""),
                "url": src.get("url", ""),
                "version": src.get("version", ""),
                "date_verification": src.get("date_verification") or None,
            },
        )
        resultat.sources_juridiques.add(source_obj)

    for inc in incoherences_list:
        for ref in inc.get("references_documentaires", []):
            doc_id = ref.get("document_id")
            doc_obj = DocumentPiece.objects.filter(pk=doc_id, dossier=dossier).first()
            if doc_obj:
                ReferenceDocumentaire.objects.create(
                    resultat=resultat,
                    document=doc_obj,
                    page_ou_passage=ref.get("page_ou_passage", "Passage non précisé"),
                    extrait=ref.get("extrait", ""),
                )

    return resultat