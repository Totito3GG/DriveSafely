"""
DriveSafely – Étape 11 : authentification (repris du TP3).
Mots de passe hachés avec bcrypt, jetons JWT signés (PyJWT) valables 60 minutes.
"""
import os
import warnings
from datetime import datetime, timedelta, timezone

import bcrypt
import jwt
from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from base_donnees import get_bdd

# La clé qui signe les jetons vient de l'environnement (fichier .env), jamais du code en production
CLE_SECRETE = os.environ.get("DRIVESAFELY_JWT_CLE")
if not CLE_SECRETE:
    CLE_SECRETE = "cle-de-demonstration-a-changer"
    warnings.warn("DRIVESAFELY_JWT_CLE absente : clé de démonstration utilisée (à changer hors démo).")
ALGORITHME = "HS256"
DUREE_JETON_MINUTES = 60


def hacher_mot_de_passe(mot_de_passe: str) -> str:
    return bcrypt.hashpw(mot_de_passe.encode("utf-8")[:72], bcrypt.gensalt()).decode("utf-8")


def verifier_mot_de_passe(mot_de_passe: str, hachage: str) -> bool:
    return bcrypt.checkpw(mot_de_passe.encode("utf-8")[:72], hachage.encode("utf-8"))


def creer_jeton(utilisateur_id: int) -> str:
    maintenant = datetime.now(timezone.utc)
    contenu = {"sub": str(utilisateur_id), "iat": maintenant,
               "exp": maintenant + timedelta(minutes=DUREE_JETON_MINUTES)}
    return jwt.encode(contenu, CLE_SECRETE, algorithm=ALGORITHME)


schema_bearer = HTTPBearer(auto_error=False)


def utilisateur_courant(identifiants: HTTPAuthorizationCredentials | None = Depends(schema_bearer),
                        bdd=Depends(get_bdd)) -> dict:
    """Vérifie le jeton « Authorization: Bearer … » et renvoie l'utilisateur, sinon 401."""
    erreur_401 = HTTPException(status.HTTP_401_UNAUTHORIZED,
                               "Jeton manquant, invalide ou expiré. Veuillez vous reconnecter.",
                               headers={"WWW-Authenticate": "Bearer"})
    if identifiants is None:
        raise erreur_401
    try:
        contenu = jwt.decode(identifiants.credentials, CLE_SECRETE, algorithms=[ALGORITHME])
        utilisateur_id = int(contenu["sub"])
    except (jwt.InvalidTokenError, KeyError, ValueError):
        raise erreur_401
    ligne = bdd.execute("SELECT id, nom, email, cree_le FROM utilisateurs WHERE id = ?",
                        (utilisateur_id,)).fetchone()
    if ligne is None:
        raise erreur_401
    return dict(ligne)
