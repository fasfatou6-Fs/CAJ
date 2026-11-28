"""Extraction de texte de secours (PyMuPDF / python-docx).

Le Membre 1 pourra remplacer `extraire_texte` par son module sans toucher aux vues.
"""
from pathlib import Path


def extraire_texte(chemin) -> str:
    ext = Path(str(chemin)).suffix.lower()
    try:
        if ext == ".pdf":
            import pymupdf  # PyMuPDF

            with pymupdf.open(chemin) as pdf:
                return "\n".join(page.get_text() for page in pdf).strip()
        if ext == ".docx":
            import docx

            d = docx.Document(chemin)
            return "\n".join(p.text for p in d.paragraphs).strip()
    except Exception:
        return ""
    return ""
