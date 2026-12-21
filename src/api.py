"""
DriveSafely – Étape 10 : l'API (FastAPI).

Routes :
    GET  /api/sante                       état du service et modèle chargé
    GET  /api/classes                     les 10 comportements
    POST /api/predire                     une image -> classe, probabilités, p de distraction
    POST /api/flux/{session}/image        une image d'un flux caméra -> prédiction + état de l'alerte
    POST /api/flux/{session}/reinitialiser

Sécurité (étape 11, détails dans docs/securite.md) :
  - images jamais enregistrées sur le disque (données personnelles : visage du conducteur) ;
  - taille limitée (2 Mo), format vérifié en décodant l'image, dimensions plafonnées ;
  - clé d'API facultative (variable DRIVESAFELY_CLE_API, en-tête X-Cle-API) ;
  - CORS limité à l'interface locale ; identifiants de session aléatoires ; sessions expirées après 10 min ;
  - limite de débit par session (20 images/s).

Lancement (depuis le dossier du projet, .venv activé) :
    uvicorn api:app --app-dir src --port 8000
Documentation interactive : http://localhost:8000/docs
"""
import os
import re
import time

import cv2
import numpy as np
from fastapi import Depends, FastAPI, File, Header, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware

from alerte import LogiqueAlerte, ReglagesAlerte
from predicteur import NOMS_CLASSES, Predicteur

TAILLE_MAX_OCTETS = 2 * 1024 * 1024
COTE_MAX_PIXELS = 4000
DUREE_SESSION_S = 600
IMAGES_PAR_SECONDE_MAX = 20
CLE_API = os.environ.get("DRIVESAFELY_CLE_API")           # None = pas de clé (démonstration locale)
ORIGINES = os.environ.get("DRIVESAFELY_ORIGINES", "http://localhost:5173,http://127.0.0.1:5173").split(",")

app = FastAPI(title="DriveSafely API", version="1.0",
              description="Détection de la distraction du conducteur et système d'alerte.")
app.add_middleware(CORSMiddleware, allow_origins=ORIGINES, allow_methods=["GET", "POST"],
                   allow_headers=["X-Cle-API", "Content-Type"])

predicteur = None
reglages = ReglagesAlerte.charger()
sessions = {}                     # session -> {"logique", "derniere", "horodatages"}


def get_predicteur():
    global predicteur
    if predicteur is None:
        predicteur = Predicteur(os.environ.get("DRIVESAFELY_MODELE"))
    return predicteur


def verifier_cle(x_cle_api: str | None = Header(default=None)):
    if CLE_API and x_cle_api != CLE_API:
        raise HTTPException(401, "Clé d'API absente ou invalide (en-tête X-Cle-API).")


async def lire_image_envoyee(fichier: UploadFile):
    contenu = await fichier.read(TAILLE_MAX_OCTETS + 1)
    if len(contenu) > TAILLE_MAX_OCTETS:
        raise HTTPException(413, "Image trop lourde (2 Mo maximum).")
    img = cv2.imdecode(np.frombuffer(contenu, np.uint8), cv2.IMREAD_COLOR)
    if img is None:
        raise HTTPException(415, "Fichier non reconnu comme image (JPEG ou PNG attendu).")
    if max(img.shape[:2]) > COTE_MAX_PIXELS:
        raise HTTPException(413, f"Image trop grande ({COTE_MAX_PIXELS} pixels de côté maximum).")
    return img                    # gardée en mémoire seulement, jamais écrite sur le disque


def nettoyer_sessions():
    maintenant = time.time()
    for s in [s for s, v in sessions.items() if maintenant - v["derniere"] > DUREE_SESSION_S]:
        del sessions[s]


@app.get("/api/sante")
def sante():
    p = get_predicteur()
    return {"statut": "ok", "modele": p.nom, "appareil": p.appareil, "reglages_alerte": reglages.__dict__}


@app.get("/api/classes")
def classes():
    return NOMS_CLASSES


@app.post("/api/predire", dependencies=[Depends(verifier_cle)])
async def predire(image: UploadFile = File(...)):
    return get_predicteur().predire(await lire_image_envoyee(image))


@app.post("/api/flux/{session}/image", dependencies=[Depends(verifier_cle)])
async def flux_image(session: str, image: UploadFile = File(...)):
    if not re.fullmatch(r"[A-Za-z0-9-]{8,64}", session):
        raise HTTPException(400, "Identifiant de session invalide.")
    nettoyer_sessions()
    maintenant = time.time()
    etat = sessions.setdefault(session, {"logique": LogiqueAlerte(reglages), "derniere": maintenant,
                                         "horodatages": []})
    etat["horodatages"] = [t for t in etat["horodatages"] if maintenant - t < 1] + [maintenant]
    if len(etat["horodatages"]) > IMAGES_PAR_SECONDE_MAX:
        raise HTTPException(429, "Trop d'images par seconde pour cette session.")
    etat["derniere"] = maintenant
    resultat = get_predicteur().predire(await lire_image_envoyee(image))
    resultat["alerte"] = etat["logique"].mettre_a_jour(list(resultat["probas"].values()))
    return resultat


@app.post("/api/flux/{session}/reinitialiser", dependencies=[Depends(verifier_cle)])
def flux_reinitialiser(session: str):
    sessions.pop(session, None)
    return {"statut": "réinitialisé"}
