# DriveSafely – Contexte du projet (à lire en premier)

Ce fichier résume tout ce qui a été décidé jusqu'ici. Il sert à synchroniser le binôme
(et son assistant IA) sur l'état exact du projet.

**Dernière mise à jour : 16 décembre 2026 – étape 5 en cours (code des modèles prêt, mesures à lancer)**

---

## 1. Le projet

- **Nom de l'application :** DriveSafely
- **Module :** Vision par ordinateur + Développement d'applications intelligentes
- **Sujet 10 :** Détection de la distraction du conducteur et conception d'un système d'alerte
- **Les 3 volets du sujet :**
  1. Choisir et justifier une architecture de classification adaptée au dataset.
  2. Analyser la généralisation à des conducteurs **non vus** pendant l'entraînement.
  3. Concevoir une logique de décision (quand déclencher l'alerte) et l'évaluer :
     taux de fausses alarmes, délai de réponse, scénarios d'échec. Distinguer les erreurs
     de classification des erreurs de la logique de décision.
- **« Détection »** = détection d'un événement (une distraction a-t-elle eu lieu dans une
  séquence ?), **pas** de détection d'objets (pas de boîtes englobantes).
- **Prétraitement :** recommandé. **XAI :** pas requis.
- Le cahier des charges « Développement d'applications intelligentes » définit 12 étapes
  (voir section 5). Un cahier des charges séparé pour la partie Vision par ordinateur
  sera fourni plus tard.

## 2. Les données

- **Base :** State Farm Distracted Driver Detection (Kaggle, 2016)
  https://www.kaggle.com/competitions/state-farm-distracted-driver-detection
- **Licence :** usage académique, non commercial, pas de redistribution.
  → Les images et `driver_imgs_list.csv` ne sont **pas** dans ce dépôt (voir `.gitignore`).
  Les télécharger depuis Kaggle, ou travailler dans un notebook Kaggle attaché à la compétition.
- 22 424 images étiquetées (640 × 480), 10 classes, 26 conducteurs.
  Les 79 726 images de test Kaggle n'ont pas d'étiquettes → inutilisables pour l'évaluation.
- Colonnes : `subject` (conducteur, p002 à p081), `classname` (c0 à c9), `img` (fichier).

| Code | Comportement | Groupe pour l'alerte |
|---|---|---|
| c0 | Conduite sûre | Sûr |
| c1 | SMS main droite | Distrait |
| c2 | Téléphone main droite | Distrait |
| c3 | SMS main gauche | Distrait |
| c4 | Téléphone main gauche | Distrait |
| c5 | Radio | Distrait |
| c6 | Boire | Distrait |
| c7 | Objet à l'arrière | Distrait |
| c8 | Coiffure / maquillage | Distrait |
| c9 | Parler au passager | Distrait |

- Seconde base (bonus généralisation, plus tard) : AUC Distracted Driver,
  licence à demander aux auteurs : https://heshameraqi.github.io/distraction_detection

## 3. Résultats de l'analyse descriptive (étiquettes)

1. **Qualité :** 0 valeur manquante, 0 doublon.
2. **Classes :** équilibrées (≈ 10 % chacune, max/min = 1,30, CV = 7,8 %).
3. **Conducteurs :** déséquilibrés (346 à 1 237 images, CV = 24,8 %). **p072** = seule valeur aberrante.
4. **Conducteur × classe :** aucune case vide. 4 conducteurs à part : p072 (2 images c7, 6 c5), p051, p050, p014.
5. **χ² d'indépendance :** χ² = 420,2 (225 ddl), p < 0,001, mais **V de Cramér = 0,046** → lien négligeable.
6. **Binaire sûr / distrait :** 2 489 contre 19 935 → **1 pour 8**. Un modèle qui répond toujours
   « distrait » aurait 88,9 % d'accuracy → on évalue l'alerte avec le **F1**, pas l'accuracy seule.
7. **Découpage :** voir section 4.

Statistiques sur les images (taille, luminosité, quasi-doublons) : code prêt dans le notebook
`VigiDrive_analyse_descriptive.ipynb` (étapes 8 à 11), **pas encore exécuté** (nécessite les images, sur Kaggle).

## 4. Décisions prises

- **Découpage par conducteur** (on découpe les conducteurs, pas les images) : chaque conducteur,
  avec toutes ses images, est dans un seul jeu. Raison : les images d'un même conducteur sont des
  frames de vidéo presque identiques ; un découpage aléatoire gonflerait le score.

| Jeu | Conducteurs | Images |
|---|---|---|
| Entraînement | p012, p014, p016, p022, p024, p026, p039, p042, p045, p047, p049, p050, p051, p052, p056, p066, p072, p075 | 15 682 (70 %) |
| Validation | p015, p035, p061, p081 | 3 355 (15 %) |
| Test | p002, p021, p041, p064 | 3 387 (15 %) |

  La part de chaque classe reste à moins de 0,8 point de la répartition globale dans chaque jeu.
  En complément : validation croisée groupée par conducteur (GroupKFold, 5 plis).
- **p072 en entraînement uniquement :** trop peu d'images en c5 et c7 pour servir au test,
  mais utile pour la diversité (≈ 2 % du jeu d'entraînement).
- **Métriques :** multi-classe → accuracy + F1 macro ; binaire / alerte → F1, accuracy équilibrée,
  courbe précision-rappel ; résultats aussi **par conducteur** de test. Seuils choisis sur la validation, jamais sur le test.
- **Logique d'alerte (conçue, pas encore codée) :** probabilité de distraction p = 1 − P(c0),
  lissage par moyenne exponentielle, seuil de déclenchement + durée minimale selon la gravité,
  hystérésis (seuil de retour au calme), délai de repos entre deux alertes.
  State Farm n'ayant pas d'ordre temporel, l'alerte sera évaluée sur des **séquences simulées**
  (segments sûrs de 10–60 s, épisodes de distraction de 2–10 s, 10 images/s, conducteurs de test).
- **Gravité proposée :** élevée = c1, c2, c3, c4, c7, c8 ; moyenne = c5, c6 ; faible = c9.

## 5. Où on en est (cahier des charges, 12 étapes)

| Étape | État |
|---|---|
| 1. Comprendre la problématique | ✅ |
| 2. Objectifs de l'application | ✅ |
| 3. Identifier et décrire la base | ✅ |
| 4. Préparer et nettoyer les données | ✅ Terminée (6 parties, voir ci-dessous) |
| **5. Choix des méthodes d'IA** | 🟡 **En cours** : candidats expliqués et codés, mesures à lancer, choix à faire (partie D) |
| 6. Développement et entraînement | ⏳ |
| 7. Évaluation | ⏳ |
| 8. Modèle → fonctionnalité (logique d'alerte) | ⏳ (conçue sur papier) |
| 9. Interface utilisateur | ⏳ |
| 10. API | ⏳ |
| 11. Sécurité | ⏳ |
| 12. Déploiement | ⏳ |

Analyse de besoin A–H : ✅ faite (rapport d'état d'avancement).

### Étape 4 – prétraitement (terminée, exécutée sur le PC local)

| Partie | Fichier | Résultat |
|---|---|---|
| 1. Vérifier les images | `src/verifier_images.py` | 22 424 / 22 424 utilisables, 0 problème, toutes en 640 × 480 couleur |
| 2. Découpage par conducteur | `config/split.json` + `src/split_par_conducteur.py` | `data/splits/train.csv`, `val.csv`, `test.csv` (15 682 / 3 355 / 3 387), écart max 0,7 point |
| 3. Redimensionnement | `src/redimensionner_images.py` | `data/imgs_224/` : 22 424 images 224 × 224 (image entière, INTER_AREA, JPEG qualité 95) |
| 4. Normalisation | `src/pretraitement.py` → `normaliser()` | BGR→RGB, /255, moyenne et écart-type ImageNet, ordre 3 × 224 × 224 |
| 5. Augmentation | `src/pretraitement.py` → `augmenter()` | Entraînement uniquement : rotation ±10°, zoom 90–110 %, décalage ±5 %, contraste et luminosité ±20 % (proportionnelle). **Jamais de retournement horizontal** |
| 6. Sauvegarde du pipeline | `config/pretraitement.json` | Recette unique (taille, normalisation, augmentation, ordre des classes) lue par l'entraînement **et** l'application |

- **Fonction à utiliser partout :** `preparer_image(img_bgr, entrainement=True/False)` dans `src/pretraitement.py`.
  Elle accepte aussi une image caméra 640 × 480 (redimensionnée avec la même méthode).
- Les quasi-doublons sont **gardés** (toujours même conducteur → même jeu, pas de fuite).
- À l'étape 6, chaque modèle sera sauvegardé avec sa recette :
  `models/vigidrive_v1/` = `modele.pt` + copie de `pretraitement.json` + `split.json` + `historique.csv`.
- Le dossier `data/` n'est pas sur GitHub (licence Kaggle). Pour le recréer : télécharger le
  dataset dans `data/`, puis lancer `verifier_images.py`, `split_par_conducteur.py`, `redimensionner_images.py`.

### Matériel d'entraînement

Entraînement sur le **PC local (RTX 4060, 8 Go)**. Kaggle (2 × T4) en secours et pour
les statistiques sur les images.

### Étape 5 – choix des méthodes d'IA (en cours)

| Partie | Contenu | État |
|---|---|---|
| A. Du filtre au CNN | Convolution du ch. 4 → noyaux appris ; couches : contours → formes → comportements ; sortie softmax → p = 1 − P(c0) | ✅ expliquée |
| B. Apprentissage par transfert | Poids ImageNet ; on garde le corps, on remplace la tête (1 000 → 10) ; gel de la tête, puis fine-tuning de tout le réseau | ✅ expliquée |
| C. Les 4 candidats | Voir tableau ci-dessous | ✅ expliqués |
| Code | `src/modeles.py` + `src/mesurer_modeles.py` | ✅ écrit, ⏳ à lancer sur le PC (RTX 4060) |
| D. Critères et choix | À partir des mesures (taille, vitesse CPU/GPU, budget 100 ms) puis des résultats d'entraînement | ⏳ |

| Candidat (`creer_modele`) | Rôle | Paramètres (tête à 10 sorties) | Poids de départ |
|---|---|---|---|
| `resnet50` | Référence | 23,5 M | ImageNet `IMAGENET1K_V1` |
| `efficientnet_b0` | Compromis précision / légèreté | 4,0 M | ImageNet `IMAGENET1K_V1` |
| `mobilenet_v3_large` | Temps réel embarqué | 4,2 M | ImageNet `IMAGENET1K_V1` |
| `petit_cnn` | Témoin (4 blocs conv 3×3 → BN → ReLU → max-pool) | 0,4 M | aucun (à partir de zéro) |

- Les chiffres « 25,6 M / 5,3 M / 5,5 M » des articles comptent la tête ImageNet à 1 000 sorties ;
  avec notre tête à 10 sorties, on obtient 23,5 M / 4,0 M / 4,2 M.
- Poids `IMAGENET1K_V1` partout, pour rester cohérent avec les précisions ImageNet expliquées
  (≈ 76 % / 77 % / 75 %). Une version V2 existe pour ResNet-50 et MobileNetV3 (option à discuter).
- **Budget temps réel :** 100 ms par image (séquences simulées à 10 images/s), prétraitement compris.
- **Pas de segmentation ni de détection d'objets :** classification d'images entières (pas de masques dans State Farm).
- Seuillage avec hystérésis et morphologie 1D (ch. 4) serviront à la logique d'alerte (étape 8), pas aux images.

**À faire (Mustapha, PC avec RTX 4060), dans `.venv` :**
1. Installer PyTorch avec CUDA (commande de pytorch.org), puis `pip install -r requirements.txt`.
2. `python src/modeles.py` → les 4 modèles donnent 10 probabilités (télécharge les poids ImageNet).
3. `python src/mesurer_modeles.py` → `resultats/etape5_mesures_modeles.csv` et `.png`.
4. Committer le dossier `resultats/` et reporter les temps CPU / GPU ici.

## 6. Règles de travail du binôme

- **Comprendre avant de coder :** chaque étape est d'abord expliquée simplement, puis validée,
  avant d'écrire du code ou de modifier un notebook.
- Ne pas modifier les notebooks sans accord du binôme.
- Documents rendus en **français**, simples, avec graphiques.
- Les chiffres ci-dessus sont calculés sur le vrai fichier `driver_imgs_list.csv` : les réutiliser tels quels.
- Mettre à jour ce fichier à chaque étape terminée.
