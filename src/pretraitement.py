"""
VigiDrive – Étape 4, parties 4 et 5 : normalisation et augmentation.

Ce fichier n'est pas un script à lancer une fois : c'est une BOÎTE À OUTILS.
L'entraînement, l'évaluation et l'application appellent preparer_image()
pour préparer chaque image de la même façon.

    entrainement=True  -> BGR->RGB, augmentation, normalisation
    entrainement=False -> BGR->RGB, normalisation   (validation, test, application)

Lancé directement, il montre un aperçu de l'augmentation sur de vraies images :
    python src/pretraitement.py
"""
import json
from pathlib import Path

import cv2
import numpy as np

# ---------------------------------------------------------------------------
# Paramètres du prétraitement (sauvegardés en JSON à la partie 6)
# ---------------------------------------------------------------------------
PARAMETRES = {
    "taille": [224, 224],                  # largeur, hauteur
    "moyenne": [0.485, 0.456, 0.406],      # ImageNet, ordre R, G, B
    "ecart_type": [0.229, 0.224, 0.225],
    "augmentation": {
        "rotation_deg": 10,                # entre -10° et +10°
        "zoom": [0.9, 1.1],                # entre 90 % et 110 %
        "decalage": 0.05,                  # jusqu'à 5 % de la taille
        "luminosite": 0.2,                 # ±20 %
        "contraste": 0.2,                  # ±20 %
        "retournement_horizontal": False,  # interdit : inverserait main droite / main gauche
    },
}


def lire_image(chemin):
    """Ouvre une image (BGR, comme OpenCV). Fonctionne avec espaces et accents sous Windows."""
    return cv2.imdecode(np.fromfile(str(chemin), dtype=np.uint8), cv2.IMREAD_COLOR)


# ---------------------------------------------------------------------------
# Partie 5 : augmentation (entraînement uniquement)
# ---------------------------------------------------------------------------
def augmenter(img, rng, p=PARAMETRES):
    """Petites variations aléatoires et réalistes. Jamais de retournement."""
    a = p["augmentation"]
    h, w = img.shape[:2]

    # Rotation + zoom + décalage en une seule opération géométrique
    angle = rng.uniform(-a["rotation_deg"], a["rotation_deg"])
    zoom = rng.uniform(*a["zoom"])
    dx = rng.uniform(-a["decalage"], a["decalage"]) * w
    dy = rng.uniform(-a["decalage"], a["decalage"]) * h
    M = cv2.getRotationMatrix2D((w / 2, h / 2), angle, zoom)
    M[:, 2] += (dx, dy)
    img = cv2.warpAffine(img, M, (w, h), borderMode=cv2.BORDER_REFLECT_101)

    # Contraste (autour de la moyenne de l'image) puis luminosité (proportionnelle)
    # Proportionnelle : une image sombre reste sombre mais ne devient jamais toute noire.
    contraste = 1 + rng.uniform(-a["contraste"], a["contraste"])
    luminosite = 1 + rng.uniform(-a["luminosite"], a["luminosite"])
    img = img.astype(np.float32)
    moyenne = img.mean()
    img = ((img - moyenne) * contraste + moyenne) * luminosite
    return np.clip(img, 0, 255).astype(np.uint8)


# ---------------------------------------------------------------------------
# Partie 4 : normalisation (toutes les images)
# ---------------------------------------------------------------------------
def normaliser(img, p=PARAMETRES):
    """uint8 [0, 255], hauteur x largeur x 3  ->  float32 centré, 3 x hauteur x largeur."""
    x = img.astype(np.float32) / 255.0
    x = (x - np.array(p["moyenne"], np.float32)) / np.array(p["ecart_type"], np.float32)
    return np.ascontiguousarray(x.transpose(2, 0, 1))      # ordre attendu par PyTorch


# ---------------------------------------------------------------------------
# Le pipeline complet pour une image
# ---------------------------------------------------------------------------
def preparer_image(img_bgr, entrainement=False, rng=None, p=PARAMETRES):
    """Image OpenCV (BGR, n'importe quelle taille) -> tableau 3 x 224 x 224 prêt pour le modèle."""
    largeur, hauteur = p["taille"]
    if img_bgr.shape[:2] != (hauteur, largeur):            # ex. image de la caméra en 640 x 480
        img_bgr = cv2.resize(img_bgr, (largeur, hauteur), interpolation=cv2.INTER_AREA)
    img = cv2.cvtColor(img_bgr, cv2.COLOR_BGR2RGB)          # piège 1 : BGR -> RGB
    if entrainement:
        img = augmenter(img, rng if rng is not None else np.random.default_rng(), p)
    return normaliser(img, p)
# ---------------------------------------------------------------------------
# Aperçu : lancé directement, montre l'augmentation sur 3 vraies images
# ---------------------------------------------------------------------------
def apercu():
    from pathlib import Path
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    import pandas as pd

    racine = Path(__file__).resolve().parent.parent
    train = pd.read_csv(racine / "data" / "splits" / "train.csv")
    exemples = train.groupby("classname").head(1).set_index("classname").loc[["c0", "c1", "c6"]]
    rng = np.random.default_rng(42)

    fig, axes = plt.subplots(3, 5, figsize=(15, 9))
    for ligne, (classe, r) in zip(axes, exemples.iterrows()):
        img = lire_image(racine / "data" / "imgs_224" / classe / r.img)
        ligne[0].imshow(cv2.cvtColor(img, cv2.COLOR_BGR2RGB))
        ligne[0].set_title(f"{classe} – originale", fontsize=11, fontweight="bold")
        for ax in ligne[1:]:
            ax.imshow(augmenter(cv2.cvtColor(img, cv2.COLOR_BGR2RGB), rng))
            ax.set_title("augmentée", fontsize=10)
        for ax in ligne:
            ax.axis("off")
    plt.suptitle("Augmentation : même comportement, petites variations réalistes (jamais de miroir)")
    plt.tight_layout()
    sortie = racine / "data" / "apercu_augmentation.png"
    plt.savefig(sortie, dpi=110)

    x = preparer_image(img, entrainement=False)
    print("Prétraitement d'une image (sans augmentation)")
    print("-" * 46)
    print(f"Forme             : {x.shape}   (couleurs x hauteur x largeur)")
    print(f"Type              : {x.dtype}")
    print(f"Valeur min / max  : {x.min():.2f} / {x.max():.2f}")
    print(f"Moyenne par canal : {np.round(x.mean(axis=(1, 2)), 2)}  (R, G, B)")
    print(f"\nAperçu de l'augmentation enregistré dans : {sortie}")


if __name__ == "__main__":
    apercu()


# ---------------------------------------------------------------------------
# Aperçu : lancé