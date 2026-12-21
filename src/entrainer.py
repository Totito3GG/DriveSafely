"""
DriveSafely – Étape 6 : entraînement des modèles candidats.

Stratégie (partie B de l'étape 5) :
  - modèles pré-entraînés : temps 1 « gel » (seule la nouvelle tête apprend),
    puis temps 2 « fine-tuning » (tout le réseau, pas d'apprentissage 10 fois plus petit) ;
  - petit CNN : un seul temps, appris à partir de zéro (témoin).
À chaque époque, on mesure le F1 macro sur la VALIDATION (4 conducteurs jamais vus) et on garde
la meilleure époque. Le jeu de TEST n'est jamais utilisé ici.

Utilisation (depuis le dossier du projet, .venv activé) :
    python src/entrainer.py --modele tous                    # les 4 candidats, l'un après l'autre
    python src/entrainer.py --modele efficientnet_b0         # un seul modèle
    python src/entrainer.py --modele petit_cnn --limite 20   # essai rapide (20 images par classe)

Résultat, pour chaque modèle : models/<modele>/
    modele.pt            poids de la meilleure époque
    historique.csv       pertes, accuracy et F1 macro à chaque époque
    infos.json           réglages, meilleure époque, durée
    pretraitement.json + split.json   copies de la recette (le modèle et sa recette voyagent ensemble)
"""
import argparse
import json
import shutil
import time
from pathlib import Path

import numpy as np
import pandas as pd
import torch
from sklearn.metrics import f1_score
from torch import nn
from torch.utils.data import DataLoader

from jeu_de_donnees import ImagesConducteurs, lire_jeu
from modeles import CANDIDATS, compter_parametres, creer_modele, degeler_tout, geler_corps
from pretraitement import VARIANTES

RACINE = Path(__file__).resolve().parent.parent
DOSSIER_MODELES = RACINE / "models"
ORDRE = ["efficientnet_b0", "mobilenet_v3_large", "resnet50", "petit_cnn"]   # le plus utile d'abord


def une_epoque(modele, chargeur, critere, appareil, optimiseur=None, scaler=None):
    """Un passage complet sur un jeu. Avec `optimiseur` : apprentissage. Sans : simple mesure."""
    apprend = optimiseur is not None
    modele.train(apprend)
    perte_totale, vraies, predites = 0.0, [], []
    with torch.set_grad_enabled(apprend):
        for x, y in chargeur:
            x, y = x.to(appareil, non_blocking=True), y.to(appareil, non_blocking=True)
            with torch.autocast(device_type=appareil, dtype=torch.float16, enabled=scaler is not None):
                sorties = modele(x)
                perte = critere(sorties, y)
            if apprend:
                optimiseur.zero_grad(set_to_none=True)
                if scaler is not None:                      # précision mixte (GPU) : plus rapide
                    scaler.scale(perte).backward()
                    scaler.step(optimiseur)
                    scaler.update()
                else:
                    perte.backward()
                    optimiseur.step()
            perte_totale += perte.item() * len(y)
            vraies.append(y.cpu().numpy())
            predites.append(sorties.argmax(1).cpu().numpy())
    vraies, predites = np.concatenate(vraies), np.concatenate(predites)
    return {"perte": perte_totale / len(vraies),
            "accuracy": float((vraies == predites).mean()),
            "f1_macro": float(f1_score(vraies, predites, average="macro"))}


def nom_dossier(nom, variante):
    """models/<modèle> pour la recette de base, models/<modèle>__<variante> pour l'étude d'ablation."""
    return nom if variante == "base" else f"{nom}__{variante}"


def entrainer_un_modele(nom, args, appareil, variante="base"):
    dossier = DOSSIER_MODELES / nom_dossier(nom, variante)
    dossier.mkdir(parents=True, exist_ok=True)
    torch.manual_seed(args.graine)

    train = ImagesConducteurs(lire_jeu("train", args.limite, args.graine), entrainement=True, variante=variante)
    val = ImagesConducteurs(lire_jeu("val", args.limite, args.graine), entrainement=False, variante=variante)
    options = dict(num_workers=args.workers, pin_memory=appareil == "cuda",
                   persistent_workers=args.workers > 0)
    charg_train = DataLoader(train, batch_size=args.batch, shuffle=True, drop_last=True, **options)
    charg_val = DataLoader(val, batch_size=args.batch * 2, shuffle=False, **options)

    modele = creer_modele(nom, pre_entraine=not args.sans_poids).to(appareil)
    critere = nn.CrossEntropyLoss(label_smoothing=0.1)     # évite les certitudes excessives
    scaler = torch.amp.GradScaler("cuda") if appareil == "cuda" else None

    # Les temps d'entraînement : (nom, nombre d'époques, pas d'apprentissage, gel du corps ?)
    if nom == "petit_cnn":
        temps = [("à partir de zéro", args.epoques_petit, args.lr_petit, False)]
    else:
        temps = [("gel", args.epoques_gel, args.lr_tete, True),
                 ("fine-tuning", args.epoques_fine, args.lr_fine, False)]

    print(f"\n=== {nom} ({CANDIDATS[nom]}), variante « {variante} » – {len(train)} images d'entraînement, "
          f"{len(val)} de validation, appareil : {appareil}")
    historique, meilleur_f1, meilleure_epoque, debut, numero = [], -1.0, 0, time.time(), 0
    for nom_temps, nb_epoques, lr, gel in temps:
        if nb_epoques <= 0:
            continue
        geler_corps(modele) if gel else degeler_tout(modele)
        _, entrainables = compter_parametres(modele)
        params = [p for p in modele.parameters() if p.requires_grad]
        optimiseur = torch.optim.AdamW(params, lr=lr, weight_decay=1e-4)
        planning = torch.optim.lr_scheduler.CosineAnnealingLR(optimiseur, T_max=nb_epoques)
        print(f"--- Temps « {nom_temps} » : {nb_epoques} époques, pas {lr:g}, "
              f"{entrainables:,} poids qui apprennent".replace(",", " "))
        for _ in range(nb_epoques):
            numero += 1
            t0 = time.time()
            m_train = une_epoque(modele, charg_train, critere, appareil, optimiseur, scaler)
            m_val = une_epoque(modele, charg_val, critere, appareil)
            planning.step()
            ligne = {"epoque": numero, "temps": nom_temps, "lr": lr,
                     **{f"train_{k}": round(v, 4) for k, v in m_train.items()},
                     **{f"val_{k}": round(v, 4) for k, v in m_val.items()},
                     "duree_s": round(time.time() - t0, 1)}
            historique.append(ligne)
            pd.DataFrame(historique).to_csv(dossier / "historique.csv", index=False)
            meilleur = m_val["f1_macro"] > meilleur_f1
            if meilleur:
                meilleur_f1, meilleure_epoque = m_val["f1_macro"], numero
                torch.save(modele.state_dict(), dossier / "modele.pt")
            print(f"époque {numero:>2} | train : perte {m_train['perte']:.3f}, acc {m_train['accuracy']:.3f}"
                  f" | val : perte {m_val['perte']:.3f}, acc {m_val['accuracy']:.3f}, "
                  f"F1 macro {m_val['f1_macro']:.3f}{'  ← meilleure' if meilleur else ''}"
                  f" | {ligne['duree_s']:.0f} s")

    recette = json.loads((RACINE / "config" / "pretraitement.json").read_text(encoding="utf-8"))
    recette["variante"] = variante                 # la recette exacte voyage avec le modèle
    (dossier / "pretraitement.json").write_text(json.dumps(recette, indent=2, ensure_ascii=False), encoding="utf-8")
    shutil.copy(RACINE / "config" / "split.json", dossier / "split.json")
    infos = {"modele": nom, "variante": variante, "dossier": dossier.name, "role": CANDIDATS[nom],
             "meilleure_epoque": meilleure_epoque,
             "val_f1_macro": round(meilleur_f1, 4), "duree_min": round((time.time() - debut) / 60, 1),
             "appareil": appareil,
             "gpu": torch.cuda.get_device_name(0) if appareil == "cuda" else None,
             "reglages": {k: v for k, v in vars(args).items() if k != "modele"}}
    (dossier / "infos.json").write_text(json.dumps(infos, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"=> {nom} : meilleure époque {meilleure_epoque}, F1 macro validation {meilleur_f1:.3f}, "
          f"{infos['duree_min']} min. Sauvegardé dans {dossier}")
    return infos


def main():
    p = argparse.ArgumentParser(description="Entraîne un ou plusieurs modèles candidats.")
    p.add_argument("--modele", default="tous", choices=["tous", *CANDIDATS])
    p.add_argument("--epoques-gel", type=int, default=2, help="temps 1 : tête seule (défaut 2)")
    p.add_argument("--epoques-fine", type=int, default=6, help="temps 2 : tout le réseau (défaut 6)")
    p.add_argument("--epoques-petit", type=int, default=12, help="petit CNN à partir de zéro (défaut 12)")
    p.add_argument("--lr-tete", type=float, default=1e-3)
    p.add_argument("--lr-fine", type=float, default=1e-4)
    p.add_argument("--lr-petit", type=float, default=1e-3)
    p.add_argument("--batch", type=int, default=32)
    p.add_argument("--workers", type=int, default=4, help="processus de lecture des images (0 si erreur)")
    p.add_argument("--limite", type=int, default=None, help="images par classe (essai rapide)")
    p.add_argument("--graine", type=int, default=42)
    p.add_argument("--sans-poids", action="store_true", help="sans poids ImageNet (test du code uniquement)")
    p.add_argument("--variante", default="base",
                   help=f"prétraitement : {', '.join(VARIANTES)} ; « ablation » = toutes sur efficientnet_b0")
    args = p.parse_args()

    appareil = "cuda" if torch.cuda.is_available() else "cpu"
    if appareil == "cpu":
        print("ATTENTION : aucun GPU visible par PyTorch, l'entraînement sera très lent. "
              "Installer torch avec CUDA (voir requirements.txt).")
    if args.variante == "ablation":
        # Étude d'ablation : chaque variante du cours sur EfficientNet-B0, comparée sur la validation
        travaux = [("efficientnet_b0", v) for v in VARIANTES if v != "base"]
    else:
        noms = ORDRE if args.modele == "tous" else [args.modele]
        travaux = [(nom, args.variante) for nom in noms]
    resume = [entrainer_un_modele(nom, args, appareil, variante) for nom, variante in travaux]

    print("\nRésumé (F1 macro sur la validation, 4 conducteurs jamais vus)")
    print("-" * 60)
    for r in resume:
        print(f"{r['dossier']:<36} {r['val_f1_macro']:.3f}   (époque {r['meilleure_epoque']}, {r['duree_min']} min)")
    print("\nÉtape suivante : python src/evaluer.py")


if __name__ == "__main__":       # obligatoire sous Windows avec num_workers > 0
    main()
