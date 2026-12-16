# DriveSafely

**Détection de la distraction du conducteur et système d'alerte**

Projet de Vision par ordinateur et de Développement d'applications intelligentes – Sujet 10.

---

## Le problème

La distraction au volant est une cause majeure d'accidents. Un système de détection n'est utile
que s'il alerte **au bon moment**, sans fausses alarmes répétées qui pousseraient le conducteur
à le désactiver.

VigiDrive ne se limite donc pas à reconnaître ce que fait le conducteur : il transforme cette
reconnaissance en une **décision d'alerte fiable**.

## Ce que fait DriveSafely

1. **Reconnaître le comportement** du conducteur à partir d'une image de caméra embarquée
   (10 comportements : conduite sûre et 9 distractions).
2. **Généraliser à de nouveaux conducteurs**, jamais vus pendant l'entraînement.
3. **Décider quand alerter**, en suivant les prédictions dans le temps pour limiter les fausses
   alarmes et réagir rapidement.

## Les 10 comportements

| Code | Comportement |
|---|---|
| c0 | Conduite sûre |
| c1 | Écrire un SMS, main droite |
| c2 | Téléphoner, main droite |
| c3 | Écrire un SMS, main gauche |
| c4 | Téléphoner, main gauche |
| c5 | Régler la radio |
| c6 | Boire |
| c7 | Attraper un objet à l'arrière |
| c8 | Se coiffer / se maquiller |
| c9 | Parler au passager |

## Données

- **Base :** [State Farm Distracted Driver Detection](https://www.kaggle.com/competitions/state-farm-distracted-driver-detection) (Kaggle)
- 22 424 images étiquetées, 10 classes, 26 conducteurs, caméra latérale fixe.
- **Licence :** usage académique uniquement, pas de redistribution. Les images ne sont donc
  **pas incluses** dans ce dépôt.

### Obtenir les données

1. Se connecter à Kaggle et accepter les règles de la compétition.
2. Télécharger les données :
   ```bash
   kaggle competitions download -c state-farm-distracted-driver-detection
   ```
3. Ou travailler directement dans un notebook Kaggle attaché à la compétition
   (les images y sont déjà disponibles).

## Installation (Windows, invite de commandes)

Garder le projet **hors de OneDrive** (des milliers d'images à synchroniser), par exemple
dans `C:\Projets` :

```bat
mkdir C:\Projets
cd /d C:\Projets
git clone https://github.com/Totito3GG/VigiDrive.git
cd VigiDrive
python -m venv .venv
.venv\Scripts\activate
```

Installer **PyTorch avec le GPU** avec la commande donnée sur
<https://pytorch.org/get-started/locally/> (Windows, Pip, CUDA), puis le reste :

```bat
pip install -r requirements.txt
```

Placer l'archive Kaggle dans `data\`, puis extraire seulement l'entraînement
(les 79 726 images de test n'ont pas d'étiquettes) et lancer l'étape 4 :

```bat
tar -xf data\state-farm-distracted-driver-detection.zip -C data imgs/train driver_imgs_list.csv
python src/verifier_images.py
python src/split_par_conducteur.py
python src/redimensionner_images.py
```

Résultats attendus : 22 424 images utilisables, puis 15 682 / 3 355 / 3 387 images
(entraînement / validation / test).

## Approche

- **Évaluation sur des conducteurs non vus :** les données sont découpées par conducteur
  (et non par image), pour mesurer la vraie capacité du modèle à généraliser.
- **Classification d'images** par réseaux de neurones convolutifs (CNN).
- **Logique d'alerte temporelle :** lissage des prédictions et seuils de déclenchement,
  évaluée en taux de fausses alarmes et délai de réponse.

## Technologies

Python · PyTorch · OpenCV · pandas · scikit-learn · Matplotlib / Seaborn · Kaggle

## Équipe

Projet réalisé en binôme :

- Yassir
- Mustapha Hamdaoui Alaoui

## Suivi du projet

L'état d'avancement détaillé et les décisions prises sont dans
[`PROJECT_CONTEXT.md`](PROJECT_CONTEXT.md).
