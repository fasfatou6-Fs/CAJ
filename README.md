# CAJ — Comparateur et Auditeur Juridique

Prototype d'application web (Django) d'aide à l'analyse de dossiers juridiques maliens.

## Installation (Windows) — 1 clic
1. Supprimer l'ancien dossier `venv` s'il existe (il est inutilisable).
2. Double-cliquer sur **`setup.bat`** : crée l'environnement, installe les dépendances, prépare la base, propose le dossier de démo, puis lance le serveur.
3. Ouvrir http://127.0.0.1:8000/ — les fois suivantes, double-cliquer sur **`run.bat`**.

Linux/macOS : `./setup.sh`

## Installation manuelle
```
python -m venv venv
venv\Scripts\activate
pip install -r requirements.txt
python manage.py migrate
python manage.py charger_demo      # facultatif
python manage.py runserver
```

## Fonctionnalités
Comptes (inscription/connexion), dossiers privés, import PDF/DOCX avec extraction et classification automatiques,
analyse (entités, incohérences de préavis/salaire/date d'embauche, pièces manquantes, risques, points favorables/défavorables),
comparaison côte à côte, bibliothèque juridique (ajout de textes sourcés), tableau de bord, rapport PDF.

## Moteur d'analyse
`analyses/moteur.py` (règles + expressions régulières). Le Membre 1 peut le remplacer/enrichir (spaCy, embeddings, RAG, LLM)
tant que le JSON de sortie suit `analyses/mock/exemple_analyse.json`.

## Bibliothèque juridique
Aucun article n'est fourni d'office. Ajoutez-les via le menu *Bibliothèque juridique → Ajouter un texte* (sources officielles : SGG Mali, OHADA)
avec la date de vérification. L'analyse relie ensuite les textes pertinents au dossier.

## Tests
`python manage.py test`

## Documents fictifs
`documents_test/` : contrat, lettre de licenciement, échanges écrits.
