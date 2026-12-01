"""
Index de recherche de la bibliothèque juridique (embeddings + FAISS).

Usage :
    # 1) vérifier le découpage sans rien télécharger
    python build_index.py construire bibliotheque/donnees/bibliotheque_juridique.jsonl bibliotheque/index --test

    # 2) construire l'index (télécharge le modèle d'embeddings la 1re fois)
    python build_index.py construire bibliotheque/donnees/bibliotheque_juridique.jsonl bibliotheque/index

    # 3) interroger
    python build_index.py chercher bibliotheque/index "licenciement sans préavis" [k]
"""
import json
import os
import re
import sys

MODELE = "intfloat/multilingual-e5-small"  # multilingue, 512 tokens max
TAILLE_MAX = 1000                          # caractères par passage


def decouper_en_passages(texte, taille=TAILLE_MAX):
    """Coupe un article trop long en passages, aux fins de phrases."""
    if len(texte) <= taille:
        return [texte]
    phrases = re.split(r"(?<=[.;:!?])\s+", texte)
    passages, courant = [], ""
    for ph in phrases:
        while len(ph) > taille:  # phrase géante : coupe brute
            if courant:
                passages.append(courant)
                courant = ""
            passages.append(ph[:taille])
            ph = ph[taille:]
        if len(courant) + len(ph) + 1 > taille and courant:
            passages.append(courant)
            courant = ph
        else:
            courant = f"{courant} {ph}".strip()
    if courant:
        passages.append(courant)
    return passages


def preparer_passages(chemin_jsonl):
    """Un article -> un ou plusieurs passages, chacun avec ses références."""
    passages = []
    with open(chemin_jsonl, encoding="utf-8") as f:
        for ligne in f:
            a = json.loads(ligne)
            morceaux = decouper_en_passages(a["contenu"])
            contexte = " > ".join(x for x in (a["titre"], a["chapitre"], a["section"]) if x)
            for i, morceau in enumerate(morceaux, start=1):
                passages.append({
                    "id_passage": f"{a['id']}#{i}",
                    "id_article": a["id"],
                    "article": a["article"],
                    "titre_texte": a["titre_texte"],
                    "contexte": contexte,
                    "page": a["page"],
                    "source": a["source"],
                    "version": a.get("version_article", a["version"]),
                    "modifie_par": a.get("modifie_par", ""),
                    "date_verification": a["date_verification"],
                    "texte": morceau,
                })
    return passages


def texte_a_indexer(p):
    """Texte envoyé au modèle : on ajoute le code, l'article et le contexte."""
    tete = f"{p['titre_texte']}, article {p['article']}"
    if p["contexte"]:
        tete += f" ({p['contexte']})"
    return f"passage: {tete}. {p['texte']}"


def construire(chemin_jsonl, dossier_index, test=False):
    passages = preparer_passages(chemin_jsonl)
    longueurs = [len(p["texte"]) for p in passages]
    print(f"{len(passages)} passages (max {max(longueurs)} caractères, moyenne {sum(longueurs) // len(longueurs)})")
    if test:
        print("Mode --test : aucun modèle chargé, aucun index écrit.")
        return
    import faiss
    from sentence_transformers import SentenceTransformer

    modele = SentenceTransformer(MODELE)
    vecteurs = modele.encode(
        [texte_a_indexer(p) for p in passages],
        normalize_embeddings=True, batch_size=32, show_progress_bar=True,
    )
    index = faiss.IndexFlatIP(vecteurs.shape[1])  # produit scalaire = cosinus (vecteurs normalisés)
    index.add(vecteurs.astype("float32"))
    os.makedirs(dossier_index, exist_ok=True)
    faiss.write_index(index, os.path.join(dossier_index, "index.faiss"))
    with open(os.path.join(dossier_index, "passages.json"), "w", encoding="utf-8") as f:
        json.dump(passages, f, ensure_ascii=False)
    print(f"Index écrit dans {dossier_index}")


def chercher(dossier_index, question, k=5):
    """Retourne les k meilleurs articles (un résultat par article) avec leurs références."""
    import faiss
    from sentence_transformers import SentenceTransformer

    index = faiss.read_index(os.path.join(dossier_index, "index.faiss"))
    with open(os.path.join(dossier_index, "passages.json"), encoding="utf-8") as f:
        passages = json.load(f)
    modele = SentenceTransformer(MODELE)
    q = modele.encode(["query: " + question], normalize_embeddings=True).astype("float32")
    scores, positions = index.search(q, k * 4)
    resultats, vus = [], set()
    for score, pos in zip(scores[0], positions[0]):
        p = passages[pos]
        if p["id_article"] in vus:
            continue
        vus.add(p["id_article"])
        resultats.append({**p, "score": float(score)})
        if len(resultats) == k:
            break
    return resultats


if __name__ == "__main__":
    args = sys.argv[1:]
    if len(args) >= 3 and args[0] == "construire":
        construire(args[1], args[2], test="--test" in args)
    elif len(args) >= 3 and args[0] == "chercher":
        k = int(args[3]) if len(args) > 3 else 5
        for r in chercher(args[1], args[2], k):
            print(f"\n[{r['score']:.3f}] {r['titre_texte']} - article {r['article']} (p.{r['page']})")
            print(f"   {r['contexte']}")
            print(f"   {r['texte'][:300]}...")
    else:
        sys.exit(__doc__)