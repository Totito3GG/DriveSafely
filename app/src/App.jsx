import { useEffect, useRef, useState } from "react";

// DriveSafely – étape 9 : interface React.
// Deux modes : « Image » (une photo -> le comportement reconnu) et « Caméra »
// (la webcam envoie 10 images/s à l'API, qui renvoie la prédiction ET l'état de l'alerte).

const API = "/api";
const ETATS = {
  calme: { texte: "Calme", classe: "calme" },
  suspicion: { texte: "Suspicion", classe: "suspicion" },
  alerte: { texte: "ALERTE – regardez la route", classe: "alerte" },
};

function bip() {
  try {
    const ctx = new (window.AudioContext || window.webkitAudioContext)();
    const osc = ctx.createOscillator();
    osc.frequency.value = 1200;
    osc.connect(ctx.destination);
    osc.start();
    osc.stop(ctx.currentTime + 0.25);
  } catch {
    /* pas de son disponible : l'alerte reste visuelle */
  }
}

function Probabilites({ probas, noms }) {
  const lignes = Object.entries(probas).sort((a, b) => b[1] - a[1]);
  return (
    <div className="probas">
      {lignes.map(([code, p]) => (
        <div className="ligne" key={code}>
          <span className="etiquette">
            {code} {noms[code] ?? ""}
          </span>
          <span className="barre">
            <span className={code === "c0" ? "remplie sure" : "remplie"} style={{ width: `${p * 100}%` }} />
          </span>
          <span className="valeur">{(p * 100).toFixed(1)} %</span>
        </div>
      ))}
    </div>
  );
}

function Resultat({ res, noms }) {
  if (!res) return null;
  return (
    <div className="carte">
      <div className="titre-resultat">
        <span className={res.classe === "c0" ? "pastille sure" : "pastille distrait"}>{res.classe}</span>
        <strong>{res.nom}</strong>
        <span className="discret">confiance {(res.confiance * 100).toFixed(0)} %</span>
      </div>
      <p className="discret">
        Probabilité de distraction p = 1 − P(c0) : <strong>{(res.p_distraction * 100).toFixed(1)} %</strong> ·
        modèle {res.modele} · {res.temps_ms} ms
      </p>
      <Probabilites probas={res.probas} noms={noms} />
    </div>
  );
}

function ModeImage({ noms }) {
  const [apercu, setApercu] = useState(null);
  const [res, setRes] = useState(null);
  const [erreur, setErreur] = useState(null);

  async function envoyer(fichier) {
    if (!fichier) return;
    setApercu(URL.createObjectURL(fichier));
    setErreur(null);
    const corps = new FormData();
    corps.append("image", fichier);
    const r = await fetch(`${API}/predire`, { method: "POST", body: corps });
    const json = await r.json();
    if (!r.ok) {
      setRes(null);
      setErreur(json.detail ?? "Erreur de l'API");
    } else setRes(json);
  }

  return (
    <div className="grille">
      <div className="carte">
        <label className="depot">
          <input type="file" accept="image/jpeg,image/png" onChange={(e) => envoyer(e.target.files[0])} />
          {apercu ? <img src={apercu} alt="Image envoyée" /> : <span>Choisir une image de conducteur (JPEG ou PNG, 2 Mo max.)</span>}
        </label>
      </div>
      <div>
        {erreur && <div className="carte erreur">{erreur}</div>}
        <Resultat res={res} noms={noms} />
      </div>
    </div>
  );
}

function ModeCamera({ noms }) {
  const video = useRef(null);
  const toile = useRef(null);
  const session = useRef(crypto.randomUUID());
  const [actif, setActif] = useState(false);
  const [res, setRes] = useState(null);
  const [erreur, setErreur] = useState(null);
  const [nbAlertes, setNbAlertes] = useState(0);

  useEffect(() => {
    if (!actif) return;
    let flux, minuterie, enCours = false;
    navigator.mediaDevices
      .getUserMedia({ video: { width: 640, height: 480 } })
      .then((f) => {
        flux = f;
        video.current.srcObject = f;
        // 10 images/s : le rythme supposé par la logique d'alerte
        minuterie = setInterval(() => {
          if (enCours || !video.current.videoWidth) return;
          enCours = true;
          const c = toile.current;
          c.width = 640;
          c.height = 480;
          c.getContext("2d").drawImage(video.current, 0, 0, 640, 480);
          c.toBlob(async (blob) => {
            try {
              const corps = new FormData();
              corps.append("image", blob, "image.jpg");
              const r = await fetch(`${API}/flux/${session.current}/image`, { method: "POST", body: corps });
              const json = await r.json();
              if (r.ok) {
                setRes(json);
                setErreur(null);
                if (json.alerte.alerte) {
                  bip();
                  setNbAlertes((n) => n + 1);
                }
              } else setErreur(json.detail);
            } catch {
              setErreur("API injoignable : lancer uvicorn (voir README).");
            } finally {
              enCours = false;
            }
          }, "image/jpeg", 0.85);
        }, 100);
      })
      .catch(() => setErreur("Caméra refusée ou absente."));
    return () => {
      clearInterval(minuterie);
      flux?.getTracks().forEach((t) => t.stop());
      fetch(`${API}/flux/${session.current}/reinitialiser`, { method: "POST" });
    };
  }, [actif]);

  const etat = res ? ETATS[res.alerte.etat] : ETATS.calme;
  return (
    <div className="grille">
      <div className={`carte camera ${actif ? etat.classe : ""}`}>
        <video ref={video} autoPlay playsInline muted />
        <canvas ref={toile} hidden />
        <button onClick={() => setActif(!actif)}>{actif ? "Arrêter la caméra" : "Démarrer la caméra"}</button>
      </div>
      <div>
        {erreur && <div className="carte erreur">{erreur}</div>}
        {res && (
          <div className={`carte bandeau ${etat.classe}`}>
            <strong>{etat.texte}</strong>
            <div className="jauge">
              <span style={{ width: `${res.alerte.p_lisse * 100}%` }} />
            </div>
            <span className="discret">
              Distraction lissée {(res.alerte.p_lisse * 100).toFixed(0)} % · dominante {res.alerte.classe_dominante} (
              gravité {res.alerte.gravite}) · {nbAlertes} alerte(s)
            </span>
          </div>
        )}
        <Resultat res={res} noms={noms} />
      </div>
    </div>
  );
}

export default function App() {
  const [mode, setMode] = useState("camera");
  const [noms, setNoms] = useState({});
  const [sante, setSante] = useState(null);

  useEffect(() => {
    fetch(`${API}/classes`).then((r) => r.json()).then(setNoms).catch(() => {});
    fetch(`${API}/sante`).then((r) => r.json()).then(setSante).catch(() => setSante(null));
  }, []);

  return (
    <main>
      <header>
        <div>
          <h1>DriveSafely</h1>
          <p className="discret">Détection de la distraction du conducteur et système d'alerte</p>
        </div>
        <span className={sante ? "statut ok" : "statut ko"}>
          {sante ? `API en ligne · ${sante.modele} · ${sante.appareil}` : "API hors ligne"}
        </span>
      </header>
      <nav>
        <button className={mode === "camera" ? "actif" : ""} onClick={() => setMode("camera")}>Caméra en direct</button>
        <button className={mode === "image" ? "actif" : ""} onClick={() => setMode("image")}>Analyser une image</button>
      </nav>
      {mode === "camera" ? <ModeCamera noms={noms} /> : <ModeImage noms={noms} />}
      <footer className="discret">
        Les images sont analysées en mémoire et jamais enregistrées. Projet EMSI – Vision par ordinateur.
      </footer>
    </main>
  );
}
