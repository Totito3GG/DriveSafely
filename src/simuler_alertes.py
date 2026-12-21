"""
DriveSafely – Étape 8 : évaluer la logique d'alerte sur des séquences simulées.

State Farm ne contient que des images isolées (pas de vidéo). On fabrique donc des trajets :
  - des segments de conduite sûre de 10 à 60 s, entrecoupés d'épisodes de distraction de 2 à 10 s
    (classe c1 ... c9 tirée au hasard), à 10 images/s, pendant 3 minutes ;
  - chaque image du trajet reprend les VRAIES probabilités prédites par le modèle (étape 7) pour
    une image du même conducteur et de la même classe ; chaque image est gardée 0,5 s
    (5 images d'affilée), car dans une vraie vidéo les images voisines se ressemblent.

Les réglages sont choisis sur les trajets des conducteurs de VALIDATION,
puis évalués une seule fois sur ceux des conducteurs de TEST.

Mesures (par variante) :
  - épisodes détectés (%) et délai de réponse (s) ;
  - fausses alarmes par heure de conduite sûre ;
  - origine de chaque erreur : CLASSIFICATION (le modèle se trompait sur les images)
    ou DÉCISION (le modèle avait raison, la logique a mal décidé).

Utilisation : python src/simuler_alertes.py [--modele efficientnet_b0]
Sorties : resultats/etape8_*.csv et .png, et config/alerte.json (réglages retenus pour l'application).
"""
import argparse
import itertools
from pathlib import Path

import numpy as np
import pandas as pd

from alerte import CLASSES, AlerteImageParImage, AlerteMorphologie, LogiqueAlerte, ReglagesAlerte, seuil_otsu

RACINE = Path(__file__).resolve().parent.parent
DOSSIER_RESULTATS = RACINE / "resultats"
DOSSIER_PREDICTIONS = DOSSIER_RESULTATS / "predictions"
IPS = 10                     # images par seconde
DUREE_TRAJET_S = 180
MAINTIEN = 5                 # une image gardée 5 images d'affilée (0,5 s)
TOLERANCE_S = 1.0            # une alerte jusqu'à 1 s après la fin d'un épisode compte pour l'épisode
BLEU, ORANGE, VERT, GRIS = "#257de0", "#f47230", "#00b894", "#666666"


# ---------------------------------------------------------------------------
# 1. Fabriquer les trajets simulés
# ---------------------------------------------------------------------------
def fabriquer_trajets(pred, nb_par_conducteur, graine):
    """Liste de trajets : (probas [n x 10], vérité [n] en 0/1, épisodes [(début, fin, classe)], conducteur)."""
    rng = np.random.default_rng(graine)
    colonnes = [f"P_{c}" for c in CLASSES]
    trajets = []
    for sujet, g in pred.groupby("subject"):
        reserve = {c: g.loc[g.classname == c, colonnes].to_numpy() for c in CLASSES}
        for _ in range(nb_par_conducteur):
            classes_images, episodes, t = [], [], 0
            n_total = DUREE_TRAJET_S * IPS
            while t < n_total:
                n_sur = int(rng.uniform(10, 60) * IPS)
                classes_images += ["c0"] * n_sur
                t += n_sur
                if t >= n_total:
                    break
                c = CLASSES[rng.integers(1, 10)]
                n_dis = int(rng.uniform(2, 10) * IPS)
                episodes.append((t, min(t + n_dis, n_total), c))
                classes_images += [c] * n_dis
                t += n_dis
            classes_images = classes_images[:n_total]
            probas = np.empty((n_total, len(CLASSES)))
            for debut in range(0, n_total, MAINTIEN):            # une vraie image tenue 0,5 s
                c = classes_images[debut]
                lignes = reserve[c] if len(reserve[c]) else reserve["c0"]
                probas[debut:debut + MAINTIEN] = lignes[rng.integers(len(lignes))]
            verite = np.array([c != "c0" for c in classes_images], dtype=int)
            trajets.append((probas, verite, episodes, sujet))
    return trajets


# ---------------------------------------------------------------------------
# 2. Faire tourner une logique d'alerte et mesurer
# ---------------------------------------------------------------------------
def evaluer_logique(fabrique, trajets):
    detectes, delais, fausses, erreurs = 0, [], 0, []
    n_episodes, images_sures = 0, 0
    for probas, verite, episodes, sujet in trajets:
        logique = fabrique()
        alertes = [i for i, ligne in enumerate(probas) if logique.mettre_a_jour(ligne)["alerte"]]
        predit_distrait = (1 - probas[:, 0]) >= 0.5
        images_sures += int((verite == 0).sum())
        tolerance = int(TOLERANCE_S * IPS)
        alertes_utilisees = set()
        for debut, fin, classe in episodes:
            n_episodes += 1
            dans = [a for a in alertes if debut <= a < fin + tolerance]
            if dans:
                detectes += 1
                delais.append((dans[0] - debut) / IPS)
                alertes_utilisees.update(dans)
            else:
                modele_avait_raison = predit_distrait[debut:fin].mean() >= 0.5
                erreurs.append({"type": "épisode manqué", "classe": classe, "conducteur": sujet,
                                "origine": "décision" if modele_avait_raison else "classification"})
        for a in alertes:
            if a not in alertes_utilisees:
                fausses += 1
                fenetre = predit_distrait[max(0, a - IPS):a + 1]          # la seconde précédente
                erreurs.append({"type": "fausse alarme", "classe": "c0", "conducteur": sujet,
                                "origine": "classification" if fenetre.mean() >= 0.5 else "décision"})
    heures_sures = images_sures / IPS / 3600
    return {"episodes": n_episodes,
            "detection_pct": round(100 * detectes / max(n_episodes, 1), 1),
            "delai_median_s": round(float(np.median(delais)), 2) if delais else None,
            "delai_p90_s": round(float(np.percentile(delais, 90)), 2) if delais else None,
            "fausses_alarmes": fausses,
            "fausses_alarmes_par_heure": round(fausses / heures_sures, 1)}, erreurs


# ---------------------------------------------------------------------------
# 3. Graphiques
# ---------------------------------------------------------------------------
def graphique_exemple(trajet, reglages, sortie):
    import matplotlib.pyplot as plt
    probas, verite, episodes, sujet = trajet
    logique, naive = LogiqueAlerte(reglages), AlerteImageParImage()
    etats = [logique.mettre_a_jour(l) for l in probas]
    alertes_naives = [i for i, l in enumerate(probas) if naive.mettre_a_jour(l)["alerte"]]
    t = np.arange(len(probas)) / IPS
    fig, ax = plt.subplots(figsize=(12, 4.2))
    for debut, fin, c in episodes:
        ax.axvspan(debut / IPS, fin / IPS, color="#fde3d6", zorder=0)
        ax.text((debut + fin) / 2 / IPS, 1.07, c, ha="center", fontsize=8, color=GRIS)
    ax.plot(t, [e["p"] for e in etats], color="#b6d5f8", lw=0.8, label="p image par image")
    ax.plot(t, [e["p_lisse"] for e in etats], color=BLEU, lw=2, label="p lissé")
    ax.axhline(reglages.seuil_haut, color=GRIS, ls="--", lw=1)
    ax.axhline(reglages.seuil_bas, color=GRIS, ls=":", lw=1)
    ax.text(t[-1], reglages.seuil_haut, " seuil haut", va="center", fontsize=8, color=GRIS)
    ax.text(t[-1], reglages.seuil_bas, " seuil bas", va="center", fontsize=8, color=GRIS)
    ax.scatter([i / IPS for i in alertes_naives], [-0.08] * len(alertes_naives), marker="|", s=120,
               color=GRIS, label=f"alertes image par image ({len(alertes_naives)})")
    alertes = [i / IPS for i, e in enumerate(etats) if e["alerte"]]
    ax.scatter(alertes, [1.0] * len(alertes), marker="v", s=90, color=ORANGE, zorder=5,
               label=f"alertes DriveSafely ({len(alertes)})")
    ax.set_ylim(-0.15, 1.15)
    ax.set_xlabel("Temps (s)")
    ax.set_ylabel("Probabilité de distraction")
    ax.set_title(f"Trajet simulé (conducteur de test {sujet}) – zones orangées = vraies distractions",
                 loc="left", fontsize=11)
    ax.legend(loc="upper left", bbox_to_anchor=(0, -0.18), ncol=4, frameon=False, fontsize=9)
    for cote in ("top", "right"):
        ax.spines[cote].set_visible(False)
    plt.tight_layout()
    plt.savefig(sortie, dpi=120)
    plt.close(fig)


def graphique_compromis(grille, choisi, sortie):
    import matplotlib.pyplot as plt
    fig, ax = plt.subplots(figsize=(8, 4.6))
    ax.scatter(grille.fausses_alarmes_par_heure, grille.detection_pct, s=40, color="#9dc8f7",
               label="réglages testés (validation)")
    ax.scatter([choisi.fausses_alarmes_par_heure], [choisi.detection_pct], s=110, color=ORANGE,
               zorder=5, label="réglage retenu")
    ax.set_xlabel("Fausses alarmes par heure (plus bas = mieux)")
    ax.set_ylabel("Épisodes détectés (%)")
    ax.set_title("Compromis détection / fausses alarmes", loc="left", fontsize=11)
    ax.legend(frameon=False, fontsize=9)
    ax.grid(color="#e5e5e5", lw=0.8)
    ax.set_axisbelow(True)
    for cote in ("top", "right"):
        ax.spines[cote].set_visible(False)
    plt.tight_layout()
    plt.savefig(sortie, dpi=120)
    plt.close(fig)


def graphique_variantes(comparaison, sortie):
    import matplotlib.pyplot as plt
    fig, (a1, a2) = plt.subplots(1, 2, figsize=(12, 3.6))
    y = np.arange(len(comparaison))
    a1.barh(y, comparaison.fausses_alarmes_par_heure, color=BLEU, height=0.55)
    a2.barh(y, comparaison.detection_pct, color=ORANGE, height=0.55)
    for ax, col, fmt, titre in [(a1, "fausses_alarmes_par_heure", "{:.0f} / h", "Fausses alarmes par heure"),
                                (a2, "detection_pct", "{:.0f} %", "Épisodes détectés")]:
        for i, v in enumerate(comparaison[col]):
            ax.text(v, i, "  " + fmt.format(v), va="center", fontsize=9)
        ax.set_yticks(y, comparaison.variante)
        ax.set_ylim(len(y) - 0.5, -0.5)
        ax.set_xlim(0, max(comparaison[col].max(), 1) * 1.3)
        ax.set_title(titre + " (test)", loc="left", fontsize=11)
        ax.grid(axis="x", color="#e5e5e5", lw=0.8)
        ax.set_axisbelow(True)
        for cote in ("top", "right"):
            ax.spines[cote].set_visible(False)
    plt.tight_layout()
    plt.savefig(sortie, dpi=120)
    plt.close(fig)


# ---------------------------------------------------------------------------
def choisir_modele(nom):
    if nom:
        return nom
    resume = DOSSIER_RESULTATS / "etape7_resume.csv"
    if resume.exists():
        r = pd.read_csv(resume)
        cle = "dossier" if "dossier" in r.columns else "modele"
        return r[r.jeu == "val"].sort_values("f1_macro", ascending=False)[cle].iloc[0]  # choix sur la validation
    return "efficientnet_b0"


def main():
    import matplotlib
    matplotlib.use("Agg")
    p = argparse.ArgumentParser(description="Évalue la logique d'alerte sur des trajets simulés.")
    p.add_argument("--modele", default=None, help="défaut : meilleur F1 macro de validation (étape 7)")
    p.add_argument("--trajets", type=int, default=20, help="trajets de 3 min par conducteur (défaut 20)")
    p.add_argument("--fausses-alarmes-max", type=float, default=2.0,
                   help="fausses alarmes par heure tolérées pour choisir les réglages (défaut 2)")
    args = p.parse_args()

    modele = choisir_modele(args.modele)
    pred_val = pd.read_csv(DOSSIER_PREDICTIONS / f"{modele}_val.csv")
    pred_test = pd.read_csv(DOSSIER_PREDICTIONS / f"{modele}_test.csv")
    trajets_val = fabriquer_trajets(pred_val, args.trajets, graine=1)
    trajets_test = fabriquer_trajets(pred_test, args.trajets, graine=2)
    print(f"Modèle : {modele} | {len(trajets_val)} trajets de validation, {len(trajets_test)} de test "
          f"({DUREE_TRAJET_S} s chacun, {IPS} images/s)")

    # Choix des réglages sur la VALIDATION
    grille = []
    for alpha, haut, bas in itertools.product([0.2, 0.3, 0.5], [0.6, 0.7, 0.8], [0.3, 0.4, 0.5]):
        if bas >= haut:
            continue
        r = ReglagesAlerte(alpha=alpha, seuil_haut=haut, seuil_bas=bas)
        m, _ = evaluer_logique(lambda r=r: LogiqueAlerte(r), trajets_val)
        grille.append({"alpha": alpha, "seuil_haut": haut, "seuil_bas": bas, **m})
    grille = pd.DataFrame(grille)
    admissibles = grille[grille.fausses_alarmes_par_heure <= args.fausses_alarmes_max]
    if len(admissibles):
        choisi = admissibles.sort_values(["detection_pct", "delai_median_s"], ascending=[False, True]).iloc[0]
    else:
        choisi = grille.sort_values(["fausses_alarmes_par_heure", "detection_pct"], ascending=[True, False]).iloc[0]
    reglages = ReglagesAlerte(alpha=float(choisi.alpha), seuil_haut=float(choisi.seuil_haut),
                              seuil_bas=float(choisi.seuil_bas))
    reglages.sauvegarder()
    print(f"Réglages retenus (validation) : alpha {reglages.alpha}, seuil haut {reglages.seuil_haut}, "
          f"seuil bas {reglages.seuil_bas} -> config/alerte.json")

    # Seuil d'Otsu (ch. 4) calculé sur les probabilités de distraction de la VALIDATION
    t_otsu = seuil_otsu(1 - pred_val["P_c0"].to_numpy())
    print(f"Seuil d'Otsu sur la validation : {t_otsu:.3f}")

    # Évaluation unique sur le TEST : 5 variantes
    variantes = {
        "Image par image (seuil 0,5)": lambda: AlerteImageParImage(0.5, alpha=1.0),
        "Lissage seul (seuil 0,5)": lambda: AlerteImageParImage(0.5, alpha=reglages.alpha),
        f"Lissage + seuil d'Otsu ({t_otsu:.2f})": lambda: AlerteImageParImage(t_otsu, alpha=reglages.alpha),
        "Morphologie 1D (ouverture 1 s + fermeture 0,5 s)": lambda: AlerteMorphologie(0.5, 10, 5),
        "DriveSafely (lissage + hystérésis + durée + repos)": lambda: LogiqueAlerte(reglages),
    }
    lignes, erreurs_finales = [], []
    for nom, fabrique in variantes.items():
        m, err = evaluer_logique(fabrique, trajets_test)
        lignes.append({"variante": nom, **m})
        if nom.startswith("DriveSafely"):
            erreurs_finales = err
    comparaison = pd.DataFrame(lignes)

    DOSSIER_RESULTATS.mkdir(exist_ok=True)
    grille.to_csv(DOSSIER_RESULTATS / "etape8_grille_validation.csv", index=False)
    comparaison.to_csv(DOSSIER_RESULTATS / "etape8_comparaison_test.csv", index=False)
    erreurs = pd.DataFrame(erreurs_finales, columns=["type", "classe", "conducteur", "origine"])
    erreurs.to_csv(DOSSIER_RESULTATS / "etape8_erreurs_test.csv", index=False)
    graphique_variantes(comparaison, DOSSIER_RESULTATS / "etape8_variantes.png")
    graphique_compromis(grille, choisi, DOSSIER_RESULTATS / "etape8_compromis.png")
    graphique_exemple(trajets_test[0], reglages, DOSSIER_RESULTATS / "etape8_exemple_trajet.png")

    print("\nComparaison sur les trajets de TEST")
    print(comparaison.to_string(index=False))
    if len(erreurs):
        print("\nOrigine des erreurs de DriveSafely (test)")
        print(pd.crosstab(erreurs.type, erreurs.origine, margins=True, margins_name="total").to_string())
    print(f"\nRésultats écrits dans : {DOSSIER_RESULTATS}")


if __name__ == "__main__":
    main()
