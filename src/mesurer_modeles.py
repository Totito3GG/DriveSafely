"""
DriveSafely – Étape 5 : mesures pour choisir le modèle (partie D).

Pour chacun des 4 candidats, mesure :
  - le nombre de paramètres et la taille du fichier ;
  - le temps pour analyser UNE image (comme dans la voiture, image par image),
    sur le processeur (CPU) et sur la carte graphique (GPU) si elle existe.

Pourquoi des poids aléatoires ? La vitesse dépend de la STRUCTURE du réseau, pas de la
valeur des poids : inutile de télécharger les poids ImageNet pour cette mesure.

Budget temps réel : les séquences d'alerte sont simulées à 10 images/s,
donc le modèle doit analyser une image en moins de 100 ms.

Utilisation (depuis le dossier du projet, .venv activé) :
    python src/mesurer_modeles.py
Résultats : resultats/etape5_mesures_modeles.csv et .png
"""
import argparse
import platform
import statistics
import time
from pathlib import Path

import numpy as np
import pandas as pd
import torch

from modeles import CANDIDATS, compter_parametres, creer_modele, taille_mo
from pretraitement import lire_image, preparer_image

RACINE = Path(__file__).resolve().parent.parent
DOSSIER_IMAGES = RACINE / "data" / "imgs_224"
FICHIER_TEST = RACINE / "data" / "splits" / "test.csv"
DOSSIER_RESULTATS = RACINE / "resultats"
BUDGET_MS = 100                                   # 10 images par seconde


def une_image_de_test():
    """Une vraie image d'un conducteur de test, préparée comme dans l'application.
    Si les données ne sont pas là, une image aléatoire de même forme (la vitesse est la même)."""
    if FICHIER_TEST.exists():
        r = pd.read_csv(FICHIER_TEST).iloc[0]
        img = lire_image(DOSSIER_IMAGES / r.classname / r.img)
        if img is not None:
            return preparer_image(img, entrainement=False), f"{r.classname}/{r.img}"
    rng = np.random.default_rng(0)
    return rng.standard_normal((3, 224, 224)).astype(np.float32), "image aléatoire (données absentes)"


def mesurer_temps_ms(modele, x, appareil, repetitions):
    """Temps médian (ms) pour analyser une image. On chauffe d'abord le modèle :
    les premiers passages sont toujours plus lents (allocation mémoire, compilation)."""
    modele = modele.to(appareil).eval()
    x = x.to(appareil)
    temps = []
    with torch.inference_mode():
        for i in range(10 + repetitions):
            if appareil == "cuda":
                torch.cuda.synchronize()          # le GPU travaille en arrière-plan : on attend
            debut = time.perf_counter()
            modele(x)
            if appareil == "cuda":
                torch.cuda.synchronize()
            if i >= 10:                           # les 10 premiers passages = chauffe, non comptés
                temps.append((time.perf_counter() - debut) * 1000)
    return statistics.median(temps)


def mesurer_pretraitement_ms(repetitions):
    """Temps de preparer_image() sur une image caméra 640 x 480 (redimensionnement compris)."""
    img = np.random.default_rng(0).integers(0, 256, (480, 640, 3), dtype=np.uint8)
    temps = []
    for _ in range(repetitions):
        debut = time.perf_counter()
        preparer_image(img, entrainement=False)
        temps.append((time.perf_counter() - debut) * 1000)
    return statistics.median(temps)


def graphique(df, machine, sortie):
    """Deux graphiques côte à côte : taille des modèles et temps par image."""
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    bleu, orange, gris = "#257de0", "#f47230", "#666666"
    noms = df["modele"].tolist()
    y = np.arange(len(noms))
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(13, 4.8))

    # 1. Nombre de paramètres (en millions)
    ax1.barh(y, df["parametres"] / 1e6, color=bleu, height=0.55)
    for i, v in enumerate(df["parametres"] / 1e6):
        ax1.text(v, i, f"  {v:.1f} M", va="center", fontsize=10)
    ax1.set_title("Taille du modèle (millions de paramètres)", fontsize=12, loc="left")
    ax1.set_xlim(0, df["parametres"].max() / 1e6 * 1.25)

    # 2. Temps par image, CPU et GPU
    a_gpu = df["gpu_ms"].notna().any()
    h = 0.38 if a_gpu else 0.55
    ax2.barh(y - (h / 2 if a_gpu else 0), df["cpu_ms"], color=bleu, height=h, label="Processeur (CPU)")
    for i, v in enumerate(df["cpu_ms"]):
        ax2.text(v, i - (h / 2 if a_gpu else 0), f"  {v:.1f} ms", va="center", fontsize=9)
    if a_gpu:
        ax2.barh(y + h / 2, df["gpu_ms"], color=orange, height=h, label="Carte graphique (GPU)")
        for i, v in enumerate(df["gpu_ms"]):
            ax2.text(v, i + h / 2, f"  {v:.1f} ms", va="center", fontsize=9)
    ax2.axvline(BUDGET_MS, color=gris, linestyle="--", linewidth=1.2)
    ax2.text(BUDGET_MS, -0.75, f" budget {BUDGET_MS} ms (10 images/s)", color=gris, fontsize=9, va="center")
    ax2.set_title("Temps pour analyser une image (plus court = mieux)", fontsize=12, loc="left")
    ax2.set_xlim(0, max(df["cpu_ms"].max(), BUDGET_MS) * 1.6)
    ax2.legend(loc="lower right", frameon=False, fontsize=9)

    for ax in (ax1, ax2):
        ax.set_yticks(y, noms)
        ax.set_ylim(len(noms) - 0.5, -1)              # du haut vers le bas, place pour l'étiquette du budget
        ax.grid(axis="x", color="#e5e5e5", linewidth=0.8)
        ax.set_axisbelow(True)
        for cote in ("top", "right"):
            ax.spines[cote].set_visible(False)
    fig.suptitle(f"Étape 5 – les 4 candidats   ·   {machine}", fontsize=10, color=gris, x=0.01, ha="left")
    plt.tight_layout()
    plt.savefig(sortie, dpi=120)
    plt.close(fig)


def main():
    parser = argparse.ArgumentParser(description="Mesure taille et vitesse des 4 modèles candidats.")
    parser.add_argument("--repetitions", type=int, default=50, help="passages mesurés par modèle (défaut 50)")
    args = parser.parse_args()

    image, origine = une_image_de_test()
    x = torch.from_numpy(image).unsqueeze(0)               # 1 x 3 x 224 x 224
    a_gpu = torch.cuda.is_available()
    nom_gpu = torch.cuda.get_device_name(0) if a_gpu else "aucun GPU détecté"
    machine = f"CPU : {platform.processor() or platform.machine()} ({torch.get_num_threads()} threads) · GPU : {nom_gpu}"

    print("Mesure des 4 modèles candidats")
    print("-" * 78)
    print(f"Image utilisée : {origine}")
    print(f"Machine        : {machine}")
    print(f"PyTorch        : {torch.__version__}")
    if not a_gpu:
        print("ATTENTION : pas de GPU visible par PyTorch. Vérifier l'installation de torch avec CUDA "
              "(voir requirements.txt).")
    print("-" * 78)

    lignes = []
    for nom, role in CANDIDATS.items():
        modele = creer_modele(nom, pre_entraine=False)
        total, _ = compter_parametres(modele)
        cpu_ms = mesurer_temps_ms(modele, x, "cpu", args.repetitions)
        gpu_ms = mesurer_temps_ms(modele, x, "cuda", args.repetitions) if a_gpu else None
        lignes.append({"modele": nom, "role": role, "parametres": total,
                       "taille_mo": round(taille_mo(modele), 1),
                       "cpu_ms": round(cpu_ms, 2), "cpu_images_s": round(1000 / cpu_ms, 1),
                       "gpu_ms": round(gpu_ms, 2) if gpu_ms else None,
                       "gpu_images_s": round(1000 / gpu_ms, 1) if gpu_ms else None})
        texte_gpu = f"{gpu_ms:7.2f} ms" if gpu_ms else "      —"
        print(f"{nom:<20} {total / 1e6:5.1f} M param.   CPU {cpu_ms:7.2f} ms   GPU {texte_gpu}")
        del modele
        if a_gpu:
            torch.cuda.empty_cache()

    pre_ms = mesurer_pretraitement_ms(args.repetitions)
    print("-" * 78)
    print(f"Prétraitement d'une image caméra 640 x 480 (preparer_image) : {pre_ms:.2f} ms")
    print(f"Budget temps réel : {BUDGET_MS} ms par image (10 images/s), prétraitement compris.")

    df = pd.DataFrame(lignes)
    df["pretraitement_ms"] = round(pre_ms, 2)
    df["machine"] = machine
    df["pytorch"] = torch.__version__
    DOSSIER_RESULTATS.mkdir(exist_ok=True)
    df.to_csv(DOSSIER_RESULTATS / "etape5_mesures_modeles.csv", index=False)
    graphique(df, machine, DOSSIER_RESULTATS / "etape5_mesures_modeles.png")
    print(f"\nRésultats écrits dans : {DOSSIER_RESULTATS}")


if __name__ == "__main__":
    main()
