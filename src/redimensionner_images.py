"""
VigiDrive – Étape 4, partie 3 : redimensionnement des images.

Redimensionne UNE FOIS toutes les images de 640 x 480 à 224 x 224
(image entière, sans recadrage) et les enregistre dans data/imgs_224/,
avec la même organisation (c0 ... c9) et les mêmes noms de fichiers.

Utilisation (depuis le dossier VigiDrive) :
    python src/redimensionner_images.py
"""
from pathlib import Path

import cv2
import numpy as np
import pandas as pd

RACINE = Path(__file__).resolve().parent.parent
FICHIER_LABELS = RACINE / "data" / "driver_imgs_list.csv"
DOSSIER_SOURCE = RACINE / "data" / "imgs" / "train"
DOSSIER_SORTIE = RACINE / "data" / "imgs_224"
TAILLE = (224, 224)         # largeur, hauteur : taille d'entrée des CNN pré-entraînés sur ImageNet
QUALITE_JPEG = 95           # 95 / 100 : perte invisible, fichiers légers


def redimensionner(img):
    """Image entière -> 224 x 224. INTER_AREA = la meilleure méthode pour réduire une image."""
    return cv2.resize(img, TAILLE, interpolation=cv2.INTER_AREA)


def main():
    df = pd.read_csv(FICHIER_LABELS)
    deja_faites = 0
    for i, r in enumerate(df.itertuples(), start=1):
        sortie = DOSSIER_SORTIE / r.classname / r.img
        if sortie.exists():                      # permet de relancer le script sans tout refaire
            deja_faites += 1
            continue
        sortie.parent.mkdir(parents=True, exist_ok=True)
        img = cv2.imdecode(np.fromfile(str(DOSSIER_SOURCE / r.classname / r.img), np.uint8),
                           cv2.IMREAD_COLOR)
        ok, contenu = cv2.imencode(".jpg", redimensionner(img),
                                   [cv2.IMWRITE_JPEG_QUALITY, QUALITE_JPEG])
        contenu.tofile(str(sortie))
        if i % 2000 == 0:
            print(f"  {i:>6} / {len(df)} images redimensionnées")

    # Contrôle : toutes les images existent et font 224 x 224
    exemple = cv2.imdecode(np.fromfile(str(DOSSIER_SORTIE / df.classname[0] / df.img[0]), np.uint8),
                           cv2.IMREAD_COLOR)
    nb = sum(1 for _ in DOSSIER_SORTIE.glob("c*/*.jpg"))
    print("\nRedimensionnement terminé")
    print("-" * 46)
    print(f"Images dans data/imgs_224        : {nb} / {len(df)}")
    print(f"Déjà faites avant ce lancement   : {deja_faites}")
    print(f"Taille d'une image (exemple)     : {exemple.shape[1]} x {exemple.shape[0]}")
    print(f"Dossier                          : {DOSSIER_SORTIE}")


if __name__ == "__main__":
    main()