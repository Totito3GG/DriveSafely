"""
DriveSafely – Étapes 9 et 10 : utiliser un modèle entraîné sur une nouvelle image.

Charge models/<modele>/modele.pt et prépare chaque image avec preparer_image()
(exactement la même recette qu'à l'entraînement : 224 x 224, RGB, normalisation ImageNet).
Utilisé par l'API (src/api.py) et la démonstration webcam (src/demo_webcam.py).
"""
import json
import time
from pathlib import Path

import numpy as np
import torch

from modeles import CANDIDATS, CLASSES, creer_modele
from pretraitement import preparer_image

RACINE = Path(__file__).resolve().parent.parent
DOSSIER_MODELES = RACINE / "models"
NOMS_CLASSES = {c["code"]: c["nom"] for c in
                json.loads((RACINE / "config" / "pretraitement.json").read_text(encoding="utf-8"))["classes"]}


def modele_par_defaut():
    """Le meilleur modèle (dossier de models/) sur la VALIDATION (étape 7), sinon le premier entraîné."""
    resume = RACINE / "resultats" / "etape7_resume.csv"
    entraines = [d.parent.name for d in sorted(DOSSIER_MODELES.glob("*/modele.pt"))]
    if resume.exists():
        import pandas as pd
        r = pd.read_csv(resume)
        cle = "dossier" if "dossier" in r.columns else "modele"
        r = r[(r.jeu == "val") & r[cle].isin(entraines)]
        if len(r):
            return r.sort_values("f1_macro", ascending=False)[cle].iloc[0]
    if not entraines:
        raise FileNotFoundError("Aucun modèle entraîné dans models/. Lancer : python src/entrainer.py")
    return entraines[0]


class Predicteur:
    def __init__(self, nom=None, appareil=None):
        self.nom = nom or modele_par_defaut()                     # dossier, ex. efficientnet_b0__couleur
        self.appareil = appareil or ("cuda" if torch.cuda.is_available() else "cpu")
        recette = DOSSIER_MODELES / self.nom / "pretraitement.json"
        self.variante = (json.loads(recette.read_text(encoding="utf-8")).get("variante", "base")
                         if recette.exists() else "base")                  # même prétraitement qu'à l'entraînement
        self.modele = creer_modele(self.nom.split("__")[0], pre_entraine=False)
        poids = torch.load(DOSSIER_MODELES / self.nom / "modele.pt", map_location="cpu")
        self.modele.load_state_dict(poids)
        self.modele.to(self.appareil).eval()

    def predire(self, img_bgr):
        """Image OpenCV (BGR, n'importe quelle taille) -> dictionnaire de résultats."""
        debut = time.perf_counter()
        x = torch.from_numpy(preparer_image(img_bgr, entrainement=False, variante=self.variante)).unsqueeze(0).to(self.appareil)
        with torch.inference_mode():
            probas = torch.softmax(self.modele(x).float(), dim=1)[0].cpu().numpy()
        i = int(np.argmax(probas))
        return {"classe": CLASSES[i], "nom": NOMS_CLASSES[CLASSES[i]], "confiance": round(float(probas[i]), 4),
                "p_distraction": round(float(1 - probas[0]), 4),
                "probas": {c: round(float(p), 4) for c, p in zip(CLASSES, probas)},
                "temps_ms": round((time.perf_counter() - debut) * 1000, 1), "modele": self.nom,
                "variante": self.variante}

    def expliquer(self, img_bgr):
        """Grad-CAM : image 224 x 224 (PNG encodé en base64) où le rouge = zones qui ont décidé."""
        import base64

        import cv2

        from gradcam import GradCAM, superposer
        if not hasattr(self, "_gradcam"):
            self._gradcam = GradCAM(self.modele)
        x = torch.from_numpy(preparer_image(img_bgr, entrainement=False, variante=self.variante))
        cam, _ = self._gradcam.carte(x.unsqueeze(0).to(self.appareil))
        petite = cv2.resize(img_bgr, (224, 224), interpolation=cv2.INTER_AREA)
        rgb = superposer(petite, cam)
        ok, png = cv2.imencode(".png", cv2.cvtColor(rgb, cv2.COLOR_RGB2BGR))
        return "data:image/png;base64," + base64.b64encode(png.tobytes()).decode("ascii")
