"""
DriveSafely – Étape 10 : la base de données de l'application (SQLite, un seul fichier : data/drivesafely.db).

Vie privée (étape 11) : AUCUNE image n'est stockée. On garde seulement des nombres :
la classe reconnue, la probabilité, le nombre d'alertes d'un trajet.
"""
import sqlite3
from pathlib import Path

RACINE = Path(__file__).resolve().parent.parent
FICHIER_BDD = RACINE / "data" / "drivesafely.db"

SCHEMA = """
CREATE TABLE IF NOT EXISTS utilisateurs (
    id                INTEGER PRIMARY KEY AUTOINCREMENT,
    nom               TEXT    NOT NULL,
    email             TEXT    NOT NULL UNIQUE,
    mot_de_passe_hash TEXT    NOT NULL,              -- jamais le mot de passe, seulement son hachage bcrypt
    cree_le           TEXT    NOT NULL DEFAULT (datetime('now'))
);
-- Une ligne par image analysée dans la page « Analyser une image »
CREATE TABLE IF NOT EXISTS analyses (
    id             INTEGER PRIMARY KEY AUTOINCREMENT,
    utilisateur_id INTEGER NOT NULL REFERENCES utilisateurs(id) ON DELETE CASCADE,
    cree_le        TEXT    NOT NULL DEFAULT (datetime('now')),
    classe         TEXT    NOT NULL,
    confiance      REAL    NOT NULL,
    p_distraction  REAL    NOT NULL,
    modele         TEXT    NOT NULL,
    temps_ms       REAL    NOT NULL
);
-- Une ligne par trajet (session de la page « Conduite en direct »)
CREATE TABLE IF NOT EXISTS trajets (
    id                  INTEGER PRIMARY KEY AUTOINCREMENT,
    utilisateur_id      INTEGER NOT NULL REFERENCES utilisateurs(id) ON DELETE CASCADE,
    session             TEXT    NOT NULL UNIQUE,
    debut               TEXT    NOT NULL DEFAULT (datetime('now')),
    fin                 TEXT    NOT NULL DEFAULT (datetime('now')),
    images              INTEGER NOT NULL DEFAULT 0,
    images_distraites   INTEGER NOT NULL DEFAULT 0,  -- images en suspicion ou en alerte
    alertes             INTEGER NOT NULL DEFAULT 0
);
-- Une ligne par alerte déclenchée pendant un trajet
CREATE TABLE IF NOT EXISTS alertes (
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    trajet_id  INTEGER NOT NULL REFERENCES trajets(id) ON DELETE CASCADE,
    moment     TEXT    NOT NULL DEFAULT (datetime('now')),
    classe     TEXT    NOT NULL,
    gravite    TEXT    NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_analyses_utilisateur ON analyses (utilisateur_id, cree_le DESC);
CREATE INDEX IF NOT EXISTS idx_trajets_utilisateur ON trajets (utilisateur_id, debut DESC);
"""


def ouvrir_connexion(chemin=None):
    chemin = Path(chemin or FICHIER_BDD)
    chemin.parent.mkdir(parents=True, exist_ok=True)
    connexion = sqlite3.connect(chemin, check_same_thread=False)
    connexion.row_factory = sqlite3.Row                 # lignes lisibles comme des dictionnaires
    connexion.execute("PRAGMA foreign_keys = ON")       # active ON DELETE CASCADE
    return connexion


def creer_tables(chemin=None):
    with ouvrir_connexion(chemin) as connexion:
        connexion.executescript(SCHEMA)


def get_bdd():
    """Dépendance FastAPI : une connexion par requête, fermée à la fin."""
    connexion = ouvrir_connexion()
    try:
        yield connexion
        connexion.commit()
    finally:
        connexion.close()
