"""
Découpe un code juridique malien (PDF) en articles, un article = un passage (RAG).

Usage :
    python ingest_codes.py <code> <fichier.pdf> <sortie.jsonl> [amendements.json]

    <code> : travail | prevoyance | penal | famille

Le moteur d'extraction est PyMuPDF (fitz) ; à défaut, la commande `pdftotext`.
Le Code pénal est en deux colonnes : pdftotext (ordre de lecture) est utilisé en priorité.
"""
import json
import re
import subprocess
import sys
from datetime import date

AUJOURDHUI = date.today().isoformat()
SUFFIXES = r"(?:\s+(?:bis|ter|quater))?"

CODES = {
    # ------------------------------------------------------------------ travail
    "travail": {
        "prefixe": "CT1992",
        "meta": {
            "titre_texte": "Loi n°92-020 du 23 septembre 1992 portant Code du travail",
            "juridiction": "Mali",
            "domaine": "droit du travail",
            "source": "Secrétariat général du Gouvernement du Mali (sgg-mali.ml), version consolidée 2019 (mise en page droit-afrique.com)",
            "url": "https://sgg-mali.ml/codes/mali-code-du-itravail-1992.pdf",
            "version": "Version consolidée 2019 (jusqu'à la loi n°2019-025 du 5 juillet 2019)",
        },
        "layout": True,
        "re_article": re.compile(r"^\s*Art\.\s*(\d+(?:-\d+)?" + SUFFIXES + r")\s*\.-\s*(.*)$"),
        "re_struct": re.compile(r"^\s*(Livre|Titre|Chapitre|Section)\s+(\d+|[IVXLC]+)\s*-\s*(.*)$", re.I),
        "re_bruit": re.compile(r"^\s*(www\.droit-afrique\.com\s+Mali|Code du travail\s+\d+|\d+)\s*$"),
        "niveaux": ["Livre", "Titre", "Chapitre", "Section"],
    },
    # -------------------------------------------------------------- prévoyance
    "prevoyance": {
        "prefixe": "CPS1999",
        "meta": {
            "titre_texte": "Loi n°99-041 du 12 août 1999 portant Code de prévoyance sociale",
            "juridiction": "Mali",
            "domaine": "droit du travail / prévoyance sociale",
            "source": "Secrétariat général du Gouvernement du Mali (sgg-mali.ml)",
            "url": "https://sgg-mali.ml/codes/mali-code-prevoyance-sociale-1999-maj-2006.pdf",
            "version": "Mise à jour 2006 (lois n°03-036 du 30 décembre 2003 et n°06-008 du 23 janvier 2006)",
        },
        "layout": True,
        "re_article": re.compile(r"^\s*Art\.\s*(\d+(?:-\d+)?" + SUFFIXES + r")\s*\.-\s*(.*)$"),
        "re_struct": re.compile(r"^\s*(Livre|Titre|Chapitre|Section)\s+(\d+|[IVXLC]+)\s*-\s*(.*)$", re.I),
        "re_bruit": re.compile(r"^\s*(www\.sgg-mali\.ml\s+Mali|Code de sécurité sociale\s+\d+)\s*$"),
        "niveaux": ["Livre", "Titre", "Chapitre", "Section"],
    },
    # -------------------------------------------------------------------- pénal
    "penal": {
        "prefixe": "CP2024",
        "meta": {
            "titre_texte": "Loi n°2024-027 du 13 décembre 2024 portant Code pénal",
            "juridiction": "Mali",
            "domaine": "droit pénal",
            "source": "Journal officiel de la République du Mali, numéro spécial 21 du 13 décembre 2024 (publié par le SGG, sgg-mali.ml)",
            "url": "https://sgg-mali.ml/codes/codepenal.pdf",
            "version": "Texte initial publié au JO du 13 décembre 2024",
        },
        "layout": False,  # deux colonnes : ordre de lecture, pas de mise en page
        "re_article": re.compile(r"^\s*Article\s*(\d+-\d+(?:-\d+)?" + SUFFIXES + r")\s*(?::\s*(.*))?$"),
        "re_struct": re.compile(
            r"^\s*(LIVRE|TITRE|Chapitre|Section|Sous-section|Paragraphe)\s+"
            r"([IVXLC]+|\d+|unique|préliminaire)\b\s*[:\-–]?\s*(.*)$"
        ),
        "re_bruit": re.compile(r"^\s*(JOURNAL OFFICIEL DE LA REPUBLIQUE DU MALI|13 Décembre 2024|\d{1,3})\s*$"),
        "niveaux": ["Livre", "Titre", "Chapitre", "Section", "Sous-section", "Paragraphe"],
    },
    # ------------------------------------------------------------------ famille
    "famille": {
        "prefixe": "CPF2011",
        "meta": {
            "titre_texte": "Loi n°2011-087 du 30 décembre 2011 portant Code des personnes et de la famille",
            "juridiction": "Mali",
            "domaine": "droit de la famille / droit des personnes",
            "source": "Secrétariat général du Gouvernement du Mali (sgg-mali.ml) ; texte de l'Assemblée nationale (seconde lecture)",
            "url": "https://sgg-mali.ml/codes/mali-code-2011-personnes-famille-2.pdf",
            "version": "Texte de la loi n°2011-087 ; modifications éventuelles à vérifier",
        },
        "layout": False,
        "re_article": re.compile(r"^\s*Article\s*(\d+(?:er)?" + SUFFIXES + r")\s*(?::\s*(.*))?$"),
        "re_struct": re.compile(
            r"^\s*(LIVRE|TITRE|CHAPITRE|SECTION|SOUS[ -]SECTION)\s+"
            r"([IVXLC]+|\d+(?:er)?|PRELIMINAIRE|UNIQUE)\b\s*[:\-–]?\s*(.*)$"
        ),
        "re_bruit": re.compile(r"^\s*(-+|\d{1,3})\s*$"),
        "niveaux": ["Livre", "Titre", "Chapitre", "Section", "Sous-section"],
    },
}

RE_AMEND = re.compile(r"^\(\s*(Loi n°[\d\-]+[^)]*)\)\s*")


def lire_pages(chemin, layout):
    """Retourne le texte brut, page par page."""
    if layout:
        try:
            import fitz  # PyMuPDF
            with fitz.open(chemin) as doc:
                return [page.get_text() for page in doc]
        except ImportError:
            pass
    args = ["pdftotext"] + (["-layout"] if layout else []) + [chemin, "-"]
    sortie = subprocess.run(args, capture_output=True, text=True, check=True).stdout
    return sortie.split("\f")


def niveau_canonique(brut, niveaux):
    b = brut.lower().replace(" ", "-")
    for n in niveaux:
        if n.lower() == b:
            return n
    return brut.capitalize()


def decouper(pages, cfg):
    niveaux = cfg["niveaux"]
    articles, contexte, courant, attente_titre = [], {}, None, None
    pref = cfg["prefixe"]

    def clore():
        nonlocal courant
        if courant:
            texte = re.sub(r"\s+", " ", " ".join(courant["_lignes"])).strip()
            m = RE_AMEND.match(texte)
            courant["modifie_par"] = m.group(1) if m else ""
            courant["contenu"] = texte
            del courant["_lignes"]
            articles.append(courant)
            courant = None

    for page_no, page in enumerate(pages, start=1):
        for ligne in page.splitlines():
            if not ligne.strip() or cfg["re_bruit"].match(ligne):
                continue
            # titre laissé en attente sur la ligne suivante (ex. « LIVRE I » puis « DES DISPOSITIONS… »)
            if attente_titre:
                niv = attente_titre
                attente_titre = None
                s = ligne.strip()
                if (s.upper() == s and not cfg["re_article"].match(ligne)
                        and not cfg["re_struct"].match(ligne) and len(s) < 120):
                    contexte[niv] += " - " + s
                    continue
            if "...." in ligne:  # ligne de sommaire (points de conduite)
                continue
            m = cfg["re_struct"].match(ligne)
            if m:
                clore()
                niv = niveau_canonique(m.group(1), niveaux)
                titre = m.group(3).strip()
                contexte[niv] = f"{niv} {m.group(2)}" + (f" - {titre}" if titre else "")
                if niv in niveaux:  # on efface les niveaux inférieurs
                    for bas in niveaux[niveaux.index(niv) + 1:]:
                        contexte.pop(bas, None)
                if not titre:
                    attente_titre = niv
                continue
            m = cfg["re_article"].match(ligne)
            if m:
                clore()
                num = re.sub(r"\s+", " ", m.group(1)).strip()
                num_affiche = re.sub(r"er$", "", num)
                courant = {
                    "id": f"{pref}-Art" + num_affiche.replace(" ", "").replace("-", "_"),
                    "article": num_affiche,
                    "page": page_no,
                    "livre": contexte.get("Livre", ""),
                    "titre": contexte.get("Titre", ""),
                    "chapitre": contexte.get("Chapitre", ""),
                    "section": contexte.get("Section", ""),
                    "_lignes": [m.group(2) or ""],
                }
            elif courant:
                courant["_lignes"].append(ligne.strip())
    clore()
    if articles:  # retire la signature de fin de loi collée au dernier article
        articles[-1]["contenu"] = re.sub(r"\s+Bamako,? le \d.*$", "", articles[-1]["contenu"])
    # Numéros apparaissant plusieurs fois dans le PDF (ex. Code pénal : 511/512 réutilisés ;
    # Code de la famille : erreurs de numérotation de la source) : on garde le numéro imprimé,
    # on rend l'identifiant unique et on signale l'anomalie.
    vus = {}
    for art in articles:
        vus.setdefault(art["article"], []).append(art)
    for num, groupe in vus.items():
        if len(groupe) > 1:
            for rang, art in enumerate(groupe, start=1):
                art["numero_en_double"] = True
                if rang > 1:
                    art["id"] += f"__{rang}"
    return articles


def appliquer_amendements(articles, chemin):
    """Remplace le texte des articles modifiés par une loi plus récente (voir amendements.json)."""
    with open(chemin, encoding="utf-8") as f:
        amendements = {a["article"]: a for a in json.load(f)}
    for art in articles:
        a = amendements.pop(art["article"], None)
        if a:
            art["ancien_contenu"] = art["contenu"]
            art["contenu"] = a["contenu"]
            art["modifie_par"] = a["modifie_par"]
            art["source_article"] = a["source"]
            art["version_article"] = a["version"]
            art["url_article"] = a.get("url", "")
    if amendements:
        print("ATTENTION, articles introuvables :", ", ".join(amendements))
    return articles


if __name__ == "__main__":
    if len(sys.argv) not in (4, 5) or sys.argv[1] not in CODES:
        sys.exit(__doc__)
    code, pdf, sortie = sys.argv[1:4]
    cfg = CODES[code]
    arts = decouper(lire_pages(pdf, cfg["layout"]), cfg)
    if len(sys.argv) == 5:
        arts = appliquer_amendements(arts, sys.argv[4])
    meta = {**cfg["meta"], "date_verification": AUJOURDHUI}
    with open(sortie, "w", encoding="utf-8") as f:
        for a in arts:
            f.write(json.dumps({**meta, **a}, ensure_ascii=False) + "\n")
    print(f"{code} : {len(arts)} articles écrits dans {sortie}")