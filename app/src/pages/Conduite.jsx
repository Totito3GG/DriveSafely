// =====================================================================
// Page /conduite : 4 sources possibles, la même logique d'alerte pour toutes
//   - Webcam en direct
//   - Vidéo locale (fichier du PC)
//   - Vidéo depuis le web (adresse d'une vidéo)
//   - Simulation : trajet reconstitué avec des images de conducteurs de TEST (vérité affichée)
// 10 images/s sont envoyées à l'API, qui renvoie la prédiction ET l'état de l'alerte.
// Les images ne sont jamais enregistrées : seuls les compteurs du trajet le sont.
// =====================================================================

import { AnimatePresence, motion } from 'framer-motion'
import { BellRing, Camera, CircleStop, Film, FlaskConical, Globe, Play, Target, Timer, Upload } from 'lucide-react'
import { useEffect, useRef, useState } from 'react'
import { api } from '../api.js'
import { MessageErreur } from '../components/CadreAuth.jsx'
import Card from '../components/Card.jsx'
import EnTete from '../components/EnTete.jsx'
import Probabilites from '../components/Probabilites.jsx'
import { ETATS, GRAVITE, NOMS, duree, pourcent } from '../outils.js'

const IMAGES_PAR_SECONDE = 10 // le rythme supposé par la logique d'alerte (config/alerte.json)

const SOURCES = [
  { cle: 'webcam', texte: 'Webcam en direct', Icone: Camera },
  { cle: 'locale', texte: 'Vidéo locale', Icone: Upload },
  { cle: 'web', texte: 'Vidéo depuis le web', Icone: Globe },
  { cle: 'simulation', texte: 'Simulation', Icone: FlaskConical },
]

function bip() {
  try {
    const ctx = new (window.AudioContext || window.webkitAudioContext)()
    const osc = ctx.createOscillator()
    osc.frequency.value = 1200
    osc.connect(ctx.destination)
    osc.start()
    osc.stop(ctx.currentTime + 0.25)
  } catch {
    /* pas de son : l'alerte reste visuelle */
  }
}

// Charge une image (objet Blob) et attend qu'elle soit prête à être dessinée
function chargerImage(blob) {
  return new Promise((resolve, reject) => {
    const img = new Image()
    img.onload = () => resolve(img)
    img.onerror = reject
    img.src = URL.createObjectURL(blob)
  })
}

export default function Conduite() {
  const video = useRef(null)
  const toile = useRef(null)
  const ecranSimulation = useRef(null)
  const [source, setSource] = useState('webcam')
  const [fichier, setFichier] = useState(null)
  const [adresse, setAdresse] = useState('')
  const [actif, setActif] = useState(false)
  const [preparation, setPreparation] = useState('')
  const [res, setRes] = useState(null)
  const [verite, setVerite] = useState(null)
  const [suiviSimulation, setSuiviSimulation] = useState({ justes: 0, total: 0 })
  const [erreur, setErreur] = useState('')
  const [alertes, setAlertes] = useState([])
  const [debut, setDebut] = useState(null)
  const [maintenant, setMaintenant] = useState(Date.now())

  useEffect(() => {
    if (!actif) return
    const session = crypto.randomUUID()
    let flux
    let minuterie
    let enCours = false
    let arrete = false
    const horloge = setInterval(() => setMaintenant(Date.now()), 1000)

    // Envoie une image (dessinée dans la toile) à l'API et met l'écran à jour
    function envoyer(dessiner, classeVraie) {
      if (enCours) return
      enCours = true
      const c = toile.current
      c.width = 640
      c.height = 480
      try {
        dessiner(c.getContext('2d'))
      } catch {
        enCours = false
        return
      }
      // Compression JPEG (chapitre 2) avant l'envoi : quelques dizaines de Ko au lieu de 921 600 octets
      try {
        c.toBlob(async (blob) => {
          try {
            const r = await api.imageFlux(session, blob)
            if (arrete) return
            setRes(r)
            setErreur('')
            if (classeVraie) {
              setVerite(classeVraie)
              setSuiviSimulation((s) => ({ justes: s.justes + (r.classe === classeVraie), total: s.total + 1 }))
            }
            if (r.alerte.alerte) {
              bip()
              setAlertes((a) => [{ classe: r.alerte.classe_dominante, gravite: r.alerte.gravite }, ...a].slice(0, 8))
            }
          } catch (e) {
            setErreur(e.message)
          } finally {
            enCours = false
          }
        }, 'image/jpeg', 0.85)
      } catch {
        enCours = false
        setErreur("Le site de cette vidéo interdit sa lecture par une autre page (CORS). Téléchargez-la puis utilisez « Vidéo locale ».")
        setActif(false)
      }
    }

    // Boucle commune aux sources vidéo (webcam, vidéo locale, vidéo du web)
    function boucleVideo() {
      minuterie = setInterval(() => {
        const v = video.current
        if (!v?.videoWidth || v.paused) return
        envoyer((ctx) => ctx.drawImage(v, 0, 0, 640, 480))
      }, 1000 / IMAGES_PAR_SECONDE)
    }

    async function demarrerSource() {
      const v = video.current
      if (source === 'webcam') {
        flux = await navigator.mediaDevices.getUserMedia({ video: { width: 640, height: 480 } })
        v.srcObject = flux
        boucleVideo()
      } else if (source === 'locale' || source === 'web') {
        v.srcObject = null
        v.crossOrigin = source === 'web' ? 'anonymous' : null
        v.src = source === 'locale' ? URL.createObjectURL(fichier) : adresse
        v.onended = () => setActif(false)
        await v.play()
        boucleVideo()
      } else {
        // Simulation : la suite d'images vient de l'API (conducteurs de test), chaque image tenue 0,5 s
        setPreparation('Préparation du trajet simulé…')
        const trajet = await api.simulation(60)
        const uniques = [...new Map(trajet.suite.map((e) => [`${e.classe}/${e.image}`, e])).values()]
        const images = {}
        for (const [i, e] of uniques.entries()) {
          if (arrete) return
          setPreparation(`Chargement des images du conducteur ${trajet.conducteur}… ${i + 1}/${uniques.length}`)
          images[`${e.classe}/${e.image}`] = await chargerImage(await api.imageSimulation(e.classe, e.image))
        }
        setPreparation('')
        let n = 0
        const total = trajet.suite.length * trajet.tenue_images
        minuterie = setInterval(() => {
          if (n >= total) {
            setActif(false)
            return
          }
          const e = trajet.suite[Math.floor(n / trajet.tenue_images)]
          const img = images[`${e.classe}/${e.image}`]
          const ecran = ecranSimulation.current
          if (ecran) ecran.getContext('2d').drawImage(img, 0, 0, ecran.width, ecran.height)
          envoyer((ctx) => ctx.drawImage(img, 0, 0, 640, 480), e.classe)
          n += 1
        }, 1000 / IMAGES_PAR_SECONDE)
      }
    }

    demarrerSource().catch((e) => {
      setPreparation('')
      setErreur(
        source === 'webcam'
          ? 'Caméra refusée ou absente. Autorisez la caméra dans le navigateur.'
          : source === 'simulation'
            ? e.message
            : 'Impossible de lire cette vidéo (format ou adresse).',
      )
      setActif(false)
    })

    return () => {
      arrete = true
      clearInterval(minuterie)
      clearInterval(horloge)
      flux?.getTracks().forEach((t) => t.stop())
      if (video.current) {
        video.current.pause()
        video.current.removeAttribute('src')
        video.current.srcObject = null
      }
      setPreparation('')
      api.terminerFlux(session).catch(() => {})
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [actif])

  function demarrer() {
    if (source === 'locale' && !fichier) return setErreur('Choisissez d’abord un fichier vidéo.')
    if (source === 'web' && !/^https?:\/\//.test(adresse)) return setErreur('Entrez l’adresse complète d’une vidéo (https://…).')
    setErreur('')
    setRes(null)
    setVerite(null)
    setSuiviSimulation({ justes: 0, total: 0 })
    setAlertes([])
    setDebut(Date.now())
    setMaintenant(Date.now())
    setActif(true)
  }

  const etat = ETATS[res?.alerte?.etat || 'calme']
  const secondes = debut ? (maintenant - debut) / 1000 : 0
  const simulation = source === 'simulation'

  return (
    <>
      <EnTete titre="Conduite en direct" sousTitre="Webcam, vidéo ou trajet simulé : la même logique d’alerte, 10 images par seconde.">
        <button
          type="button"
          onClick={actif ? () => setActif(false) : demarrer}
          className={`inline-flex cursor-pointer items-center gap-2 rounded-full py-2 pr-5 pl-2 text-sm font-semibold transition ${actif ? 'bg-white text-encre hover:bg-fond' : 'bg-encre text-white hover:bg-black'}`}
        >
          <span className={`grid size-7 place-items-center rounded-full ${actif ? 'bg-fond' : 'bg-white/15'}`}>
            {actif ? <CircleStop className="size-4" aria-hidden="true" /> : <Play className="size-4" aria-hidden="true" />}
          </span>
          {actif ? 'Arrêter' : 'Démarrer'}
        </button>
      </EnTete>

      {/* Choix de la source */}
      <div className="mb-5 flex flex-wrap items-center gap-3">
        <div className="inline-flex flex-wrap rounded-full bg-white p-1 text-sm" role="tablist" aria-label="Source des images">
          {SOURCES.map(({ cle, texte, Icone }) => (
            <button key={cle} type="button" role="tab" aria-selected={source === cle} disabled={actif}
              onClick={() => setSource(cle)}
              className={`inline-flex cursor-pointer items-center gap-2 rounded-full px-4 py-2 transition disabled:cursor-not-allowed ${source === cle ? 'bg-encre text-white' : 'text-gris hover:text-encre'}`}>
              <Icone className="size-4" aria-hidden="true" /> {texte}
            </button>
          ))}
        </div>
        {source === 'locale' && (
          <label className="inline-flex cursor-pointer items-center gap-2 rounded-full bg-white px-4 py-2 text-sm">
            <Film className="size-4" aria-hidden="true" />
            {fichier ? fichier.name : 'Choisir une vidéo (MP4, WebM)'}
            <input type="file" accept="video/*" className="sr-only" disabled={actif} onChange={(e) => setFichier(e.target.files[0])} />
          </label>
        )}
        {source === 'web' && (
          <input type="url" value={adresse} onChange={(e) => setAdresse(e.target.value)} disabled={actif}
            placeholder="https://… /video.mp4" aria-label="Adresse de la vidéo"
            className="min-w-[280px] flex-1 rounded-full bg-white px-4 py-2 text-sm outline-none focus:ring-4 focus:ring-violet/15" />
        )}
        {simulation && <p className="text-xs text-gris">Trajet de 60 s avec un conducteur de test jamais vu à l’entraînement.</p>}
      </div>

      <MessageErreur>{erreur}</MessageErreur>

      <div className="grid gap-5 xl:grid-cols-[minmax(0,1.35fr)_minmax(0,1fr)]">
        {/* Image, entourée de la couleur de l'état */}
        <Card index={0} survol={false} className={`p-3 ring-8 transition-shadow ${actif ? etat.anneau : 'ring-transparent'}`}>
          <div className="relative aspect-[4/3] overflow-hidden rounded-2xl bg-encre">
            <video ref={video} playsInline muted className={`h-full w-full object-contain ${actif && !simulation ? '' : 'hidden'}`} />
            <canvas ref={ecranSimulation} width={640} height={480} className={`h-full w-full object-contain ${actif && simulation ? '' : 'hidden'}`} />
            <canvas ref={toile} hidden />
            {(!actif || preparation) && (
              <div className="absolute inset-0 grid place-items-center text-center text-white/70">
                <div>
                  <Camera className="mx-auto size-10" aria-hidden="true" />
                  <p className="mt-3 text-sm">{preparation || 'Choisissez une source puis « Démarrer »'}</p>
                </div>
              </div>
            )}
            {actif && simulation && verite && (
              <span className="absolute top-3 left-3 rounded-full bg-white/90 px-3 py-1 text-xs font-semibold">
                Vérité : {verite} {NOMS[verite]}
              </span>
            )}
            <AnimatePresence>
              {actif && res?.alerte?.etat === 'alerte' && (
                <motion.div initial={{ opacity: 0, y: 20 }} animate={{ opacity: 1, y: 0 }} exit={{ opacity: 0 }}
                  className="absolute inset-x-4 bottom-4 rounded-2xl bg-rose/95 px-5 py-4 text-center font-bold text-encre shadow-xl" role="alert">
                  ATTENTION À LA ROUTE — {NOMS[res.alerte.classe_dominante]}
                </motion.div>
              )}
            </AnimatePresence>
          </div>
        </Card>

        <div className="space-y-5">
          <Card index={1} survol={false} fond={actif ? etat.classe : 'bg-white'}>
            <p className="text-xs font-semibold tracking-wider text-encre/60 uppercase">État de l’alerte</p>
            <p className="mt-2 text-[32px] leading-none font-bold tracking-tight">{actif ? etat.texte : '—'}</p>
            <p className="mt-1 text-sm text-encre/70">{actif ? etat.detail : 'En attente'}</p>
            <div className="mt-5">
              <div className="mb-1.5 flex justify-between text-xs text-encre/70">
                <span>Probabilité de distraction lissée</span>
                <span className="tabular-nums">{res ? pourcent(res.alerte.p_lisse) : '0 %'}</span>
              </div>
              <div className="relative h-3 overflow-hidden rounded-full bg-white/70">
                <motion.span animate={{ width: `${(res?.alerte?.p_lisse || 0) * 100}%` }} transition={{ duration: 0.1 }} className="block h-full rounded-full bg-encre" />
              </div>
              <p className="mt-2 text-xs text-encre/60">
                Distraction dominante : {res ? `${res.alerte.classe_dominante} ${NOMS[res.alerte.classe_dominante]} (gravité ${GRAVITE[res.alerte.gravite]})` : '—'}
              </p>
            </div>
          </Card>

          <div className={`grid gap-5 ${simulation ? 'grid-cols-3' : 'grid-cols-2'}`}>
            <Card index={2} survol={false}>
              <Timer className="size-5 text-gris" aria-hidden="true" />
              <p className="mt-3 text-2xl font-bold tracking-tight">{duree(secondes)}</p>
              <p className="text-xs text-gris">durée</p>
            </Card>
            <Card index={3} survol={false}>
              <BellRing className="size-5 text-gris" aria-hidden="true" />
              <p className="mt-3 text-2xl font-bold tracking-tight">{alertes.length}</p>
              <p className="text-xs text-gris">alerte(s)</p>
            </Card>
            {simulation && (
              <Card index={4} survol={false}>
                <Target className="size-5 text-gris" aria-hidden="true" />
                <p className="mt-3 text-2xl font-bold tracking-tight">
                  {suiviSimulation.total ? pourcent(suiviSimulation.justes / suiviSimulation.total) : '—'}
                </p>
                <p className="text-xs text-gris">images bien classées</p>
              </Card>
            )}
          </div>

          <Card index={5} survol={false}>
            <div className="flex items-center justify-between">
              <h2 className="text-base font-semibold tracking-tight">Image actuelle</h2>
              {res && <span className="text-xs text-gris">{res.temps_ms} ms · {res.modele}</span>}
            </div>
            <div className="mt-4">{res ? <Probabilites probas={res.probas} limite={4} /> : <p className="text-sm text-gris">En attente d’images…</p>}</div>
          </Card>
        </div>
      </div>
    </>
  )
}
