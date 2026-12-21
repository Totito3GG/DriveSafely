// =====================================================================
// Page /analyser : une photo -> le comportement reconnu, les 10 probabilités
// et la carte Grad-CAM (où le modèle a regardé pour décider)
// =====================================================================

import { motion } from 'framer-motion'
import { ImageUp, LoaderCircle, ScanSearch } from 'lucide-react'
import { useState } from 'react'
import { api } from '../api.js'
import { MessageErreur } from '../components/CadreAuth.jsx'
import Card from '../components/Card.jsx'
import EnTete from '../components/EnTete.jsx'
import Probabilites from '../components/Probabilites.jsx'
import { pourcent } from '../outils.js'

export default function Analyser() {
  const [apercu, setApercu] = useState(null)
  const [res, setRes] = useState(null)
  const [erreur, setErreur] = useState('')
  const [envoi, setEnvoi] = useState(false)
  const [vue, setVue] = useState('photo')

  async function envoyer(fichier) {
    if (!fichier) return
    setApercu(URL.createObjectURL(fichier))
    setErreur('')
    setRes(null)
    setEnvoi(true)
    try {
      setRes(await api.predire(fichier, true))
      setVue('gradcam')
    } catch (e) {
      setErreur(e.message)
    } finally {
      setEnvoi(false)
    }
  }

  const sur = res?.classe === 'c0'

  return (
    <>
      <EnTete titre="Analyser une image" sousTitre="JPEG ou PNG, 2 Mo maximum. L’image est analysée en mémoire et n’est jamais enregistrée." />
      <MessageErreur>{erreur}</MessageErreur>

      <div className="grid gap-5 lg:grid-cols-[minmax(0,1fr)_minmax(0,1fr)]">
        <Card index={0} survol={false}>
          <label className="group grid min-h-[360px] cursor-pointer place-items-center overflow-hidden rounded-2xl border-2 border-dashed border-black/10 bg-fond/50 text-center transition hover:border-violet">
            <input type="file" accept="image/jpeg,image/png" className="sr-only" onChange={(e) => envoyer(e.target.files[0])} />
            {apercu ? (
              <img
                src={vue === 'gradcam' && res?.gradcam ? res.gradcam : apercu}
                alt={vue === 'gradcam' ? 'Carte Grad-CAM superposée à l’image' : 'Image envoyée'}
                className="max-h-[420px] w-full object-contain"
              />
            ) : (
              <div className="p-8 text-gris">
                <ImageUp className="mx-auto size-10" aria-hidden="true" />
                <p className="mt-3 text-sm font-medium text-encre">Choisir une image de conducteur</p>
                <p className="mt-1 text-xs">Vue latérale, comme une caméra embarquée</p>
              </div>
            )}
          </label>
          {res?.gradcam && (
            <div className="mt-4 inline-flex rounded-full bg-fond p-1 text-sm" role="tablist" aria-label="Vue de l’image">
              {[['photo', 'Photo'], ['gradcam', 'Où regarde le modèle (Grad-CAM)']].map(([cle, texte]) => (
                <button key={cle} type="button" role="tab" aria-selected={vue === cle} onClick={() => setVue(cle)}
                  className={`cursor-pointer rounded-full px-4 py-1.5 transition ${vue === cle ? 'bg-encre text-white' : 'text-gris hover:text-encre'}`}>
                  {texte}
                </button>
              ))}
            </div>
          )}
        </Card>

        <div className="space-y-5">
          {envoi && (
            <Card index={1} survol={false} className="flex items-center gap-3 text-sm text-gris">
              <LoaderCircle className="size-5 animate-spin" aria-hidden="true" /> Analyse en cours…
            </Card>
          )}
          {res && (
            <>
              <motion.div initial={{ opacity: 0, y: 12 }} animate={{ opacity: 1, y: 0 }}
                className={`rounded-3xl p-6 ${sur ? 'bg-menthe' : 'bg-rose'}`}>
                <p className="text-xs font-semibold tracking-wider text-encre/60 uppercase">Comportement reconnu</p>
                <p className="mt-2 text-[30px] leading-tight font-bold tracking-tight">{res.classe} · {res.nom}</p>
                <div className="mt-4 flex flex-wrap gap-2 text-sm">
                  <span className="rounded-full bg-white/70 px-3 py-1">Confiance {pourcent(res.confiance, 1)}</span>
                  <span className="rounded-full bg-white/70 px-3 py-1">p(distraction) = 1 − P(c0) = {pourcent(res.p_distraction, 1)}</span>
                  <span className="rounded-full bg-white/70 px-3 py-1">{res.temps_ms} ms</span>
                </div>
              </motion.div>
              <Card index={2} survol={false}>
                <h2 className="mb-4 text-base font-semibold tracking-tight">Les 10 probabilités</h2>
                <Probabilites probas={res.probas} />
                <p className="mt-4 text-xs text-gris">Modèle {res.modele} · prétraitement « {res.variante} »</p>
              </Card>
            </>
          )}
          {!res && !envoi && (
            <Card index={1} survol={false}>
              <ScanSearch className="size-6 text-gris" aria-hidden="true" />
              <p className="mt-3 text-sm text-gris">
                Le modèle renvoie les 10 probabilités P(c0) … P(c9). La carte Grad-CAM colore en rouge les zones qui ont
                le plus pesé dans la décision : mains, téléphone, gobelet, tête.
              </p>
            </Card>
          )}
        </div>
      </div>
    </>
  )
}
