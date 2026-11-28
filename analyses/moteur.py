"""Moteur d'analyse CAJ (règles + expressions régulières), sans dépendance lourde.

Produit le même JSON que `analyses/mock/exemple_analyse.json`.
Le Membre 1 peut l'enrichir (spaCy, embeddings, RAG, LLM) sans changer le format.
Toute sortie est une aide à l'analyse : vérification humaine obligatoire.
"""
import re
import unicodedata

from analyses.models import SourceJuridique

MOIS = "janvier|fevrier|mars|avril|mai|juin|juillet|aout|septembre|octobre|novembre|decembre"
RE_DATE = re.compile(rf"\b(\d{{1,2}})\s*(?:er)?\s+({MOIS})\s+(\d{{4}})\b|\b(\d{{1,2}})[/.-](\d{{1,2}})[/.-](\d{{4}})\b")
RE_MONTANT = re.compile(r"(\d{1,3}(?:[ \u00a0\u202f.]\d{3})+|\d+)\s*(?:f\s?cfa|fcfa|cfa|xof|francs?\s+cfa)")
RE_PERSONNE = re.compile(
    r"\b(?:M\.|Mme|Mlle|Monsieur|Madame|Maître|Me)\s+([A-ZÀ-Ý][\wÀ-ÿ'’-]+(?:\s+[A-ZÀ-Ý][\wÀ-ÿ'’-]+){0,2})"
)
RE_ORG = re.compile(r"((?:[A-ZÀ-Ý][\wÀ-ÿ'’&-]+\s+){1,4}(?:SARL|SUARL|SAS|SA|GIE|ONG))\b")
MOTS_DEBUT = {"entre", "et", "la", "le", "les", "de", "du", "par", "chez", "société", "societe", "a", "à"}
LIEUX = ["Bamako", "Kayes", "Koulikoro", "Sikasso", "Ségou", "Mopti", "Tombouctou", "Gao", "Kidal",
         "Ménaka", "Taoudénit", "Kati", "Koutiala", "San", "Nioro", "Kita", "Dioïla", "Bougouni"]
RE_PREAVIS_DUREE = re.compile(
    r"preavis[^.\n]{0,80}?(\d+|un|deux|trois|quinze)\s*(?:\(\d+\)\s*)?(jours?|semaines?|mois)")
RE_SANS_PREAVIS = re.compile(r"aucun preavis|sans preavis|pas de preavis|effet immediat|immediatement")
RE_FAITS = re.compile(r"licenci|engag|embauch|recrut|avertissement|demission|retard|faute|preavis|conteste|rupture|abandon")
THEMES = ["licenciement", "preavis", "faute", "salaire", "remuneration", "avertissement", "conge", "indemnite",
          "contrat", "demission", "essai", "heures supplementaires", "harcelement", "discipline", "rupture"]


def norm(texte: str) -> str:
    """Minuscule sans accents, SANS changer la longueur (indices alignés sur l'original)."""
    return "".join(unicodedata.normalize("NFD", c)[0] for c in texte).lower()


def phrases(texte: str):
    coupe = r"(?<!\bM\.)(?<!\bMme\.)(?<!\bMlle\.)(?<!\bMe\.)(?<!\bArt\.)(?<=[.!?])\s+|\n+"
    return [p.strip() for p in re.split(coupe, texte) if p.strip()]


def classifier(texte: str) -> str:
    n = norm(texte[:1500])
    if "contrat de travail" in n or "contrat a duree" in n:
        return "contrat"
    if "licenci" in n[:600] or "lettre de rupture" in n:
        return "licenciement"
    if re.search(r"echange|courriel|e-mail|message|correspondance", n):
        return "echange"
    return "autre"


def _unique(items):
    vus, out = set(), []
    for i in items:
        c = re.sub(r"\s+", " ", i).strip()
        if c and c.lower() not in vus:
            vus.add(c.lower())
            out.append(c)
    return out


def extraire_entites(documents):
    pers, dates, lieux, montants, orgs, faits = [], [], [], [], [], []
    for d in documents:
        t = d.contenu_extrait or ""
        n = norm(t)
        pers += [m.group(1) for m in RE_PERSONNE.finditer(t)]
        for m in RE_ORG.finditer(t):
            mots = m.group(1).split()
            while mots and mots[0].lower() in MOTS_DEBUT:
                mots.pop(0)
            if len(mots) >= 2:
                orgs.append(" ".join(mots))
        dates += [t[m.start():m.end()] for m in RE_DATE.finditer(n)]
        montants += [t[m.start():m.end()] for m in RE_MONTANT.finditer(n)]
        lieux += [v for v in LIEUX if re.search(rf"\b{re.escape(v)}\b", t)]
        for p in phrases(t):
            maj = sum(c.isupper() for c in p) / max(1, sum(c.isalpha() for c in p))
            if maj > 0.6:
                continue
            if RE_DATE.search(norm(p)) or RE_FAITS.search(norm(p)):
                faits.append(f"{p[:220]} ({d.nom})")
    pers = _unique(pers)
    pers = [x for x in pers if not any(x != y and x.lower() in y.lower() for y in pers)]
    return {
        "personnes": pers + _unique(orgs),
        "dates": _unique(dates),
        "lieux": _unique(lieux),
        "montants": _unique(montants),
        "faits": _unique(faits)[:12],
    }


def _ref(doc, phrase):
    return {"document_id": doc.pk, "document_nom": doc.nom, "page_ou_passage": "Passage cité", "extrait": phrase[:300]}


def _phrase_avec(doc, regex):
    for p in phrases(doc.contenu_extrait or ""):
        if regex.search(norm(p)):
            return p
    return None


def detecter_incoherences(documents):
    inc = []
    contrats = [d for d in documents if d.type_document == "contrat"]
    lettres = [d for d in documents if d.type_document == "licenciement"]

    # A. Préavis contractuel vs lettre de rupture
    for c in contrats:
        pc = _phrase_avec(c, RE_PREAVIS_DUREE)
        if not pc:
            continue
        duree = RE_PREAVIS_DUREE.search(norm(pc))
        duree_txt = f"{duree.group(1)} {duree.group(2)}"
        for l in lettres:
            ps = _phrase_avec(l, RE_SANS_PREAVIS)
            pl = _phrase_avec(l, RE_PREAVIS_DUREE)
            if ps:
                inc.append({
                    "titre": "Préavis supprimé ou non respecté",
                    "gravite": "elevee",
                    "description": f"Le contrat prévoit un préavis ({duree_txt}) alors que la lettre indique une rupture sans préavis ou à effet immédiat.",
                    "references_documentaires": [_ref(c, pc), _ref(l, ps)],
                })
            elif pl:
                d2 = RE_PREAVIS_DUREE.search(norm(pl))
                if d2 and (d2.group(1), d2.group(2)) != (duree.group(1), duree.group(2)):
                    inc.append({
                        "titre": "Durée de préavis divergente",
                        "gravite": "moyenne",
                        "description": f"Le contrat mentionne {duree_txt}, la lettre mentionne {d2.group(1)} {d2.group(2)}.",
                        "references_documentaires": [_ref(c, pc), _ref(l, pl)],
                    })

    # B. Rémunération divergente
    re_sal = re.compile(r"salaire|remuneration|appointement")
    par_doc = {}
    for d in documents:
        for p in phrases(d.contenu_extrait or ""):
            if re_sal.search(norm(p)):
                ms = {re.sub(r"\D", "", p[m.start():m.end()]) for m in RE_MONTANT.finditer(norm(p))}
                if ms:
                    par_doc.setdefault(d.pk, (d, p, ms))
    if len(par_doc) >= 2:
        vals = list(par_doc.values())
        if len({frozenset(v[2]) for v in vals}) > 1:
            inc.append({
                "titre": "Rémunération différente selon les pièces",
                "gravite": "moyenne",
                "description": "Les montants de salaire/rémunération ne sont pas identiques dans toutes les pièces.",
                "references_documentaires": [_ref(v[0], v[1]) for v in vals],
            })

    # C. Date d'embauche divergente
    re_emb = re.compile(r"engag|embauch|recrut")
    emb = {}
    for d in documents:
        for p in phrases(d.contenu_extrait or ""):
            if re_emb.search(norm(p)):
                m = RE_DATE.search(norm(p))
                if m:
                    emb.setdefault(d.pk, (d, p, re.sub(r"\s+", " ", norm(p)[m.start():m.end()])))
    if len(emb) >= 2 and len({v[2] for v in emb.values()}) > 1:
        inc.append({
            "titre": "Date d'embauche divergente",
            "gravite": "elevee",
            "description": "La date d'engagement n'est pas la même dans toutes les pièces.",
            "references_documentaires": [_ref(v[0], v[1]) for v in emb.values()],
        })
    return inc


def _tout(documents):
    return norm(" ".join(d.contenu_extrait or "" for d in documents))


def rechercher_sources(texte_norm):
    termes = [t for t in THEMES if t in texte_norm]
    resultats = []
    for s in SourceJuridique.objects.all():
        corps = norm(f"{s.titre} {s.article} {s.contenu}")
        trouves = {t: corps.count(t) for t in termes if t in corps}
        if trouves:
            resultats.append((sum(trouves.values()), list(trouves), s))
    resultats.sort(key=lambda x: -x[0])
    return termes, resultats[:6]


def analyser_dossier(dossier) -> dict:
    documents = list(dossier.documents.all())
    for d in documents:
        if d.type_document == "autre" and d.contenu_extrait:
            d.type_document = classifier(d.contenu_extrait)
            d.save(update_fields=["type_document"])

    texte = _tout(documents)
    entites = extraire_entites(documents)
    incoherences = detecter_incoherences(documents)
    termes, sources = rechercher_sources(texte)

    favorables, defavorables, risques, manquantes, reco = [], [], [], [], []
    travail = dossier.domaine == "travail"
    types = {d.type_document for d in documents}

    if travail:
        if "contrat" not in types:
            manquantes.append("Contrat de travail")
        if "licenciement" not in types and "licenci" in texte:
            manquantes.append("Lettre de licenciement / notification de rupture")
        if "bulletin" not in texte:
            manquantes.append("Bulletins de paie")
        if "certificat de travail" not in texte:
            manquantes.append("Certificat de travail")
        if "solde de tout compte" not in texte:
            manquantes.append("Reçu pour solde de tout compte")
        motif_disc = re.search(r"faute|retard|abandon|insubordination|absence", texte)
        avert_neg = "aucun avertissement" in texte or "pas d'avertissement" in texte
        avert_ok = "avertissement" in texte and not avert_neg
        if motif_disc and not avert_ok:
            manquantes.append("Avertissements écrits antérieurs")
            risques.append("Motif disciplinaire invoqué sans avertissement antérieur documenté")
            favorables.append("Aucun avertissement antérieur documenté dans le dossier")
        if motif_disc:
            defavorables.append("Un motif (faute, retard, absence…) est invoqué dans les pièces")
        if any(i["titre"].startswith("Préavis") for i in incoherences):
            risques.append("Possible irrégularité du préavis (à confronter aux textes applicables)")
            favorables.append("Un préavis est prévu au contrat")
            reco.append("Comparer le préavis prévu au contrat avec celui prévu par les textes applicables")
        if "licenci" in texte and not incoherences and not risques:
            risques.append("Aucun risque détecté automatiquement : vérification manuelle nécessaire")
    if len(documents) < 2:
        reco.append("Importer au moins deux pièces pour permettre la comparaison")
    if not documents:
        risques.append("Aucune pièce dans le dossier")
    if not any(d.contenu_extrait for d in documents) and documents:
        risques.append("Aucun texte extrait : PDF scannés ou fichiers illisibles ?")
        reco.append("Fournir des fichiers contenant du texte sélectionnable (ou prévoir un OCR)")
    if not sources:
        reco.append("Aucun texte juridique correspondant : compléter la bibliothèque juridique (menu Bibliothèque)")
    for _, _, s in sources:
        if not s.date_verification:
            risques.append(f"Source juridique non vérifiée : {s}")
    if incoherences:
        reco.append("Vérifier chaque incohérence signalée en consultant les passages sources")
    reco.append("Faire valider cette analyse par un professionnel du droit avant tout usage")

    obs = (f"{len(documents)} pièce(s) analysée(s) ; {len(incoherences)} incohérence(s) potentielle(s) ; "
           f"{len(risques)} point(s) de vigilance. Analyse automatique par règles : aide à la réflexion, "
           f"vérification humaine requise.")
    return {
        "dossier_id": dossier.pk,
        "statut": "termine",
        "moteur": "regles-v1",
        "documents": [{"document_id": d.pk, "nom": d.nom, "categorie": d.get_type_document_display(),
                       "domaine": dossier.get_domaine_display(), "texte_extrait": (d.contenu_extrait or "")[:3000]}
                      for d in documents],
        "entites_extraites": entites,
        "incoherences": incoherences,
        "sources_juridiques": [{
            "titre": s.titre, "juridiction": s.juridiction, "reference": s.reference, "article": s.article,
            "contenu": s.contenu, "url": s.url, "version": s.version,
            "date_verification": s.date_verification.isoformat() if s.date_verification else "",
            "termes_correspondants": t,
        } for _, t, s in sources],
        "audit": {
            "observations": obs,
            "points_favorables_salarie": _unique(favorables),
            "points_defavorables_salarie": _unique(defavorables),
            "risques": _unique(risques),
            "pieces_manquantes": _unique(manquantes),
            "recommandations": _unique(reco),
        },
    }
