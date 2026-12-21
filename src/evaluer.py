"""
DriveSafely – Étape 7 : évaluation des modèles entraînés.

Pour chaque modèle de models/ :
  1. prédit les 10 probabilités pour chaque image de VALIDATION et de TEST
     -> resultats/predictions/<modele>_<jeu>.csv  (réutilisées par la logique d'alerte, étape 8) ;
  2. calcule les métriques décidées dans PROJECT_CONTEXT.md :
       multi-classe : accuracy, F1 macro ;
       binaire sûr / distrait (p = 1 − P(c0), seuil 0,5) : F1 « distrait », F1 « sûr »,
       accuracy équilibrée ;
       par conducteur de test (volet 2 : généralisation à des conducteurs jamais vus) ;
  3. trace les graphiques du rapport.

Utilisation : python src/evaluer.py
Sorties dans resultats/ :
    etape7_resume.csv               une ligne par modèle et par jeu
    etape7_par_conducteur.csv       accuracy et F1 macro par conducteur de test
    etape7_comparaison.png          F1 macro validation / test des 4 modèles
    etape7_courbes_<modele>.png     courbes d'apprentissage
    etape7_confusion_<modele>.png   matrice de confusion sur le test
    etape7_par_conducteur.png       F1 macro par conducteur de test
"""
import json
from pathlib import Path

import numpy as np
import pandas as pd
import torch
from sklearn.metrics import balanced_accuracy_score, confusion_matrix, f1_score
from torch.utils.data import DataLoader

from jeu_de_donnees import ImagesConducteurs, lire_jeu
from modeles import CANDIDATS, CLASSES, creer_modele

RACINE = Path(__file__).resolve().parent.parent
DOSSIER_MODELES = RACINE / "models"
DOSSIER_RESULTATS = RACINE / "resultats"
DOSSIER_PREDICTIONS = DOSSIER_RESULTATS / "predictions"
NOMS_CLASSES = {c["code"]: c["nom"] for c in
                json.loads((RACINE / "config" / "pretraitement.json").read_text(encoding="utf-8"))["classes"]}
BLEU, ORANGE, GRIS = "#257de0", "#f47230", "#666666"


def predire(modele, df, appareil, variante="base", batch=64, workers=4, demi=False):
    """Tableau des images + 10 colonnes de probabilités (P_c0 ... P_c9).
    demi=True : poids et calculs en 16 bits (quantification, ch. 2)."""
    chargeur = DataLoader(ImagesConducteurs(df, variante=variante), batch_size=batch, shuffle=False,
                          num_workers=workers)
    probas = []
    modele.eval()
    with torch.inference_mode():
        for x, _ in chargeur:
            x = x.to(appareil)
            if demi:
                x = x.half()
            probas.append(torch.softmax(modele(x).float(), dim=1).cpu().numpy())
    sortie = df[["subject", "classname", "img"]].copy()
    sortie[[f"P_{c}" for c in CLASSES]] = np.concatenate(probas)
    return sortie


def metriques(pred):
    vraies = pred.classname.map(CLASSES.index).to_numpy()
    probas = pred[[f"P_{c}" for c in CLASSES]].to_numpy()
    predites = probas.argmax(1)
    distrait_vrai = vraies != 0
    distrait_predit = (1 - probas[:, 0]) >= 0.5               # p = 1 − P(c0)
    return {"accuracy": (vraies == predites).mean(),
            "f1_macro": f1_score(vraies, predites, average="macro", labels=range(len(CLASSES))),
            "binaire_f1_distrait": f1_score(distrait_vrai, distrait_predit),
            "binaire_f1_sur": f1_score(~distrait_vrai, ~distrait_predit),
            "binaire_accuracy_equilibree": balanced_accuracy_score(distrait_vrai, distrait_predit)}


def graphique_comparaison(resume, sortie, index="modele", titre="F1 macro (10 classes) sur des conducteurs jamais vus"):
    import matplotlib.pyplot as plt
    pivot = resume.pivot(index=index, columns="jeu", values="f1_macro")
    if index == "modele":
        pivot = pivot.reindex([m for m in CANDIDATS if m in pivot.index])
    else:
        pivot = pivot.sort_values("val", ascending=False)
    y, h = np.arange(len(pivot)), 0.38
    fig, ax = plt.subplots(figsize=(9, 0.9 * len(pivot) + 1.6))
    for decalage, jeu, couleur, nom in [(-h / 2, "val", BLEU, "Validation"), (h / 2, "test", ORANGE, "Test")]:
        ax.barh(y + decalage, pivot[jeu], height=h, color=couleur, label=nom)
        for i, v in enumerate(pivot[jeu]):
            ax.text(v, i + decalage, f" {v:.3f}", va="center", fontsize=9)
    ax.set_yticks(y, pivot.index)
    ax.set_ylim(len(pivot) - 0.5, -0.5)
    ax.set_xlim(0, 1.12)
    ax.set_title(titre, loc="left", fontsize=12)
    ax.legend(loc="lower right", frameon=False)
    _style(ax)
    plt.tight_layout()
    plt.savefig(sortie, dpi=120)
    plt.close(fig)


def graphique_courbes(nom, sortie):
    import matplotlib.pyplot as plt
    h = pd.read_csv(DOSSIER_MODELES / nom / "historique.csv")   # nom = dossier du modèle
    fig, (a1, a2) = plt.subplots(1, 2, figsize=(11, 3.8))
    a1.plot(h.epoque, h.train_perte, color=BLEU, lw=2, marker="o", label="Entraînement")
    a1.plot(h.epoque, h.val_perte, color=ORANGE, lw=2, marker="o", label="Validation")
    a1.set_title("Perte (plus bas = mieux)", loc="left")
    a2.plot(h.epoque, h.train_accuracy, color=BLEU, lw=2, marker="o", label="Entraînement (accuracy)")
    a2.plot(h.epoque, h.val_f1_macro, color=ORANGE, lw=2, marker="o", label="Validation (F1 macro)")
    a2.set_title("Score (plus haut = mieux)", loc="left")
    gel = h[h.temps == "gel"]
    for ax in (a1, a2):
        if len(gel):
            ax.axvspan(0.5, gel.epoque.max() + 0.5, color="#efefef", zorder=0)
            ax.text(0.6, 0.97, "gel", transform=ax.get_xaxis_transform(), fontsize=9, color=GRIS, va="top")
        ax.set_xlabel("Époque")
        ax.legend(frameon=False, fontsize=9)
        _style(ax, grille="y")
    fig.suptitle(f"{nom} – courbes d'apprentissage", x=0.01, ha="left", fontsize=11)
    plt.tight_layout()
    plt.savefig(sortie, dpi=120)
    plt.close(fig)


def graphique_confusion(pred, nom, sortie):
    import matplotlib.pyplot as plt
    vraies = pred.classname.map(CLASSES.index)
    predites = pred[[f"P_{c}" for c in CLASSES]].to_numpy().argmax(1)
    cm = confusion_matrix(vraies, predites, labels=range(len(CLASSES)), normalize="true") * 100
    fig, ax = plt.subplots(figsize=(8.5, 7))
    ax.imshow(cm, cmap="Blues", vmin=0, vmax=100)
    for i in range(len(CLASSES)):
        for j in range(len(CLASSES)):
            if cm[i, j] >= 1:
                ax.text(j, i, f"{cm[i, j]:.0f}", ha="center", va="center", fontsize=9,
                        color="white" if cm[i, j] > 55 else "#191919")
    etiquettes = [f"{c} {NOMS_CLASSES[c]}" for c in CLASSES]
    ax.set_xticks(range(len(CLASSES)), CLASSES)
    ax.set_yticks(range(len(CLASSES)), etiquettes, fontsize=9)
    ax.set_xlabel("Classe prédite")
    ax.set_ylabel("Vraie classe")
    ax.set_title(f"{nom} – matrice de confusion sur le test (% de chaque vraie classe)", loc="left", fontsize=11)
    plt.tight_layout()
    plt.savefig(sortie, dpi=120)
    plt.close(fig)


def graphique_par_conducteur(par_cond, sortie):
    import matplotlib.pyplot as plt
    pivot = par_cond.pivot(index="subject", columns="modele", values="f1_macro")
    modeles = [m for m in CANDIDATS if m in pivot.columns]
    couleurs = [BLEU, ORANGE, "#00b894", "#f2a600"]
    x, w = np.arange(len(pivot)), 0.8 / len(modeles)
    fig, ax = plt.subplots(figsize=(9, 4))
    for k, m in enumerate(modeles):
        ax.bar(x + (k - (len(modeles) - 1) / 2) * w, pivot[m], width=w * 0.92, color=couleurs[k], label=m)
    ax.set_xticks(x, pivot.index)
    ax.set_ylim(0, 1.05)
    ax.set_title("F1 macro par conducteur de test : la généralisation est-elle stable ?", loc="left", fontsize=11)
    ax.legend(frameon=False, fontsize=9, ncol=2)
    _style(ax, grille="y")
    plt.tight_layout()
    plt.savefig(sortie, dpi=120)
    plt.close(fig)


def _style(ax, grille="x"):
    ax.grid(axis=grille, color="#e5e5e5", linewidth=0.8)
    ax.set_axisbelow(True)
    for cote in ("top", "right"):
        ax.spines[cote].set_visible(False)


def modeles_entraines():
    """Liste de (dossier, modèle, variante) pour chaque modèle entraîné dans models/."""
    liste = []
    for d in sorted(DOSSIER_MODELES.glob("*/modele.pt")):
        dossier = d.parent
        infos = json.loads((dossier / "infos.json").read_text(encoding="utf-8")) if (dossier / "infos.json").exists() else {}
        nom = infos.get("modele", dossier.name.split("__")[0])
        variante = infos.get("variante", dossier.name.split("__")[1] if "__" in dossier.name else "base")
        liste.append((dossier.name, nom, variante))
    ordre = {m: i for i, m in enumerate(CANDIDATS)}
    return sorted(liste, key=lambda t: (t[2] != "base", ordre.get(t[1], 9), t[2]))


def charger(dossier, nom, appareil):
    modele = creer_modele(nom, pre_entraine=False)
    modele.load_state_dict(torch.load(DOSSIER_MODELES / dossier / "modele.pt", map_location="cpu"))
    return modele.to(appareil)


def main():
    import matplotlib
    matplotlib.use("Agg")
    appareil = "cuda" if torch.cuda.is_available() else "cpu"
    entraines = modeles_entraines()
    if not entraines:
        raise SystemExit("Aucun modèle entraîné dans models/. Lancer d'abord : python src/entrainer.py")
    DOSSIER_PREDICTIONS.mkdir(parents=True, exist_ok=True)
    jeux = {"val": lire_jeu("val"), "test": lire_jeu("test")}

    resume, par_cond = [], []
    for dossier, nom, variante in entraines:
        modele = charger(dossier, nom, appareil)
        for jeu, df in jeux.items():
            pred = predire(modele, df, appareil, variante)
            pred.to_csv(DOSSIER_PREDICTIONS / f"{dossier}_{jeu}.csv", index=False)
            resume.append({"dossier": dossier, "modele": nom, "variante": variante, "jeu": jeu,
                           **{k: round(float(v), 4) for k, v in metriques(pred).items()}})
            if jeu == "test" and variante == "base":
                for sujet, g in pred.groupby("subject"):
                    par_cond.append({"modele": nom, "subject": sujet, "images": len(g),
                                     **{k: round(float(v), 4) for k, v in metriques(g).items()}})
                graphique_confusion(pred, nom, DOSSIER_RESULTATS / f"etape7_confusion_{dossier}.png")
        graphique_courbes(dossier, DOSSIER_RESULTATS / f"etape7_courbes_{dossier}.png")
        print(f"{dossier} évalué.")

    resume = pd.DataFrame(resume)
    # Quantification 16 bits (ch. 2) du meilleur modèle sur la validation : le score change-t-il ?
    val = resume[resume.jeu == "val"].sort_values("f1_macro", ascending=False)
    meilleur = val.iloc[0]
    if appareil == "cuda":
        modele = charger(meilleur.dossier, meilleur.modele, appareil).half()
        pred = predire(modele, jeux["test"], appareil, meilleur.variante, demi=True)
        resume = pd.concat([resume, pd.DataFrame([{"dossier": meilleur.dossier, "modele": meilleur.modele,
                            "variante": meilleur.variante, "jeu": "test_16bits",
                            **{k: round(float(v), 4) for k, v in metriques(pred).items()}}])])
    par_cond = pd.DataFrame(par_cond)
    resume.to_csv(DOSSIER_RESULTATS / "etape7_resume.csv", index=False)
    par_cond.to_csv(DOSSIER_RESULTATS / "etape7_par_conducteur.csv", index=False)
    base = resume[(resume.variante == "base") & resume.jeu.isin(["val", "test"])]
    if len(base):
        graphique_comparaison(base, DOSSIER_RESULTATS / "etape7_comparaison.png")
    if len(par_cond):
        graphique_par_conducteur(par_cond, DOSSIER_RESULTATS / "etape7_par_conducteur.png")
    ablation = resume[(resume.modele == "efficientnet_b0") & resume.jeu.isin(["val", "test"])]
    if ablation.variante.nunique() > 1:
        graphique_comparaison(ablation, DOSSIER_RESULTATS / "etape5_ablation.png", index="variante",
                              titre="EfficientNet-B0 : F1 macro selon le prétraitement (techniques du cours)")

    print("\nRésumé (validation et test = conducteurs jamais vus pendant l'entraînement)")
    print(resume.drop(columns="dossier").to_string(index=False))
    if len(par_cond):
        print("\nPar conducteur de test (F1 macro)")
        print(par_cond.pivot(index="subject", columns="modele", values="f1_macro").round(3).to_string())
    print(f"\nMeilleur sur la validation : {meilleur.dossier} (F1 macro {meilleur.f1_macro:.3f})")
    print(f"Résultats écrits dans : {DOSSIER_RESULTATS}")
    print("Étapes suivantes : python src/gradcam.py   puis   python src/simuler_alertes.py")


if __name__ == "__main__":       # obligatoire sous Windows (lecture des images en parallèle)
    main()
