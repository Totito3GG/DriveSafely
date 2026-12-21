// =====================================================================
// Page /historique : trajets (durée, temps hors calme, alertes) et images analysées
// Seuls des nombres sont enregistrés : jamais les images.
// =====================================================================

import { Route, ScanSearch, Trash2 } from 'lucide-react'
import { useEffect, useState } from 'react'
import { api } from '../api.js'
import { MessageErreur } from '../components/CadreAuth.jsx'
import Card from '../components/Card.jsx'
import EnTete from '../components/EnTete.jsx'
import Skeleton from '../components/Skeleton.jsx'
import { NOMS, date, duree, heure, pourcent } from '../outils.js'

export default function Historique() {
  const [donnees, setDonnees] = useState(null)
  const [erreur, setErreur] = useState('')
  const [onglet, setOnglet] = useState('trajets')

  useEffect(() => {
    api.historique().then(setDonnees).catch((e) => setErreur(e.message))
  }, [])

  async function effacer() {
    if (!window.confirm('Effacer tout votre historique ? Cette action est définitive.')) return
    try {
      await api.effacerHistorique()
      setDonnees({ trajets: [], analyses: [] })
    } catch (e) {
      setErreur(e.message)
    }
  }

  const trajets = donnees?.trajets || []
  const analyses = donnees?.analyses || []

  return (
    <>
      <EnTete titre="Historique" sousTitre="Vos trajets et vos analyses. Aucune image n’est conservée, seulement les résultats.">
        <button type="button" onClick={effacer} disabled={!trajets.length && !analyses.length}
          className="inline-flex cursor-pointer items-center gap-2 rounded-full bg-white px-4 py-2 text-sm font-semibold transition hover:bg-red-50 hover:text-red-700 disabled:cursor-not-allowed disabled:opacity-40">
          <Trash2 className="size-4" aria-hidden="true" /> Tout effacer
        </button>
      </EnTete>
      <MessageErreur>{erreur}</MessageErreur>

      <div className="mb-5 inline-flex rounded-full bg-white p-1 text-sm" role="tablist">
        {[['trajets', `Trajets (${trajets.length})`, Route], ['analyses', `Images analysées (${analyses.length})`, ScanSearch]].map(([cle, texte, Icone]) => (
          <button key={cle} type="button" role="tab" aria-selected={onglet === cle} onClick={() => setOnglet(cle)}
            className={`inline-flex cursor-pointer items-center gap-2 rounded-full px-4 py-2 transition ${onglet === cle ? 'bg-encre text-white' : 'text-gris hover:text-encre'}`}>
            <Icone className="size-4" aria-hidden="true" /> {texte}
          </button>
        ))}
      </div>

      <Card index={0} survol={false} className="overflow-x-auto p-0">
        {donnees === null ? (
          <div className="space-y-3 p-5"><Skeleton className="h-10" /><Skeleton className="h-10" /><Skeleton className="h-10" /></div>
        ) : onglet === 'trajets' ? (
          trajets.length === 0 ? <p className="p-6 text-sm text-gris">Aucun trajet pour l’instant.</p> : (
            <table className="w-full text-sm">
              <thead className="text-left text-xs text-gris"><tr className="border-b border-black/5">
                <th className="px-5 py-3 font-medium">Date</th><th className="px-5 py-3 font-medium">Durée</th>
                <th className="px-5 py-3 font-medium">Temps hors calme</th><th className="px-5 py-3 font-medium">Alertes</th>
                <th className="px-5 py-3 font-medium">Alertes par heure</th></tr></thead>
              <tbody>
                {trajets.map((t) => {
                  const secondes = t.images / 10
                  return (
                    <tr key={t.id} className="border-b border-black/5 last:border-0">
                      <td className="px-5 py-3">{date(t.debut)} · {heure(t.debut)}</td>
                      <td className="px-5 py-3 tabular-nums">{duree(secondes)}</td>
                      <td className="px-5 py-3 tabular-nums">{t.images ? pourcent(t.images_distraites / t.images) : '—'}</td>
                      <td className="px-5 py-3"><span className={`rounded-full px-2.5 py-1 text-xs font-semibold ${t.alertes ? 'bg-rose' : 'bg-menthe'}`}>{t.alertes}</span></td>
                      <td className="px-5 py-3 tabular-nums">{secondes > 0 ? (t.alertes / (secondes / 3600)).toLocaleString('fr-FR', { maximumFractionDigits: 1 }) : '—'}</td>
                    </tr>
                  )
                })}
              </tbody>
            </table>
          )
        ) : analyses.length === 0 ? <p className="p-6 text-sm text-gris">Aucune image analysée pour l’instant.</p> : (
          <table className="w-full text-sm">
            <thead className="text-left text-xs text-gris"><tr className="border-b border-black/5">
              <th className="px-5 py-3 font-medium">Date</th><th className="px-5 py-3 font-medium">Comportement</th>
              <th className="px-5 py-3 font-medium">Confiance</th><th className="px-5 py-3 font-medium">p(distraction)</th>
              <th className="px-5 py-3 font-medium">Modèle</th></tr></thead>
            <tbody>
              {analyses.map((a) => (
                <tr key={a.id} className="border-b border-black/5 last:border-0">
                  <td className="px-5 py-3">{date(a.cree_le)} · {heure(a.cree_le)}</td>
                  <td className="px-5 py-3"><span className={`mr-2 rounded-lg px-2 py-0.5 text-xs font-bold ${a.classe === 'c0' ? 'bg-menthe' : 'bg-rose'}`}>{a.classe}</span>{NOMS[a.classe]}</td>
                  <td className="px-5 py-3 tabular-nums">{pourcent(a.confiance, 1)}</td>
                  <td className="px-5 py-3 tabular-nums">{pourcent(a.p_distraction, 1)}</td>
                  <td className="px-5 py-3 text-gris">{a.modele} · {a.temps_ms} ms</td>
                </tr>
              ))}
            </tbody>
          </table>
        )}
      </Card>
    </>
  )
}
