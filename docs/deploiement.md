# Étape 12 – Déploiement (DriveSafely)

## 1. Démonstration locale (Windows, .venv activé)

Terminal 1 – l'API :
```bat
uvicorn api:app --app-dir src --port 8000
```
Terminal 2 – l'interface React (Node.js 20 ou plus), même pile que le TP3
(React 19, Vite, Tailwind CSS 4, framer-motion, lucide-react, react-router) :
```bat
cd app
npm install
npm run dev
```
Ouvrir http://localhost:5173, créer un compte, puis « Conduite en direct » (webcam) ou
« Analyser une image ». La base `data/drivesafely.db` (SQLite) est créée au premier lancement ;
elle ne contient que des comptes et des nombres (classes, alertes), jamais d'images.
Clé des jetons : variable `DRIVESAFELY_JWT_CLE` (sinon une clé de démonstration est utilisée).
Documentation de l'API : http://localhost:8000/docs

Démonstration sans navigateur, fenêtre OpenCV :
```bat
python src/demo_webcam.py
```

## 2. Conteneur Docker (API)

```bat
docker build -t drivesafely-api .
docker run -p 8000:8000 -v %cd%/models:/app/models drivesafely-api
```
Le modèle n'est pas dans l'image : le dossier `models/` est monté au lancement.

## 3. Vers un boîtier embarqué (perspective)

- Modèle conseillé : le plus rapide qui respecte la qualité exigée (voir `resultats/etape5_mesures_modeles.png`) ;
  MobileNetV3 est conçu pour ce cas.
- Export possible en ONNX puis exécution avec ONNX Runtime ou TensorRT, sans PyTorch.
- La logique d'alerte (`src/alerte.py`) ne dépend que de NumPy : elle se porte telle quelle.
- Budget : 100 ms par image (10 images/s), prétraitement compris.
