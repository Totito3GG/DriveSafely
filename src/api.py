"""
DriveSafely – Étape 10 : l'API (FastAPI), sur le modèle du TP3.

Comptes            POST /api/auth/inscription · POST /api/auth/connexion · GET /api/auth/moi
Analyse            POST /api/predire (une image ; ?explication=true ajoute la carte Grad-CAM)
Conduite en direct POST /api/flux/{session}/image (prédiction + état de l'alerte) · POST /api/flux/{session}/terminer
Simulation         GET /api/simulation (trajet reconstitué avec des images de conducteurs de TEST)
                   GET /api/simulation/image/{classe}/{image}
Suivi              GET /api/statistiques · GET /api/historique · DELETE /api/historique
Le modèle          GET /api/modele (résultats des étapes 5 à 8) · GET /api/figures/{nom}.png
Service            GET /api/sante · GET /api/classes

Sécurité (étape 11, docs/securite.md) : images jamais enregistrées (traitées en mémoire), taille et
format vérifiés, routes protégées par jeton JWT, mots de passe hachés (bcrypt), CORS limité à
l'interface, limite de débit par session. La base ne contient que des nombres (classes, alertes).

Lancement (depuis le dossier du projet, .venv activé) :
    uvicorn api:app --app-dir src --port 8000          documentation : http://localhost:8000/docs
"""
import json
import os
import re
import sqlite3
import time
from pathlib import Path

import cv2
import numpy as np
import pandas as pd
from fastapi import Depends, FastAPI, File, HTTPException, Query, UploadFile, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from alerte import LogiqueAlerte, ReglagesAlerte
from auth import creer_jeton, hacher_mot_de_passe, utilisateur_courant, verifier_mot_de_passe
from base_donnees import creer_tables, get_bdd
from predicteur import NOMS_CLASSES, Predicteur

RACINE = Path(__file__).resolve().parent.parent
DOSSIER_RESULTATS = RACINE / "resultats"
TAILLE_MAX_OCTETS = 2 * 1024 * 1024
COTE_MAX_PIXELS = 4000
DUREE_SESSION_S = 600
IMAGES_PAR_SECONDE_MAX = 20
ORIGINES = os.environ.get("DRIVESAFELY_ORIGINES", "http://localhost:5173,http://127.0.0.1:5173").split(",")
MOTIF_EMAIL = r"^[^@\s]+@[^@\s]+\.[^@\s]+$"

creer_tables()
app = FastAPI(title="DriveSafely API", version="2.0",
              description="Détection de la distraction du conducteur et système d'alerte.")
app.add_middleware(CORSMiddleware, allow_origins=ORIGINES, allow_methods=["GET", "POST", "DELETE"],
                   allow_headers=["Authorization", "Content-Type"])

predicteur = None
reglages = ReglagesAlerte.charger()
sessions = {}                     # session -> {"logique", "derniere", "horodatages"} (en mémoire)


def get_predicteur():
    global predicteur
    if predicteur is None:
        predicteur = Predicteur(os.environ.get("DRIVESAFELY_MODELE"))
    return predicteur


# ---------------------------------------------------------------- comptes
class Inscription(BaseModel):
    nom: str = Field(..., min_length=2, max_length=50, examples=["Yassir"])
    email: str = Field(..., max_length=254, pattern=MOTIF_EMAIL, examples=["yassir@exemple.com"])
    mot_de_passe: str = Field(..., min_length=8, max_length=72, examples=["motdepasse123"])


class Connexion(BaseModel):
    email: str = Field(..., examples=["yassir@exemple.com"])
    mot_de_passe: str = Field(..., examples=["motdepasse123"])


@app.post("/api/auth/inscription", status_code=status.HTTP_201_CREATED)
def inscription(donnees: Inscription, bdd=Depends(get_bdd)):
    try:
        curseur = bdd.execute("INSERT INTO utilisateurs (nom, email, mot_de_passe_hash) VALUES (?, ?, ?)",
                              (donnees.nom.strip(), donnees.email.lower().strip(),
                               hacher_mot_de_passe(donnees.mot_de_passe)))
    except sqlite3.IntegrityError:
        raise HTTPException(status.HTTP_409_CONFLICT, "Un compte existe déjà avec cet email.")
    return {"id": curseur.lastrowid, "nom": donnees.nom.strip(), "email": donnees.email.lower().strip()}


@app.post("/api/auth/connexion")
def connexion(donnees: Connexion, bdd=Depends(get_bdd)):
    ligne = bdd.execute("SELECT * FROM utilisateurs WHERE email = ?", (donnees.email.lower().strip(),)).fetchone()
    if ligne is None or not verifier_mot_de_passe(donnees.mot_de_passe, ligne["mot_de_passe_hash"]):
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Email ou mot de passe incorrect.")
    return {"access_token": creer_jeton(ligne["id"]), "token_type": "bearer",
            "utilisateur": {"id": ligne["id"], "nom": ligne["nom"], "email": ligne["email"],
                            "cree_le": ligne["cree_le"]}}


@app.get("/api/auth/moi")
def moi(utilisateur=Depends(utilisateur_courant)):
    return utilisateur


# ---------------------------------------------------------------- images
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


@app.get("/api/sante")
def sante():
    try:
        p = get_predicteur()
        return {"statut": "ok", "modele": p.nom, "variante": p.variante, "appareil": p.appareil}
    except FileNotFoundError as e:
        return {"statut": "sans modèle", "detail": str(e)}


@app.get("/api/classes")
def classes():
    return NOMS_CLASSES


@app.post("/api/predire")
async def predire(image: UploadFile = File(...), explication: bool = Query(False),
                  utilisateur=Depends(utilisateur_courant), bdd=Depends(get_bdd)):
    img = await lire_image_envoyee(image)
    p = get_predicteur()
    res = p.predire(img)
    if explication:
        res["gradcam"] = p.expliquer(img)
    bdd.execute("INSERT INTO analyses (utilisateur_id, classe, confiance, p_distraction, modele, temps_ms) "
                "VALUES (?, ?, ?, ?, ?, ?)", (utilisateur["id"], res["classe"], res["confiance"],
                                              res["p_distraction"], res["modele"], res["temps_ms"]))
    return res


# ---------------------------------------------------------------- conduite en direct
def verifier_session(session):
    if not re.fullmatch(r"[A-Za-z0-9-]{8,64}", session):
        raise HTTPException(400, "Identifiant de session invalide.")


@app.post("/api/flux/{session}/image")
async def flux_image(session: str, image: UploadFile = File(...),
                     utilisateur=Depends(utilisateur_courant), bdd=Depends(get_bdd)):
    verifier_session(session)
    maintenant = time.time()
    for s in [s for s, v in sessions.items() if maintenant - v["derniere"] > DUREE_SESSION_S]:
        del sessions[s]
    etat = sessions.setdefault(session, {"logique": LogiqueAlerte(reglages), "derniere": maintenant,
                                         "horodatages": [], "utilisateur": utilisateur["id"]})
    if etat["utilisateur"] != utilisateur["id"]:
        raise HTTPException(403, "Cette session appartient à un autre compte.")
    etat["horodatages"] = [t for t in etat["horodatages"] if maintenant - t < 1] + [maintenant]
    if len(etat["horodatages"]) > IMAGES_PAR_SECONDE_MAX:
        raise HTTPException(429, "Trop d'images par seconde pour cette session.")
    etat["derniere"] = maintenant

    res = get_predicteur().predire(await lire_image_envoyee(image))
    decision = etat["logique"].mettre_a_jour(list(res["probas"].values()))
    res["alerte"] = decision

    bdd.execute("INSERT OR IGNORE INTO trajets (utilisateur_id, session) VALUES (?, ?)", (utilisateur["id"], session))
    bdd.execute("UPDATE trajets SET images = images + 1, images_distraites = images_distraites + ?, "
                "alertes = alertes + ?, fin = datetime('now') WHERE session = ? AND utilisateur_id = ?",
                (int(decision["etat"] != "calme"), int(decision["alerte"]), session, utilisateur["id"]))
    if decision["alerte"]:
        bdd.execute("INSERT INTO alertes (trajet_id, classe, gravite) "
                    "SELECT id, ?, ? FROM trajets WHERE session = ?",
                    (decision["classe_dominante"], decision["gravite"], session))
    return res


@app.post("/api/flux/{session}/terminer")
def flux_terminer(session: str, utilisateur=Depends(utilisateur_courant)):
    verifier_session(session)
    if sessions.get(session, {}).get("utilisateur") == utilisateur["id"]:
        sessions.pop(session, None)
    return {"statut": "terminé"}


# ---------------------------------------------------------------- simulation (démonstration sans caméra)
DOSSIER_IMAGES = RACINE / "data" / "imgs_224"
FICHIER_TEST = RACINE / "data" / "splits" / "test.csv"


@app.get("/api/simulation")
def simulation(duree_s: int = Query(60, ge=20, le=180), graine: int | None = None,
               utilisateur=Depends(utilisateur_courant)):
    """Trajet simulé comme à l'étape 8 : conduite sûre 8 à 20 s, puis une distraction de 2 à 8 s, etc.
    Images de conducteurs de TEST (jamais vus à l'entraînement), chaque image tenue 0,5 s à 10 images/s.
    Renvoie la suite des images avec la vraie classe, pour comparer vérité et prédiction à l'écran."""
    if not FICHIER_TEST.exists():
        raise HTTPException(404, "Images de test absentes (data/splits/test.csv) : lancer l'étape 4.")
    df = pd.read_csv(FICHIER_TEST)
    rng = np.random.default_rng(graine)
    conducteur = rng.choice(sorted(df.subject.unique()))
    g = df[df.subject == conducteur]
    segments, t = [], 0
    while t < duree_s:
        n = int(rng.uniform(8, 20))
        segments.append(("c0", n))
        t += n
        if t < duree_s:
            c = f"c{rng.integers(1, 10)}"
            n = int(rng.uniform(2, 8))
            segments.append((c, n))
            t += n
    images = []
    for classe, secondes in segments:
        lignes = g[g.classname == classe]
        if lignes.empty:
            continue
        for _ in range(secondes * 2):                        # une image toutes les 0,5 s
            r = lignes.iloc[int(rng.integers(len(lignes)))]
            images.append({"classe": classe, "image": r.img})
    return {"conducteur": conducteur, "images_par_seconde": reglages.images_par_seconde,
            "tenue_images": 5, "suite": images}


@app.get("/api/simulation/image/{classe}/{image}")
def simulation_image(classe: str, image: str, utilisateur=Depends(utilisateur_courant)):
    if not re.fullmatch(r"c\d", classe) or not re.fullmatch(r"img_\d+\.jpg", image):
        raise HTTPException(400, "Nom d'image invalide.")
    chemin = DOSSIER_IMAGES / classe / image
    if not chemin.exists():
        raise HTTPException(404, "Image introuvable.")
    return FileResponse(chemin, media_type="image/jpeg")


# ---------------------------------------------------------------- suivi
@app.get("/api/statistiques")
def statistiques(utilisateur=Depends(utilisateur_courant), bdd=Depends(get_bdd)):
    uid = utilisateur["id"]
    t = bdd.execute("SELECT COUNT(*) AS n, COALESCE(SUM(images), 0) AS images, "
                    "COALESCE(SUM(images_distraites), 0) AS distraites, COALESCE(SUM(alertes), 0) AS alertes "
                    "FROM trajets WHERE utilisateur_id = ?", (uid,)).fetchone()
    analyses = bdd.execute("SELECT COUNT(*) FROM analyses WHERE utilisateur_id = ?", (uid,)).fetchone()[0]
    ips = reglages.images_par_seconde
    heures = t["images"] / ips / 3600
    par_classe = bdd.execute(
        "SELECT a.classe, COUNT(*) AS n FROM alertes a JOIN trajets t ON t.id = a.trajet_id "
        "WHERE t.utilisateur_id = ? GROUP BY a.classe", (uid,)).fetchall()
    par_jour = bdd.execute(
        "SELECT date(a.moment) AS jour, COUNT(*) AS n FROM alertes a JOIN trajets t ON t.id = a.trajet_id "
        "WHERE t.utilisateur_id = ? AND a.moment >= date('now', '-6 days') GROUP BY jour", (uid,)).fetchall()
    dernieres = bdd.execute(
        "SELECT a.moment, a.classe, a.gravite FROM alertes a JOIN trajets t ON t.id = a.trajet_id "
        "WHERE t.utilisateur_id = ? ORDER BY a.moment DESC LIMIT 6", (uid,)).fetchall()
    return {"trajets": t["n"], "analyses": analyses, "minutes_conduite": round(t["images"] / ips / 60, 1),
            "minutes_distraites": round(t["distraites"] / ips / 60, 1), "alertes": t["alertes"],
            "alertes_par_heure": round(t["alertes"] / heures, 1) if heures > 0 else 0,
            "alertes_par_classe": {r["classe"]: r["n"] for r in par_classe},
            "alertes_par_jour": {r["jour"]: r["n"] for r in par_jour},
            "dernieres_alertes": [dict(r) for r in dernieres]}


@app.get("/api/historique")
def historique(utilisateur=Depends(utilisateur_courant), bdd=Depends(get_bdd)):
    uid = utilisateur["id"]
    trajets = bdd.execute("SELECT id, debut, fin, images, images_distraites, alertes FROM trajets "
                          "WHERE utilisateur_id = ? ORDER BY debut DESC LIMIT 100", (uid,)).fetchall()
    analyses = bdd.execute("SELECT id, cree_le, classe, confiance, p_distraction, modele, temps_ms FROM analyses "
                           "WHERE utilisateur_id = ? ORDER BY cree_le DESC LIMIT 100", (uid,)).fetchall()
    return {"trajets": [dict(r) for r in trajets], "analyses": [dict(r) for r in analyses]}


@app.delete("/api/historique")
def effacer_historique(utilisateur=Depends(utilisateur_courant), bdd=Depends(get_bdd)):
    bdd.execute("DELETE FROM trajets WHERE utilisateur_id = ?", (utilisateur["id"],))
    bdd.execute("DELETE FROM analyses WHERE utilisateur_id = ?", (utilisateur["id"],))
    return {"statut": "historique effacé"}


# ---------------------------------------------------------------- le modèle
def lire_csv(nom):
    chemin = DOSSIER_RESULTATS / nom
    return pd.read_csv(chemin).fillna("").to_dict(orient="records") if chemin.exists() else []


@app.get("/api/modele")
def modele(utilisateur=Depends(utilisateur_courant)):
    try:
        p = get_predicteur()
        actif = {"dossier": p.nom, "variante": p.variante, "appareil": p.appareil}
    except FileNotFoundError:
        actif = None
    figures = sorted(f.name for f in DOSSIER_RESULTATS.glob("*.png")) if DOSSIER_RESULTATS.exists() else []
    return {"actif": actif, "reglages_alerte": reglages.__dict__,
            "resume": lire_csv("etape7_resume.csv"), "par_conducteur": lire_csv("etape7_par_conducteur.csv"),
            "mesures": lire_csv("etape5_mesures_modeles.csv"), "alertes": lire_csv("etape8_comparaison_test.csv"),
            "figures": figures}


@app.get("/api/figures/{nom}")
def figure(nom: str):
    """Graphiques des résultats (aucune donnée personnelle), nom contrôlé pour éviter ../"""
    if not re.fullmatch(r"[A-Za-z0-9_+\-]+\.png", nom) or not (DOSSIER_RESULTATS / nom).exists():
        raise HTTPException(404, "Figure introuvable.")
    return FileResponse(DOSSIER_RESULTATS / nom, media_type="image/png")
