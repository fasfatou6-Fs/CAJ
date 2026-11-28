#!/usr/bin/env bash
set -e
cd "$(dirname "$0")"
[ -d venv ] || python3 -m venv venv
source venv/bin/activate
pip install --upgrade pip
pip install -r requirements.txt
python manage.py migrate
read -p "Charger le dossier de démonstration ? [o/N] " d
[ "$d" = "o" ] && python manage.py charger_demo
python manage.py runserver
