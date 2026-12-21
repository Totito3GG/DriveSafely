"""
DriveSafely – Étape 5 : à quoi ressemble une image avec chaque prétraitement du cours ?

Affiche une même image de conducteur avec : la recette de base, l'étirement de contraste sur Y (YCbCr),
la correction gamma + HSV (augmentation), les niveaux de gris et la norme du gradient de Sobel.
Utilisation : python src/apercu_variantes.py      Sortie : resultats/etape5_apercu_variantes.png
"""
from pathlib import Path

import cv2
import numpy as np
import pandas as pd

from pretraitement import augmenter_couleur, en_gris, en_sobel, etirer_contraste_y, lire_image

RACINE = Path(__file__).resolve().parent.parent


def main():
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    r = pd.read_csv(RACINE / "data" / "splits" / "train.csv").query("classname == 'c2'").iloc[0]
    rgb = cv2.cvtColor(lire_image(RACINE / "data" / "imgs_224" / r.classname / r.img), cv2.COLOR_BGR2RGB)
    rng = np.random.default_rng(3)
    vues = [("Base (RGB)", "—", rgb),
            ("Contraste étiré sur Y", "ch. 2 YCbCr + ch. 4", etirer_contraste_y(rgb)),
            ("Gamma + teinte HSV", "ch. 4 + ch. 3", augmenter_couleur(rgb, rng)),
            ("Niveaux de gris", "ch. 2", en_gris(rgb)),
            ("Gradient de Sobel", "ch. 4", en_sobel(rgb))]
    fig, axes = plt.subplots(1, 5, figsize=(17, 4))
    for ax, (titre, chap, img) in zip(axes, vues):
        ax.imshow(img)
        ax.set_title(f"{titre}\n({chap})", fontsize=10)
        ax.axis("off")
    plt.tight_layout()
    sortie = RACINE / "resultats" / "etape5_apercu_variantes.png"
    sortie.parent.mkdir(exist_ok=True)
    plt.savefig(sortie, dpi=120)
    print(f"Aperçu enregistré dans : {sortie}")


if __name__ == "__main__":
    main()
