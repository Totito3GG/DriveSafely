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
# ---------------------------------------------------------------------------
# Étape 5 (étude d'ablation) : variantes de prétraitement tirées du cours
#   base         : la recette de l'étape 4
#   couleur      : + correction gamma (ch. 4) et variation teinte / saturation en HSV (ch. 3)
#                  à l'entraînement seulement
#   contraste_y  : étirement de contraste (ch. 4) sur la luminance Y de l'espace YCbCr (ch. 2),
#                  à l'entraînement ET à l'utilisation
#   gris         : niveaux de gris (ch. 2), recopiés sur 3 canaux
#   sobel        : norme du gradient de Sobel (ch. 4), recopiée sur 3 canaux
# Plusieurs variantes se combinent avec « + » (ex. « contraste_y+couleur »).
# ---------------------------------------------------------------------------
VARIANTES = ["base", "couleur", "contraste_y", "gris", "sobel", "contraste_y+couleur"]


def options_variante(variante):
    options = set((variante or "base").split("+")) - {"base"}
    inconnues = options - {"couleur", "contraste_y", "gris", "sobel"}
    if inconnues:
        raise ValueError(f"Variante inconnue : {inconnues}. Choix : {VARIANTES}")
    return options


def etirer_contraste_y(img_rgb, bas=1, haut=99):
    """Ch. 4 : s = (r − r_min) / (r_max − r_min) × 255, appliqué à la luminance Y (YCbCr, ch. 2).
    r_min et r_max = centiles 1 et 99 : un pixel très clair ou très sombre isolé ne fausse pas l'étirement."""
    ycc = cv2.cvtColor(img_rgb, cv2.COLOR_RGB2YCrCb)
    y = ycc[:, :, 0].astype(np.float32)
    r_min, r_max = np.percentile(y, [bas, haut])
    if r_max - r_min > 1:
        ycc[:, :, 0] = np.clip((y - r_min) / (r_max - r_min) * 255, 0, 255).astype(np.uint8)
    return cv2.cvtColor(ycc, cv2.COLOR_YCrCb2RGB)


def augmenter_couleur(img_rgb, rng):
    """Ch. 4 : correction gamma s = 255 · (r / 255)^γ ; ch. 3 : teinte et saturation en HSV."""
    gamma = rng.uniform(0.7, 1.4)
    table = (255 * (np.arange(256) / 255) ** gamma).clip(0, 255).astype(np.uint8)
    img = cv2.LUT(img_rgb, table)
    hsv = cv2.cvtColor(img, cv2.COLOR_RGB2HSV).astype(np.int16)
    hsv[:, :, 0] = (hsv[:, :, 0] + rng.integers(-5, 6)) % 180            # teinte (OpenCV : 0 à 179)
    hsv[:, :, 1] = np.clip(hsv[:, :, 1] * rng.uniform(0.8, 1.2), 0, 255)  # saturation
    return cv2.cvtColor(hsv.astype(np.uint8), cv2.COLOR_HSV2RGB)


def en_gris(img_rgb):
    gris = cv2.cvtColor(img_rgb, cv2.COLOR_RGB2GRAY)
    return cv2.merge([gris, gris, gris])


def en_sobel(img_rgb):
    """Ch. 4 : magnitude du gradient sqrt(Gx² + Gy²) avec les noyaux de Sobel 3 x 3."""
    gris = cv2.cvtColor(img_rgb, cv2.COLOR_RGB2GRAY).astype(np.float32)
    gx = cv2.Sobel(gris, cv2.CV_32F, 1, 0, ksize=3)
    gy = cv2.Sobel(gris, cv2.CV_32F, 0, 1, ksize=3)
    mag = cv2.magnitude(gx, gy)
    mag = (mag / max(float(mag.max()), 1e-6) * 255).astype(np.uint8)
    return cv2.merge([mag, mag, mag])


def preparer_image(img_bgr, entrainement=False, rng=None, p=PARAMETRES, variante="base"):
    """Image OpenCV (BGR, n'importe quelle taille) -> tableau 3 x 224 x 224 prêt pour le modèle.
    `variante` : voir VARIANTES ; la même variante doit servir à l'entraînement et à l'utilisation."""
    options = options_variante(variante)
    largeur, hauteur = p["taille"]
    if img_bgr.shape[:2] != (hauteur, largeur):            # ex. image de la caméra en 640 x 480
        img_bgr = cv2.resize(img_bgr, (largeur, hauteur), interpolation=cv2.INTER_AREA)
    img = cv2.cvtColor(img_bgr, cv2.COLOR_BGR2RGB)          # piège 1 : BGR -> RGB
    if entrainement:
        rng = rng if rng is not None else np.random.default_rng()
        img = augmenter(img, rng, p)
        if "couleur" in options:
            img = augmenter_couleur(img, rng)
    if "contraste_y" in options:
        img = etirer_contraste_y(img)
    if "gris" in options:
        img = en_gris(img)
    if "sobel" in options:
        img = en_sobel(img)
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
