// =====================================================================
// Page /conduite : la webcam envoie 10 images/s à l'API ;
// l'API renvoie la prédiction ET l'état de la logique d'alerte (calme, suspicion, alerte).
// Les images ne sont jamais enregistrées : seuls les compteurs du trajet le sont.
// =====================================================================

import { AnimatePresence, motion } from 'framer-motion'
import { BellRing, Camera, CircleStop, Play, Timer } from 'lucide-react'
import { useEffect, useRef, useState } from 'react'
import { api } from '../api.js'
import { MessageErreur } from '../components/CadreAuth.jsx'
import Card from '../components/Card.jsx'
import EnTete from '../components/EnTete.jsx'
import Probabilites from '../components/Probabilites.jsx'
import { ETATS, GRAVITE, NOMS, duree, pourcent } from '../outils.js'

const IMAGES_PAR_SECONDE = 10            // le rythme supposé par la logique d'alerte (config/alerte.json)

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

export default function Conduite() {
  const video = useRef(null)
  const toile = useRef(null)
  const [actif, setActif] = useState(false)
  const [res, setRes] = useState(null)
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
    let horloge = setInterval(() => setMaintenant(Date.now()), 1000)

    navigator.mediaDevices
      .getUserMedia({ video: { width: 640, height: 480 } })
      .then((f) => {
        flux = f
        video.current.srcObject = f
        minuterie = setInterval(() => {
          if (enCours || !video.current?.videoWidth) return
          enCours = true
          const c = toile.current
          c.width = 640
          c.height = 480
          c.getContext('2d').drawImage(video.current, 0, 0, 640, 480)
          // Compression JPEG (chapitre 2) avant l'envoi : quelques dizaines de Ko au lieu de 921 600 octets
          c.toBlob(async (blob) => {
            try {
              const r = await api.imageFlux(session, blob)
              setRes(r)
              setErreur('')
              if (r.alerte.alerte) {
                bip()
                setAlertes((a) => [{ classe: r.alerte.classe_dominante, gravite: r.alerte.gravite, t: Date.now() }, ...a].slice(0, 8))
              }
            } catch (e) {
              setErreur(e.message)
            } finally {
              enCours = false
            }
          }, 'image/jpeg', 0.85)
        }, 1000 / IMAGES_PAR_SECONDE)
      })
      .catch(() => {
        setErreur('Caméra refusée ou absente. Autorisez la caméra dans le navigateur.')
        setActif(false)
      })

    return () => {
      clearInterval(minuterie)
      clearInterval(horloge)
      flux?.getTracks().forEach((t) => t.stop())
      api.terminerFlux(session).catch(() => {})
    }
  }, [actif])

  function demarrer() {
    setRes(null)
    setAlertes([])
    setDebut(Date.now())
    setMaintenant(Date.now())
    setActif(true)
  }

  const etat = ETATS[res?.alerte?.etat || 'calme']
  const secondes = debut ? (maintenant - debut) / 1000 : 0

  return (
    <>
      <EnTete titre="Conduite en direct" sousTitre="Placez la caméra sur le côté, à hauteur du passager, comme dans la base State Farm.">
        <button
          type="button"
          onClick={actif ? () => setActif(false) : demarrer}
          className={`inline-flex cursor-pointer items-center gap-2 rounded-full py-2 pr-5 pl-2 text-sm font-semibold transition ${actif ? 'bg-white text-encre hover:bg-fond' : 'bg-encre text-white hover:bg-black'}`}
        >
          <span className={`grid size-7 place-items-center rounded-full ${actif ? 'bg-fond' : 'bg-white/15'}`}>
            {actif ? <CircleStop className="size-4" aria-hidden="true" /> : <Play className="size-4" aria-hidden="true" />}
          </span>
          {actif ? 'Terminer le trajet' : 'Démarrer un trajet'}
        </button>
      </EnTete>

      <MessageErreur>{erreur}</MessageErreur>

      <div className="grid gap-5 xl:grid-cols-[minmax(0,1.35fr)_minmax(0,1fr)]">
        {/* Vidéo, entourée de la couleur de l'état */}
        <Card index={0} survol={false} className={`p-3 ring-8 transition-shadow ${actif ? etat.anneau : 'ring-transparent'}`}>
          <div className="relative aspect-[4/3] overflow-hidden rounded-2xl bg-encre">
            <video ref={video} autoPlay playsInline muted className={`h-full w-full object-cover ${actif ? '' : 'opacity-0'}`} />
            <canvas ref={toile} hidden />
            {!actif && (
              <div className="absolute inset-0 grid place-items-center text-center text-white/70">
                <div>
                  <Camera className="mx-auto size-10" aria-hidden="true" />
                  <p className="mt-3 text-sm">Caméra éteinte</p>
                </div>
              </div>
            )}
            <AnimatePresence>
              {actif && res?.alerte?.etat === 'alerte' && (
                <motion.div
                  initial={{ opacity: 0, y: 20 }}
                  animate={{ opacity: 1, y: 0 }}
                  exit={{ opacity: 0 }}
                  className="absolute inset-x-4 bottom-4 rounded-2xl bg-rose/95 px-5 py-4 text-center font-bold text-encre shadow-xl"
                  role="alert"
                >
                  ATTENTION À LA ROUTE — {NOMS[res.alerte.classe_dominante]}
                </motion.div>
              )}
            </AnimatePresence>
          </div>
        </Card>

        <div className="space-y-5">
          {/* État de la logique d'alerte */}
          <Card index={1} survol={false} fond={actif ? etat.classe : 'bg-white'}>
            <p className="text-xs font-semibold tracking-wider text-encre/60 uppercase">État de l’alerte</p>
            <p className="mt-2 text-[32px] leading-none font-bold tracking-tight">{actif ? etat.texte : '—'}</p>
            <p className="mt-1 text-sm text-encre/70">{actif ? etat.detail : 'Démarrez un trajet pour commencer'}</p>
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

          <div className="grid grid-cols-2 gap-5">
            <Card index={2} survol={false}>
              <Timer className="size-5 text-gris" aria-hidden="true" />
              <p className="mt-3 text-2xl font-bold tracking-tight">{duree(secondes)}</p>
              <p className="text-xs text-gris">durée du trajet</p>
            </Card>
            <Card index={3} survol={false}>
              <BellRing className="size-5 text-gris" aria-hidden="true" />
              <p className="mt-3 text-2xl font-bold tracking-tight">{alertes.length}</p>
              <p className="text-xs text-gris">alerte(s) pendant ce trajet</p>
            </Card>
          </div>

          <Card index={4} survol={false}>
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
