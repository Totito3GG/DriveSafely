"""
VigiDrive – Étape 4, partie 1 : vérification des images.

Pour chaque image de data/driver_imgs_list.csv, vérifie qu'elle :
  - existe sur le disque,
  - s'ouvre (fichier non corrompu),
  - fait 640 x 480 pixels en couleur.
Écrit la liste des images à problème dans data/images_a_probleme.csv.

Utilisation (depuis le dossier VigiDrive) :
    python src/verifier_images.py
"""
import sys
from pathlib import Path

import cv2
import numpy as np
import pandas as pd

RACINE = Path(__file__).resolve().parent.parent
FICHIER_LABELS = RACINE / "data" / "driver_imgs_list.csv"
DOSSIER_IMAGES = RACINE / "data" / "imgs" / "train"
FICHIER_PROBLEMES = RACINE / "data" / "images_a_probleme.csv"
TAILLE_ATTENDUE = (480, 640, 3)   # hauteur, largeur, canaux (couleur)


def lire_image(chemin):
    """Ouvre une image ; renvoie None si elle est illisible.
    (np.fromfile + imdecode fonctionne aussi avec des accents dans le chemin sous Windows.)"""
    try:
        return cv2.imdecode(np.fromfile(str(chemin), dtype=np.uint8), cv2.IMREAD_COLOR)
    except Exception:
        return None


def main():
    if not DOSSIER_IMAGES.exists():
        sys.exit(f"Dossier introuvable : {DOSSIER_IMAGES}\n"
                 "Extraire imgs.zip de Kaggle dans data/ (on doit avoir data/imgs/train/c0 ... c9).")
    df = pd.read_csv(FICHIER_LABELS)

    # 1. Vérifier chaque image listée dans le fichier d'étiquettes
    problemes = []
    for i, r in enumerate(df.itertuples(), start=1):
        chemin = DOSSIER_IMAGES / r.classname / r.img
        if not chemin.exists():
            probleme = "fichier absent"
        else:
            img = lire_image(chemin)
            if img is None:
                probleme = "illisible"
            elif img.shape != TAILLE_ATTENDUE:
                probleme = f"taille {img.shape[1]}x{img.shape[0]}"
            else:
                probleme = None
        if probleme:
            problemes.append((r.img, r.classname, r.subject, probleme))
        if i % 2000 == 0:
            print(f"  {i:>6} / {len(df)} images vérifiées")

    # 2. Chercher les images présentes sur le disque mais absentes du fichier d'étiquettes
    sur_disque = {(p.parent.name, p.name) for p in DOSSIER_IMAGES.glob("c*/*.jpg")}
    dans_labels = set(zip(df.classname, df.img))
    en_trop = sur_disque - dans_labels

    # 3. Résumé
    rapport = pd.DataFrame(problemes, columns=["img", "classname", "subject", "probleme"])
    print("\nVérification des images")
    print("-" * 46)
    print(f"Images dans le fichier d'étiquettes : {len(df)}")
    print(f"Images sur le disque                : {len(sur_disque)}")
    print(f"Images sans étiquette (en trop)     : {len(en_trop)}")
    print(f"Images à problème                   : {len(rapport)}")
    if len(rapport):
        print(rapport.probleme.value_counts().to_string())
    print(f"Images utilisables                  : {len(df) - len(rapport)}")
    rapport.to_csv(FICHIER_PROBLEMES, index=False)
    print(f"\nListe des problèmes écrite dans : {FICHIER_PROBLEMES}")


if __name__ == "__main__":
    main()