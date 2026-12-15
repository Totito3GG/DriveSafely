"""
VigiDrive – Étape 4, partie 2 : découpage par conducteur.

Lit data/driver_imgs_list.csv (Kaggle) et config/split.json,
puis écrit data/splits/train.csv, val.csv et test.csv.

Utilisation (depuis le dossier VigiDrive) :
    python src/split_par_conducteur.py
"""
import json
import sys
from pathlib import Path

import pandas as pd

RACINE = Path(__file__).resolve().parent.parent
FICHIER_LABELS = RACINE / "data" / "driver_imgs_list.csv"
FICHIER_SPLIT = RACINE / "config" / "split.json"
DOSSIER_SORTIE = RACINE / "data" / "splits"
JEUX = ["train", "val", "test"]


def main():
    # 1. Lire les données et la configuration
    if not FICHIER_LABELS.exists():
        sys.exit(f"Fichier introuvable : {FICHIER_LABELS}\n"
                 "Télécharger driver_imgs_list.csv depuis Kaggle et le mettre dans data/.")
    df = pd.read_csv(FICHIER_LABELS)
    split = json.loads(FICHIER_SPLIT.read_text(encoding="utf-8"))

    # 2. Vérifier la configuration : aucun conducteur dans deux jeux
    tous = [p for j in JEUX for p in split[j]]
    doublons = sorted({p for p in tous if tous.count(p) > 1})
    if doublons:
        sys.exit(f"ERREUR : conducteurs présents dans plusieurs jeux : {doublons}")

    # 3. Vérifier que chaque conducteur des données a un jeu
    sans_jeu = sorted(set(df.subject) - set(tous))
    if sans_jeu:
        sys.exit(f"ERREUR : conducteurs sans jeu : {sans_jeu}")

    # 4. Attribuer le jeu à chaque image selon son conducteur
    jeu_du_conducteur = {p: j for j in JEUX for p in split[j]}
    df["split"] = df.subject.map(jeu_du_conducteur)

    # 5. Écrire un fichier par jeu
    DOSSIER_SORTIE.mkdir(parents=True, exist_ok=True)
    for j in JEUX:
        df[df.split == j].drop(columns="split").to_csv(DOSSIER_SORTIE / f"{j}.csv", index=False)

    # 6. Résumé et contrôle de la répartition des classes
    print("Découpage par conducteur")
    print("-" * 46)
    for j in JEUX:
        part = df[df.split == j]
        print(f"{j:<6} {part.subject.nunique():>2} conducteurs  "
              f"{len(part):>6} images  ({len(part) / len(df):.1%})")
    print("-" * 46)
    print(f"Total  {df.subject.nunique():>2} conducteurs  {len(df):>6} images")

    pct = pd.crosstab(df.classname, df.split, normalize="columns")[JEUX] * 100
    pct["global"] = df.classname.value_counts(normalize=True).sort_index() * 100
    ecart = pct[JEUX].sub(pct["global"], axis=0).abs().max().max()
    print("\nPart de chaque classe dans chaque jeu (%) :")
    print(pct.round(1).to_string())
    print(f"\nÉcart maximal à la répartition globale : {ecart:.1f} point")
    print(f"Fichiers écrits dans : {DOSSIER_SORTIE}")


if __name__ == "__main__":
    main()