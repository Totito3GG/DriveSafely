"""
DriveSafely – Étape 9 : démonstration en direct avec la webcam (fenêtre OpenCV).

Chaque image de la caméra passe par le modèle, puis par la logique d'alerte (config/alerte.json).
La fenêtre affiche le comportement reconnu, la probabilité de distraction lissée, l'état
(calme / suspicion / ALERTE) et émet un bip à chaque alerte.

Utilisation (depuis le dossier du projet, .venv activé) :
    python src/demo_webcam.py                       # webcam n° 0
    python src/demo_webcam.py --camera 1            # autre caméra
    python src/demo_webcam.py --video trajet.mp4    # une vidéo à la place de la caméra
Touches : q = quitter, r = réinitialiser l'alerte.

Conseil : placer la caméra sur le côté, à hauteur du passager, comme dans State Farm.
"""
import argparse
import time

import cv2

from alerte import LogiqueAlerte, ReglagesAlerte
from predicteur import Predicteur

COULEURS = {"calme": (113, 184, 0), "suspicion": (0, 166, 242), "alerte": (48, 114, 244)}   # BGR


def bip():
    try:
        import winsound                         # Windows
        winsound.Beep(1200, 250)
    except Exception:
        print("\a", end="", flush=True)


def dessiner(img, res, etat, ips):
    h, w = img.shape[:2]
    couleur = COULEURS[etat["etat"]]
    cv2.rectangle(img, (0, 0), (w, 92), (25, 25, 25), -1)
    cv2.putText(img, f"{res['classe']} - {res['nom']}  ({res['confiance']:.0%})", (12, 30),
                cv2.FONT_HERSHEY_SIMPLEX, 0.75, (255, 255, 255), 2, cv2.LINE_AA)
    # Jauge : probabilité de distraction lissée
    x0, x1, y = 12, w - 160, 58
    cv2.rectangle(img, (x0, y - 10), (x1, y + 10), (80, 80, 80), -1)
    cv2.rectangle(img, (x0, y - 10), (x0 + int((x1 - x0) * etat["p_lisse"]), y + 10), couleur, -1)
    cv2.putText(img, f"distraction {etat['p_lisse']:.0%}", (x0, y + 30), cv2.FONT_HERSHEY_SIMPLEX,
                0.5, (220, 220, 220), 1, cv2.LINE_AA)
    cv2.putText(img, etat["etat"].upper(), (w - 145, 66), cv2.FONT_HERSHEY_SIMPLEX, 0.85, couleur, 2, cv2.LINE_AA)
    cv2.putText(img, f"{ips:.0f} img/s", (w - 110, 30), cv2.FONT_HERSHEY_SIMPLEX, 0.5, (200, 200, 200), 1)
    if etat["etat"] == "alerte":
        cv2.rectangle(img, (0, 0), (w - 1, h - 1), COULEURS["alerte"], 8)
        cv2.putText(img, "ATTENTION A LA ROUTE !", (w // 2 - 190, h - 30), cv2.FONT_HERSHEY_SIMPLEX,
                    1.0, COULEURS["alerte"], 3, cv2.LINE_AA)
    return img


def main():
    p = argparse.ArgumentParser(description="Démonstration DriveSafely avec la webcam.")
    p.add_argument("--camera", type=int, default=0)
    p.add_argument("--video", default=None)
    p.add_argument("--modele", default=None, help="défaut : meilleur modèle de l'étape 7")
    args = p.parse_args()

    predicteur = Predicteur(args.modele)
    reglages = ReglagesAlerte.charger()
    logique = LogiqueAlerte(reglages)
    source = args.video if args.video else args.camera
    capture = cv2.VideoCapture(source)
    if not capture.isOpened():
        raise SystemExit(f"Impossible d'ouvrir la source vidéo : {source}")
    print(f"Modèle : {predicteur.nom} ({predicteur.appareil}). Touches : q = quitter, r = réinitialiser.")

    periode = 1.0 / reglages.images_par_seconde        # la logique d'alerte suppose 10 images/s
    derniere, ips = 0.0, 0.0
    res = etat = None
    while True:
        ok, img = capture.read()
        if not ok:
            break
        maintenant = time.time()
        if maintenant - derniere >= periode or res is None:
            ips = 0.8 * ips + 0.2 * (1 / max(maintenant - derniere, 1e-3)) if derniere else 0
            derniere = maintenant
            res = predicteur.predire(img)
            etat = logique.mettre_a_jour(list(res["probas"].values()))
            if etat["alerte"]:
                bip()
        cv2.imshow("DriveSafely", dessiner(img, res, etat, ips))
        touche = cv2.waitKey(1) & 0xFF
        if touche == ord("q"):
            break
        if touche == ord("r"):
            logique.reinitialiser()
    capture.release()
    cv2.destroyAllWindows()


if __name__ == "__main__":
    main()
