# Étape 11 – Sécurité et vie privée (DriveSafely)

Les images d'un conducteur montrent son visage et son habitacle : ce sont des **données personnelles**.

| Risque | Mesure dans DriveSafely | Où |
|---|---|---|
| Fuite d'images du conducteur | Images analysées **en mémoire**, jamais écrites sur le disque ni journalisées | `src/api.py` (`lire_image_envoyee`) |
| Fichier piégé ou trop lourd | Taille ≤ 2 Mo, côté ≤ 4 000 px, image **décodée** par OpenCV avant usage (sinon refus 415) | `src/api.py` |
| Accès non autorisé à l'API | Comptes : mots de passe hachés avec bcrypt, jetons JWT signés valables 60 min, routes protégées (401 sinon) ; une session caméra appartient à un seul compte (403) | `src/auth.py`, `src/api.py` |
| Appels depuis un autre site web | CORS limité à l'interface (`http://localhost:5173` par défaut, variable `DRIVESAFELY_ORIGINES`) | `src/api.py` |
| Saturation du service | 20 images/s maximum par session (429), sessions effacées après 10 min | `src/api.py` |
| Usurpation d'une session | Identifiant aléatoire (UUID) créé par le navigateur, format vérifié, lié au compte | `src/api.py`, `app/src/pages/Conduite.jsx` |
| Historique | Seulement des nombres (classe, confiance, alertes) ; l'utilisateur peut tout effacer | `src/base_donnees.py` |
| Données Kaggle | Licence non commerciale : images, CSV et modèles hors de GitHub (`.gitignore`) | `.gitignore` |
| Modèle modifié | Poids chargés uniquement depuis `models/` local, avec leur recette (`pretraitement.json`, `split.json`) | `src/predicteur.py` |

**Limites assumées (prototype académique)** : pas de HTTPS en local (à ajouter derrière un proxy en
production), pas de comptes utilisateurs, la caméra du navigateur exige une autorisation explicite.
Une alerte DriveSafely est une **aide** : elle ne remplace pas la vigilance du conducteur.
