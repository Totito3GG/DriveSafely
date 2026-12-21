"""
DriveSafely – Étape 7 : où le modèle regarde-t-il ? (Grad-CAM)

Grad-CAM (Selvaraju et al., 2017) colore les zones de l'image qui ont le plus pesé dans la décision :
  1. on garde les cartes de caractéristiques A_k de la DERNIÈRE couche de convolution (ex. 7 x 7) ;
  2. on calcule le gradient du score de la classe prédite par rapport à chaque carte ;
  3. poids w_k = moyenne de ce gradient sur la carte ; carte = ReLU(Σ w_k · A_k) ;
  4. on agrandit la carte à 224 x 224 (mise à l'échelle, ch. 4) et on la superpose à l'image.
Un bon modèle doit regarder les mains, le téléphone, le gobelet, la tête : pas le siège ni le fond.

Utilisation : python src/gradcam.py [--modele efficientnet_b0]
Sortie : resultats/gradcam_<modèle>.png (une image de test bien classée par classe)
"""
import argparse
import json
from pathlib import Path

import cv2
import numpy as np
import pandas as pd
import torch

from modeles import CLASSES, PetitCNN, creer_modele
from predicteur import DOSSIER_MODELES, NOMS_CLASSES, modele_par_defaut
from pretraitement import lire_image, preparer_image

RACINE = Path(__file__).resolve().parent.parent
DOSSIER_IMAGES = RACINE / "data" / "imgs_224"
DOSSIER_RESULTATS = RACINE / "resultats"


def derniere_convolution(modele):
    """La couche dont on observe les cartes de caractéristiques."""
    if isinstance(modele, PetitCNN):
        return modele.corps[-2]                 # ReLU du dernier bloc (256 x 28 x 28 avant le pooling)
    if hasattr(modele, "layer4"):
        return modele.layer4                    # ResNet-50 : 2048 x 7 x 7
    return modele.features[-1]                  # EfficientNet, MobileNetV3


class GradCAM:
    def __init__(self, modele):
        self.modele = modele.eval()
        couche = derniere_convolution(modele)
        couche.register_forward_hook(self._garder)

    def _garder(self, module, entree, sortie):
        self.activations = sortie
        if sortie.requires_grad:                       # seulement pendant le calcul Grad-CAM
            sortie.register_hook(lambda g: setattr(self, "gradients", g))   # gradient de la carte

    def carte(self, x, classe=None):
        x = x.requires_grad_(True)
        scores = self.modele(x)
        classe = int(scores.argmax(1)) if classe is None else classe
        self.modele.zero_grad()
        scores[0, classe].backward()
        poids = self.gradients.mean(dim=(2, 3), keepdim=True)          # w_k
        cam = torch.relu((poids * self.activations).sum(1))[0]         # ReLU(Σ w_k A_k)
        cam = cam.detach().cpu().numpy()
        cam = cv2.resize(cam, (224, 224), interpolation=cv2.INTER_LINEAR)
        return cam / (cam.max() + 1e-8), classe


def superposer(img_bgr, cam):
    chaleur = cv2.applyColorMap((cam * 255).astype(np.uint8), cv2.COLORMAP_JET)
    return cv2.cvtColor(cv2.addWeighted(img_bgr, 0.55, chaleur, 0.45, 0), cv2.COLOR_BGR2RGB)


def main():
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    p = argparse.ArgumentParser(description="Cartes Grad-CAM sur des images de test.")
    p.add_argument("--modele", default=None, help="dossier de models/ (défaut : meilleur sur la validation)")
    args = p.parse_args()
    dossier = args.modele or modele_par_defaut()
    recette = json.loads((DOSSIER_MODELES / dossier / "pretraitement.json").read_text(encoding="utf-8"))
    variante = recette.get("variante", "base")
    modele = creer_modele(dossier.split("__")[0], pre_entraine=False)
    modele.load_state_dict(torch.load(DOSSIER_MODELES / dossier / "modele.pt", map_location="cpu"))
    gradcam = GradCAM(modele)

    pred = pd.read_csv(DOSSIER_RESULTATS / "predictions" / f"{dossier}_test.csv")
    pred["predite"] = pred[[f"P_{c}" for c in CLASSES]].to_numpy().argmax(1)
    pred["juste"] = pred["predite"] == pred.classname.map(CLASSES.index)

    fig, axes = plt.subplots(2, 5, figsize=(16, 7.2))
    for ax, c in zip(axes.ravel(), CLASSES):
        lignes = pred[(pred.classname == c) & pred.juste]
        if lignes.empty:
            ax.axis("off")
            continue
        r = lignes.iloc[len(lignes) // 2]
        img = lire_image(DOSSIER_IMAGES / r.classname / r.img)
        x = torch.from_numpy(preparer_image(img, entrainement=False, variante=variante)).unsqueeze(0)
        cam, _ = gradcam.carte(x)
        ax.imshow(superposer(img, cam))
        ax.set_title(f"{c} {NOMS_CLASSES[c]}", fontsize=10)
        ax.axis("off")
    fig.suptitle(f"Grad-CAM – {dossier} : zones qui décident (rouge = fort), conducteurs de test",
                 x=0.01, ha="left", fontsize=12)
    plt.tight_layout()
    sortie = DOSSIER_RESULTATS / f"gradcam_{dossier}.png"
    plt.savefig(sortie, dpi=120)
    print(f"Grad-CAM enregistré dans : {sortie}")


if __name__ == "__main__":
    main()
