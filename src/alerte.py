"""
DriveSafely – Étape 8 : la logique d'alerte (du modèle à la fonctionnalité).

Le modèle donne, pour CHAQUE image, 10 probabilités. Une alerte ne doit pas suivre chaque image :
une seule image mal classée ferait sonner l'alarme. La décision suit donc 4 règles :

  1. Probabilité de distraction : p = 1 − P(c0).
  2. Lissage (moyenne exponentielle) : p_lisse = α · p + (1 − α) · p_lisse_précédent.
     Une image isolée ne fait plus basculer la décision (idée de l'ouverture morphologique, ch. 4).
  3. Hystérésis (comme le seuillage de Canny, ch. 4) : on entre en « suspicion » au-dessus du
     seuil HAUT, on ne revient au calme que sous le seuil BAS. Pas de clignotement autour d'un seuil.
  4. Durée minimale selon la gravité, puis temps de repos : l'alerte se déclenche si la suspicion
     dure assez longtemps (court pour le téléphone, plus long pour parler au passager),
     et jamais deux alertes trop rapprochées.

Ce fichier ne dépend pas de PyTorch : il est utilisé par la simulation (étape 8), l'API (étape 10)
et la démonstration webcam (étape 9).
"""
import json
from dataclasses import asdict, dataclass, field
from pathlib import Path

import numpy as np

RACINE = Path(__file__).resolve().parent.parent
FICHIER_REGLAGES = RACINE / "config" / "alerte.json"
CLASSES = [f"c{i}" for i in range(10)]

# Gravité proposée dans PROJECT_CONTEXT.md
GRAVITE = {"c1": "elevee", "c2": "elevee", "c3": "elevee", "c4": "elevee", "c7": "elevee", "c8": "elevee",
           "c5": "moyenne", "c6": "moyenne", "c9": "faible"}


@dataclass
class ReglagesAlerte:
    alpha: float = 0.3                  # poids de l'image actuelle dans le lissage
    seuil_haut: float = 0.7             # entrée en suspicion
    seuil_bas: float = 0.4              # retour au calme
    duree_min_s: dict = field(default_factory=lambda: {"elevee": 1.0, "moyenne": 2.0, "faible": 3.0})
    repos_s: float = 5.0                # délai minimal entre deux alertes
    images_par_seconde: int = 10

    def sauvegarder(self, chemin=FICHIER_REGLAGES):
        Path(chemin).write_text(json.dumps(asdict(self), indent=2, ensure_ascii=False), encoding="utf-8")

    @classmethod
    def charger(cls, chemin=FICHIER_REGLAGES):
        chemin = Path(chemin)
        if chemin.exists():
            return cls(**json.loads(chemin.read_text(encoding="utf-8")))
        return cls()


class LogiqueAlerte:
    """Machine à 3 états : calme -> suspicion -> alerte -> calme. Une image à la fois."""

    def __init__(self, reglages=None):
        self.r = reglages or ReglagesAlerte()
        self.reinitialiser()

    def reinitialiser(self):
        self.etat = "calme"
        self.p_lisse = 0.0
        self.probas_lissees = np.zeros(len(CLASSES))
        self.images_en_suspicion = 0
        self.images_depuis_alerte = 10 ** 9

    def mettre_a_jour(self, probas):
        """`probas` : les 10 probabilités d'une image. Renvoie l'état et si une alerte démarre."""
        r = self.r
        probas = np.asarray(probas, dtype=float)
        p = 1.0 - probas[0]
        self.p_lisse = r.alpha * p + (1 - r.alpha) * self.p_lisse
        self.probas_lissees = r.alpha * probas + (1 - r.alpha) * self.probas_lissees
        classe = CLASSES[1 + int(np.argmax(self.probas_lissees[1:]))]      # distraction dominante
        gravite = GRAVITE[classe]
        self.images_depuis_alerte += 1
        nouvelle_alerte = False

        if self.etat == "calme":
            if self.p_lisse >= r.seuil_haut:
                self.etat, self.images_en_suspicion = "suspicion", 1
        elif self.etat == "suspicion":
            if self.p_lisse < r.seuil_bas:
                self.etat, self.images_en_suspicion = "calme", 0
            else:
                self.images_en_suspicion += 1
                assez_long = self.images_en_suspicion >= r.duree_min_s[gravite] * r.images_par_seconde
                repose = self.images_depuis_alerte >= r.repos_s * r.images_par_seconde
                if assez_long and repose:
                    self.etat, nouvelle_alerte, self.images_depuis_alerte = "alerte", True, 0
        elif self.etat == "alerte":
            if self.p_lisse < r.seuil_bas:
                self.etat, self.images_en_suspicion = "calme", 0

        return {"etat": self.etat, "alerte": nouvelle_alerte, "p": round(p, 4),
                "p_lisse": round(self.p_lisse, 4), "classe_dominante": classe, "gravite": gravite}


class AlerteImageParImage:
    """Référence naïve : alerte dès qu'UNE image dépasse 0,5 (après une image sous le seuil)."""

    def __init__(self, seuil=0.5, alpha=1.0):
        self.seuil, self.alpha = seuil, alpha
        self.reinitialiser()

    def reinitialiser(self):
        self.p_lisse, self.au_dessus = 0.0, False

    def mettre_a_jour(self, probas):
        p = 1.0 - float(probas[0])
        self.p_lisse = self.alpha * p + (1 - self.alpha) * self.p_lisse
        nouvelle = self.p_lisse >= self.seuil and not self.au_dessus
        self.au_dessus = self.p_lisse >= self.seuil
        return {"alerte": nouvelle, "p": p, "p_lisse": self.p_lisse}


class AlerteMorphologie:
    """Variante du chapitre 4 : morphologie mathématique 1D sur la suite des décisions image par image.

    d(t) = 1 si p(t) ≥ seuil. On applique, en ligne :
      - une OUVERTURE (érosion puis dilatation) d'élément structurant de `longueur_ouverture` images :
        une suite de 1 plus courte disparaît (fausse alarme isolée) ;
      - une FERMETURE de `longueur_fermeture` images : un trou de 0 plus court est comblé
        (une distraction coupée par une image mal classée reste une seule distraction).
    L'alerte part au début de chaque objet conservé, avec le même temps de repos.
    """

    def __init__(self, seuil=0.5, longueur_ouverture=10, longueur_fermeture=5, repos_s=5.0, ips=10):
        self.seuil, self.lo, self.lf = seuil, longueur_ouverture, longueur_fermeture
        self.repos = int(repos_s * ips)
        self.reinitialiser()

    def reinitialiser(self):
        self.suite_1, self.suite_0, self.actif, self.depuis_alerte = 0, 0, False, 10 ** 9

    def mettre_a_jour(self, probas):
        d = (1.0 - float(probas[0])) >= self.seuil
        self.depuis_alerte += 1
        if d:
            self.suite_1, self.suite_0 = self.suite_1 + 1, 0
        else:
            self.suite_0, self.suite_1 = self.suite_0 + 1, 0
        nouvelle = False
        if not self.actif and self.suite_1 >= self.lo:        # l'objet survit à l'ouverture
            self.actif = True
            if self.depuis_alerte >= self.repos:
                nouvelle, self.depuis_alerte = True, 0
        elif self.actif and self.suite_0 > self.lf:           # trou trop long : la fermeture ne le comble pas
            self.actif = False
        return {"alerte": nouvelle, "etat": "alerte" if self.actif else "calme"}


def seuil_otsu(valeurs, niveaux=256):
    """Ch. 4 : seuil T* qui maximise la variance inter-classes σ²_B(T) = w0 · w1 · (μ0 − μ1)²
    sur l'histogramme des probabilités (ici, les p de distraction de la validation)."""
    hist, bords = np.histogram(np.clip(valeurs, 0, 1), bins=niveaux, range=(0, 1))
    p = hist / max(hist.sum(), 1)
    centres = (bords[:-1] + bords[1:]) / 2
    w0 = np.cumsum(p)
    mu = np.cumsum(p * centres)
    mu_t = mu[-1]
    with np.errstate(divide="ignore", invalid="ignore"):
        sigma_b = (mu_t * w0 - mu) ** 2 / (w0 * (1 - w0))
    sigma_b = np.nan_to_num(sigma_b)
    return float(centres[int(np.argmax(sigma_b))])        # premier maximum (convention OpenCV)
