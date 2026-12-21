"""
DriveSafely – Étapes 6 et 7 : lecture des images pour PyTorch.

Relie les fichiers de l'étape 4 au modèle :
    data/splits/<jeu>.csv  (quelle image, quel conducteur, quelle classe)
    data/imgs_224/<classe>/<image>  (images déjà redimensionnées en 224 x 224)
    preparer_image()  (même prétraitement partout : RGB, normalisation, augmentation si entraînement)
"""
from pathlib import Path

import numpy as np
import pandas as pd
import torch
from torch.utils.data import Dataset

from modeles import CLASSES
from pretraitement import lire_image, preparer_image

RACINE = Path(__file__).resolve().parent.parent
DOSSIER_SPLITS = RACINE / "data" / "splits"
DOSSIER_IMAGES = RACINE / "data" / "imgs_224"


def lire_jeu(jeu, limite=None, graine=0):
    """Tableau des images d'un jeu ('train', 'val' ou 'test').
    `limite` : ne garder que quelques images par classe (essai rapide du code)."""
    df = pd.read_csv(DOSSIER_SPLITS / f"{jeu}.csv")
    if limite:
        df = df.sample(frac=1, random_state=graine).groupby("classname").head(limite)
    return df.reset_index(drop=True)


class ImagesConducteurs(Dataset):
    """Renvoie (image 3 x 224 x 224, numéro de classe 0..9) pour chaque ligne du tableau."""

    def __init__(self, df, entrainement=False, variante="base"):
        self.df = df.reset_index(drop=True)
        self.entrainement = entrainement
        self.variante = variante
        self.indice_classe = {c: i for i, c in enumerate(CLASSES)}

    def __len__(self):
        return len(self.df)

    def __getitem__(self, i):
        r = self.df.iloc[i]
        img = lire_image(DOSSIER_IMAGES / r.classname / r.img)
        if img is None:
            raise FileNotFoundError(f"Image illisible : {DOSSIER_IMAGES / r.classname / r.img}")
        # Un générateur aléatoire différent par image et par passage : augmentation variée
        rng = np.random.default_rng() if self.entrainement else None
        x = preparer_image(img, entrainement=self.entrainement, rng=rng, variante=self.variante)
        return torch.from_numpy(x), self.indice_classe[r.classname]
