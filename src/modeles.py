"""
DriveSafely – Étape 5 : les 4 modèles candidats.

Ce fichier est une BOÎTE À OUTILS (comme pretraitement.py) : l'entraînement (étape 6),
l'évaluation (étape 7) et l'application appellent creer_modele() pour obtenir un modèle.

    Nom                  Rôle           Poids de départ
    resnet50             la référence   ImageNet (pré-entraîné)
    efficientnet_b0      le compromis   ImageNet (pré-entraîné)
    mobilenet_v3_large   le temps réel  ImageNet (pré-entraîné)
    petit_cnn            le témoin      aucun (appris à partir de zéro)

Apprentissage par transfert (partie B) : pour les 3 modèles pré-entraînés, on garde
le CORPS (extraction des caractéristiques) et on remplace la TÊTE
(1 000 sorties ImageNet -> 10 sorties c0 ... c9).

Lancé directement, il construit les 4 modèles et vérifie qu'une image 3 x 224 x 224
donne bien 10 probabilités :
    python src/modeles.py              (télécharge les poids ImageNet la 1re fois, ≈ 150 Mo)
    python src/modeles.py --sans-poids (sans téléchargement : vérifie seulement la structure)
"""
import argparse
import json
from pathlib import Path

import torch
from torch import nn
from torchvision import models

RACINE = Path(__file__).resolve().parent.parent
FICHIER_RECETTE = RACINE / "config" / "pretraitement.json"


def lire_classes():
    """Ordre des classes lu dans la recette de l'étape 4 (le même partout)."""
    recette = json.loads(FICHIER_RECETTE.read_text(encoding="utf-8"))
    return [c["code"] for c in recette["classes"]]


CLASSES = lire_classes()                      # ['c0', 'c1', ..., 'c9']
NB_CLASSES = len(CLASSES)                     # 10

CANDIDATS = {
    "resnet50": "Référence",
    "efficientnet_b0": "Compromis",
    "mobilenet_v3_large": "Temps réel",
    "petit_cnn": "Témoin (sans transfert)",
}


# ---------------------------------------------------------------------------
# Le petit CNN « maison » (partie C4) : uniquement des briques du cours
# ---------------------------------------------------------------------------
class PetitCNN(nn.Module):
    """4 blocs [convolution 3x3 -> BN -> ReLU -> max-pooling 2x2], puis moyenne globale et tête.

    Tailles : 3x224x224 -> 32x112x112 -> 64x56x56 -> 128x28x28 -> 256x14x14 -> 256 -> 10.
    À chaque bloc, l'image devient 2 fois plus petite et 2 fois plus « profonde ».
    """

    def __init__(self, nb_classes=NB_CLASSES, filtres=(32, 64, 128, 256), dropout=0.3):
        super().__init__()
        blocs, entree = [], 3                                  # 3 canaux : R, G, B
        for f in filtres:
            blocs += [
                nn.Conv2d(entree, f, kernel_size=3, padding=1, bias=False),  # convolution (ch. 4)
                nn.BatchNorm2d(f),                             # renormalise les valeurs
                nn.ReLU(inplace=True),                         # transformation ponctuelle
                nn.MaxPool2d(2),                               # divise la taille par 2
            ]
            entree = f
        self.corps = nn.Sequential(*blocs)
        self.moyenne = nn.AdaptiveAvgPool2d(1)                 # moyenne globale : 14x14 -> 1
        self.tete = nn.Sequential(nn.Flatten(), nn.Dropout(dropout), nn.Linear(entree, nb_classes))

    def forward(self, x):
        return self.tete(self.moyenne(self.corps(x)))


# ---------------------------------------------------------------------------
# Création d'un candidat
# ---------------------------------------------------------------------------
def creer_modele(nom, pre_entraine=True, nb_classes=NB_CLASSES):
    """Renvoie le modèle `nom` avec une tête à `nb_classes` sorties (scores bruts, sans softmax).

    pre_entraine=True  -> poids ImageNet (IMAGENET1K_V1) pour les 3 modèles du commerce.
    pre_entraine=False -> poids aléatoires (même structure, même vitesse, pas de téléchargement).
    Le petit CNN part toujours de zéro.
    """
    if nom == "resnet50":
        poids = models.ResNet50_Weights.IMAGENET1K_V1 if pre_entraine else None
        modele = models.resnet50(weights=poids)
        modele.fc = nn.Linear(modele.fc.in_features, nb_classes)                  # 2048 -> 10
    elif nom == "efficientnet_b0":
        poids = models.EfficientNet_B0_Weights.IMAGENET1K_V1 if pre_entraine else None
        modele = models.efficientnet_b0(weights=poids)
        modele.classifier[-1] = nn.Linear(modele.classifier[-1].in_features, nb_classes)  # 1280 -> 10
    elif nom == "mobilenet_v3_large":
        poids = models.MobileNet_V3_Large_Weights.IMAGENET1K_V1 if pre_entraine else None
        modele = models.mobilenet_v3_large(weights=poids)
        modele.classifier[-1] = nn.Linear(modele.classifier[-1].in_features, nb_classes)  # 1280 -> 10
    elif nom == "petit_cnn":
        modele = PetitCNN(nb_classes)
    else:
        raise ValueError(f"Modèle inconnu : {nom!r}. Choix possibles : {list(CANDIDATS)}")
    return modele


def tete_du_modele(modele):
    """La couche qu'on a remplacée (la seule nouvelle couche des modèles pré-entraînés)."""
    if isinstance(modele, PetitCNN):
        return modele.tete
    if isinstance(modele, models.ResNet):
        return modele.fc
    return modele.classifier[-1]                               # EfficientNet, MobileNetV3


# ---------------------------------------------------------------------------
# Gel / dégel (partie B : d'abord la tête seule, puis tout le réseau)
# ---------------------------------------------------------------------------
def geler_corps(modele):
    """Temps 1 (gel) : seule la nouvelle tête apprend, le corps ImageNet ne bouge pas."""
    if isinstance(modele, PetitCNN):
        raise ValueError("Le petit CNN n'a pas de corps pré-entraîné : rien à geler.")
    for p in modele.parameters():
        p.requires_grad = False
    for p in tete_du_modele(modele).parameters():
        p.requires_grad = True


def degeler_tout(modele):
    """Temps 2 (fine-tuning) : tout le réseau apprend (avec un pas d'apprentissage petit)."""
    for p in modele.parameters():
        p.requires_grad = True


def compter_parametres(modele):
    """(total, entraînables) : nombre de poids du modèle."""
    total = sum(p.numel() for p in modele.parameters())
    entrainables = sum(p.numel() for p in modele.parameters() if p.requires_grad)
    return total, entrainables


def taille_mo(modele):
    """Taille approximative du fichier sauvegardé : 4 octets par poids (float32)."""
    return sum(t.numel() * t.element_size() for t in modele.state_dict().values()) / 1e6


# ---------------------------------------------------------------------------
# Vérification : les 4 modèles donnent bien 10 probabilités
# ---------------------------------------------------------------------------
def main():
    parser = argparse.ArgumentParser(description="Construit et vérifie les 4 modèles candidats.")
    parser.add_argument("--sans-poids", action="store_true",
                        help="ne pas télécharger les poids ImageNet (vérifie seulement la structure)")
    args = parser.parse_args()

    x = torch.randn(1, 3, 224, 224)                            # une image au format de preparer_image()
    print("Les 4 modèles candidats")
    print("-" * 86)
    print(f"{'Modèle':<20}{'Rôle':<25}{'Paramètres':>12}{'Après gel':>12}{'Taille':>9}  Sortie")
    print("-" * 86)
    for nom, role in CANDIDATS.items():
        modele = creer_modele(nom, pre_entraine=not args.sans_poids).eval()
        total, _ = compter_parametres(modele)
        if isinstance(modele, PetitCNN):
            apres_gel = "—"
        else:
            geler_corps(modele)
            apres_gel = f"{compter_parametres(modele)[1]:,}".replace(",", " ")
        with torch.inference_mode():
            probas = torch.softmax(modele(x), dim=1)
        assert probas.shape == (1, NB_CLASSES), probas.shape
        assert abs(probas.sum().item() - 1) < 1e-4
        print(f"{nom:<20}{role:<25}{total:>12,}".replace(",", " ")
              + f"{apres_gel:>12}{taille_mo(modele):>6.1f} Mo  {tuple(probas.shape)}, somme = 1")
    print("-" * 86)
    print("« Après gel » = poids qui apprennent au temps 1 (seulement la nouvelle tête).")
    print(f"Classes : {', '.join(CLASSES)}")


if __name__ == "__main__":
    main()
