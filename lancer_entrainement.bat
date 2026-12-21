@echo off
REM DriveSafely - lance toutes les mesures et l'entrainement (PC avec la RTX 4060)
REM A lancer depuis le dossier du projet, environnement .venv active.
REM Duree totale : environ 1 h 30. Tout est ecrit dans resultats\ et models\.
REM En cas d'erreur Windows sur les "workers" : ajouter --workers 0 aux lignes entrainer.py.

python src\mesurer_modeles.py || goto erreur
python src\entrainer.py --modele tous || goto erreur
python src\entrainer.py --variante ablation || goto erreur
python src\evaluer.py || goto erreur
python src\gradcam.py || goto erreur
python src\apercu_variantes.py || goto erreur
python src\simuler_alertes.py || goto erreur
echo.
echo Termine. Commiter le dossier resultats\ et config\alerte.json (voir README).
goto fin
:erreur
echo.
echo ERREUR : la commande precedente a echoue. Envoyer une capture de l'ecran.
:fin
pause
