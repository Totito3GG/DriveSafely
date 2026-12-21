// =====================================================================
// Page /modele : les résultats des étapes 5 à 8, lus dans resultats/ par l'API
// (comparaison des 4 CNN, étude d'ablation des techniques du cours, logique d'alerte, figures)
// =====================================================================

import { BrainCircuit, FlaskConical, ShieldAlert } from 'lucide-react'
import { useEffect, useState } from 'react'
import { api, urlFigure } from '../api.js'
import { MessageErreur } from '../components/CadreAuth.jsx'
import Card from '../components/Card.jsx'
import EnTete from '../components/EnTete.jsx'
import Skeleton from '../components/Skeleton.jsx'
import { pourcent } from '../outils.js'

const ROLES = { resnet50: 'Référence', efficientnet_b0: 'Compromis', mobilenet_v3_large: 'Temps réel', petit_cnn: 'Témoin sans transfert' }
const VARIANTES = {
  base: 'Recette de base',
  couleur: 'Gamma (ch. 4) + HSV (ch. 3)',
  contraste_y: 'Contraste étiré sur Y de YCbCr (ch. 2 + 4)',
  'contraste_y+couleur': 'Contraste Y + gamma + HSV',
  gris: 'Niveaux de gris (ch. 2)',
  sobel: 'Gradient de Sobel (ch. 4)',
}

function Barre({ valeur, fonce }) {
  return (
    <span className="block h-2.5 w-full overflow-hidden rounded-full bg-fond">
      <span className={`block h-full rounded-full ${fonce ? 'bg-encre' : 'bg-accent'}`} style={{ width: `${valeur * 100}%` }} />
    </span>
  )
}

function Section({ index, Icone, couleur, titre, detail, children }) {
  return (
    <Card index={index} survol={false}>
      <div className="mb-5 flex items-start gap-3">
        <span className={`grid size-10 shrink-0 place-items-center rounded-2xl ${couleur}`}><Icone className="size-5" aria-hidden="true" /></span>
        <div><h2 className="text-base font-semibold tracking-tight">{titre}</h2><p className="text-xs text-gris">{detail}</p></div>
      </div>
      {children}
    </Card>
  )
}

const enAttente = <p className="text-sm text-gris">En attente des résultats : lancer <code>lancer_entrainement.bat</code>.</p>

export default function Modele() {
  const [d, setD] = useState(null)
  const [erreur, setErreur] = useState('')
  useEffect(() => {
    api.modele().then(setD).catch((e) => setErreur(e.message))
  }, [])

  if (!d) return <>{erreur ? <MessageErreur>{erreur}</MessageErreur> : <Skeleton className="h-96 rounded-3xl" />}</>

  const base = d.resume.filter((r) => r.variante === 'base')
  const modeles = [...new Set(base.map((r) => r.modele))]
  const ablation = d.resume.filter((r) => r.modele === 'efficientnet_b0' && ['val', 'test'].includes(r.jeu))
  const variantes = [...new Set(ablation.map((r) => r.variante))]
    .map((v) => ({ v, val: ablation.find((r) => r.variante === v && r.jeu === 'val')?.f1_macro, test: ablation.find((r) => r.variante === v && r.jeu === 'test')?.f1_macro }))
    .sort((a, b) => (b.val || 0) - (a.val || 0))
  const seize = d.resume.find((r) => r.jeu === 'test_16bits')
  const figures = d.figures.filter((f) => f.startsWith('gradcam') || f.startsWith('etape7_confusion') || f === 'etape8_exemple_trajet.png')

  return (
    <>
      <EnTete titre="Le modèle" sousTitre={`Modèle actif : ${d.actif?.dossier || 'aucun'} · prétraitement « ${d.actif?.variante || '—'} » · alerte : α = ${d.reglages_alerte.alpha}, seuils ${d.reglages_alerte.seuil_haut} / ${d.reglages_alerte.seuil_bas}`} />

      <div className="grid gap-5 xl:grid-cols-2">
        <Section index={0} Icone={BrainCircuit} couleur="bg-lavande" titre="Les 4 CNN sur des conducteurs jamais vus" detail="F1 macro sur 10 classes · barre claire = validation, foncée = test">
          {modeles.length === 0 ? enAttente : (
            <ul className="space-y-4">
              {modeles.map((m) => {
                const val = base.find((r) => r.modele === m && r.jeu === 'val')
                const test = base.find((r) => r.modele === m && r.jeu === 'test')
                return (
                  <li key={m}>
                    <div className="mb-1.5 flex justify-between text-sm"><span><b>{m}</b> <span className="text-gris">· {ROLES[m]}</span></span>
                      <span className="tabular-nums text-gris">{pourcent(val?.f1_macro || 0, 1)} / <b className="text-encre">{pourcent(test?.f1_macro || 0, 1)}</b></span></div>
                    <div className="space-y-1"><Barre valeur={val?.f1_macro || 0} /><Barre valeur={test?.f1_macro || 0} fonce /></div>
                    <p className="mt-1 text-xs text-gris">Test binaire sûr / distrait : accuracy équilibrée {pourcent(test?.binaire_accuracy_equilibree || 0, 1)}</p>
                  </li>
                )
              })}
            </ul>
          )}
        </Section>

        <Section index={1} Icone={FlaskConical} couleur="bg-menthe" titre="Techniques du cours : étude d’ablation" detail="EfficientNet-B0, même entraînement, seul le prétraitement change · choix sur la validation">
          {variantes.length < 2 ? enAttente : (
            <table className="w-full text-sm">
              <thead className="text-left text-xs text-gris"><tr><th className="pb-2 font-medium">Prétraitement</th><th className="pb-2 text-right font-medium">Validation</th><th className="pb-2 text-right font-medium">Test</th></tr></thead>
              <tbody>
                {variantes.map(({ v, val, test }, i) => (
                  <tr key={v} className="border-t border-black/5">
                    <td className="py-2.5">{i === 0 && <span className="mr-2 rounded-full bg-encre px-2 py-0.5 text-[11px] font-semibold text-white">retenu</span>}{VARIANTES[v] || v}</td>
                    <td className="py-2.5 text-right tabular-nums">{val !== undefined ? pourcent(val, 1) : '—'}</td>
                    <td className="py-2.5 text-right tabular-nums">{test !== undefined ? pourcent(test, 1) : '—'}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          )}
          {seize && <p className="mt-4 text-xs text-gris">Quantification 16 bits (ch. 2) du modèle retenu : F1 macro test {pourcent(seize.f1_macro, 1)}, pour un fichier 2 fois plus léger.</p>}
        </Section>

        <Section index={2} Icone={ShieldAlert} couleur="bg-rose" titre="Logique d’alerte sur des trajets simulés (test)" detail="Distractions détectées, délai médian et fausses alarmes par heure">
          {d.alertes.length === 0 ? enAttente : (
            <table className="w-full text-sm">
              <thead className="text-left text-xs text-gris"><tr><th className="pb-2 font-medium">Variante</th><th className="pb-2 text-right font-medium">Détectées</th><th className="pb-2 text-right font-medium">Délai</th><th className="pb-2 text-right font-medium">Fausses al./h</th></tr></thead>
              <tbody>
                {d.alertes.map((a) => (
                  <tr key={a.variante} className={`border-t border-black/5 ${a.variante.startsWith('DriveSafely') ? 'font-semibold' : ''}`}>
                    <td className="py-2.5 pr-3">{a.variante}</td>
                    <td className="py-2.5 text-right tabular-nums">{a.detection_pct} %</td>
                    <td className="py-2.5 text-right tabular-nums">{a.delai_median_s !== '' ? `${a.delai_median_s} s` : '—'}</td>
                    <td className="py-2.5 text-right tabular-nums">{a.fausses_alarmes_par_heure}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          )}
        </Section>

        <Section index={3} Icone={BrainCircuit} couleur="bg-bleu" titre="Taille et vitesse" detail="Temps pour analyser une image · budget temps réel : 100 ms">
          {d.mesures.length === 0 ? enAttente : (
            <table className="w-full text-sm">
              <thead className="text-left text-xs text-gris"><tr><th className="pb-2 font-medium">Modèle</th><th className="pb-2 text-right font-medium">Paramètres</th><th className="pb-2 text-right font-medium">CPU</th><th className="pb-2 text-right font-medium">GPU</th></tr></thead>
              <tbody>
                {d.mesures.map((m) => (
                  <tr key={m.modele} className="border-t border-black/5">
                    <td className="py-2.5">{m.modele}</td>
                    <td className="py-2.5 text-right tabular-nums">{(m.parametres / 1e6).toLocaleString('fr-FR', { maximumFractionDigits: 1 })} M</td>
                    <td className="py-2.5 text-right tabular-nums">{m.cpu_ms} ms</td>
                    <td className="py-2.5 text-right tabular-nums">{m.gpu_ms !== '' ? `${m.gpu_ms} ms` : '—'}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          )}
        </Section>
      </div>

      {figures.length > 0 && (
        <div className="mt-5 grid gap-5 lg:grid-cols-2">
          {figures.map((f, i) => (
            <Card key={f} index={4 + i} survol={false} className="p-3">
              <img src={urlFigure(f)} alt={f} className="w-full rounded-2xl" />
              <p className="mt-2 px-2 text-xs text-gris">{f}</p>
            </Card>
          ))}
        </div>
      )}
    </>
  )
}
