@echo off
chcp 65001 >nul
cd /d "%~dp0"
echo === CAJ : installation ===
if exist venv\Scripts\python.exe goto venv_ok
echo Creation de l'environnement virtuel...
if exist venv rmdir /s /q venv
py -m venv venv 2>nul || python -m venv venv
if errorlevel 1 (echo ERREUR : Python introuvable. Installez Python 3.10+ depuis python.org en cochant "Add to PATH". & pause & exit /b 1)
:venv_ok
call venv\Scripts\activate
python -m pip install --upgrade pip
pip install -r requirements.txt
if errorlevel 1 (echo ERREUR pendant l'installation des dependances. & pause & exit /b 1)
python manage.py migrate
echo.
set /p DEMO="Charger le dossier de demonstration (utilisateur demo / demo1234) ? [O/N] "
if /i "%DEMO%"=="O" python manage.py charger_demo
echo.
echo Creation du compte administrateur (facultatif, Ctrl+C pour passer) :
python manage.py createsuperuser
echo.
echo Installation terminee. Lancement du serveur sur http://127.0.0.1:8000/
python manage.py runserver
