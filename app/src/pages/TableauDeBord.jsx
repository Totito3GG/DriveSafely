// =====================================================================
// Page /tableau-de-bord : bannière + 4 indicateurs + alertes par comportement
// et par jour ; à droite : modèle actif et dernières alertes
// =====================================================================

import { motion } from 'framer-motion'
import { BellRing, BrainCircuit, Clock, Gauge, Play, Route, ScanSearch } from 'lucide-react'
import { useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import { api } from '../api.js'
import zellige from '../assets/zellige.jpg'
import { MessageErreur } from '../components/CadreAuth.jsx'
import Card from '../components/Card.jsx'
import Skeleton from '../components/Skeleton.jsx'
import { useAuth } from '../context/AuthContext.jsx'
import { COULEUR_GRAVITE, GRAVITE, NOMS, date, heure, nombre, pourcent } from '../outils.js'

const GRAND_CHIFFRE = 'text-[clamp(26px,2.6vw,40px)] leading-none font-bold tracking-tight'

function Indicateur({ index, titre, Icone, couleur, valeur, detail, chargement }) {
  return (
    <Card index={index}>
      <div className="flex items-center justify-between">
        <h2 className="text-sm font-medium text-gris">{titre}</h2>
        <span className={`grid size-9 place-items-center rounded-full ${couleur}`}>
          <Icone className="size-4" aria-hidden="true" />
        </span>
      </div>
      {chargement ? (
        <Skeleton className="mt-6 h-10 w-3/4" />
      ) : (
        <p className={`mt-6 ${GRAND_CHIFFRE}`}>{valeur}</p>
      )}
      <p className="mt-2 text-xs text-gris">{detail}</p>
    </Card>
  )
}

function derniersJours() {
  return Array.from({ length: 7 }, (_, i) => {
    const d = new Date()
    d.setDate(d.getDate() - (6 - i))
    return d.toISOString().slice(0, 10)
  })
}

export default function TableauDeBord() {
  const { utilisateur } = useAuth()
  const [stats, setStats] = useState(null)
  const [modele, setModele] = useState(null)
  const [erreur, setErreur] = useState('')

  useEffect(() => {
    api.statistiques().then(setStats).catch((e) => setErreur(e.message))
    api.modele().then(setModele).catch(() => setModele({ resume: [] }))
  }, [])

  const chargement = stats === null
  const parClasse = Object.entries(stats?.alertes_par_classe || {}).sort((a, b) => b[1] - a[1])
  const maxClasse = Math.max(1, ...parClasse.map(([, n]) => n))
  const jours = derniersJours()
  const maxJour = Math.max(1, ...jours.map((j) => stats?.alertes_par_jour?.[j] || 0))
  const actif = modele?.actif
  const scoreTest = modele?.resume?.find((r) => r.dossier === actif?.dossier && r.jeu === 'test')
  const prenom = utilisateur.nom.split(/\s+/)[0]

  return (
    <div className="grid gap-5 xl:grid-cols-[minmax(0,1fr)_340px]">
      <div className="space-y-5">
        {/* Bannière */}
        <motion.section
          initial={{ opacity: 0, y: 16 }}
          animate={{ opacity: 1, y: 0 }}
          className="relative overflow-hidden rounded-3xl bg-lavande p-7 md:p-8"
        >
          <img src={zellige} alt="" className="absolute top-0 right-0 hidden h-full w-2/5 object-cover opacity-60 md:block [mask-image:linear-gradient(to_left,black,transparent)]" />
          <div className="relative max-w-xl">
            <h1 className="text-[clamp(24px,2.4vw,34px)] leading-tight font-bold tracking-tight">
              Bonjour {prenom}, gardez les yeux sur la route
            </h1>
            <p className="mt-2 text-sm text-encre/70">
              DriveSafely reconnaît 10 comportements et ne vous alerte que si une distraction dure : lissage,
              hystérésis et durée minimale selon la gravité.
            </p>
            <div className="mt-5 flex flex-wrap gap-3">
              <Link to="/conduite" className="inline-flex items-center gap-2 rounded-full bg-encre py-2 pr-5 pl-2 text-sm font-semibold text-white transition hover:bg-black">
                <span className="grid size-7 place-items-center rounded-full bg-white/15"><Play className="size-4" aria-hidden="true" /></span>
                Démarrer un trajet
              </Link>
              <Link to="/analyser" className="inline-flex items-center gap-2 rounded-full bg-white/80 py-2 pr-5 pl-2 text-sm font-semibold transition hover:bg-white">
                <span className="grid size-7 place-items-center rounded-full bg-fond"><ScanSearch className="size-4" aria-hidden="true" /></span>
                Analyser une image
              </Link>
            </div>
          </div>
        </motion.section>

        <MessageErreur>{erreur}</MessageErreur>

        {/* Indicateurs */}
        <div className="grid gap-5 sm:grid-cols-2 lg:grid-cols-4">
          <Indicateur index={1} titre="Trajets" Icone={Route} couleur="bg-lavande" chargement={chargement}
            valeur={nombre(stats?.trajets || 0)} detail={`${nombre(stats?.analyses || 0)} image(s) analysée(s)`} />
          <Indicateur index={2} titre="Temps de conduite" Icone={Clock} couleur="bg-bleu" chargement={chargement}
            valeur={`${nombre(stats?.minutes_conduite || 0, 1)} min`} detail={`dont ${nombre(stats?.minutes_distraites || 0, 1)} min hors calme`} />
          <Indicateur index={3} titre="Alertes" Icone={BellRing} couleur="bg-rose" chargement={chargement}
            valeur={nombre(stats?.alertes || 0)} detail="distractions qui ont duré" />
          <Indicateur index={4} titre="Alertes par heure" Icone={Gauge} couleur="bg-menthe" chargement={chargement}
            valeur={nombre(stats?.alertes_par_heure || 0, 1)} detail="sur tous vos trajets" />
        </div>

        <div className="grid gap-5 lg:grid-cols-2">
          {/* Alertes par comportement */}
          <Card index={5} survol={false}>
            <h2 className="text-base font-semibold tracking-tight">Alertes par comportement</h2>
            <p className="mt-1 text-xs text-gris">Distraction dominante au moment de l’alerte</p>
            {chargement ? (
              <Skeleton className="mt-5 h-40" />
            ) : parClasse.length === 0 ? (
              <p className="mt-6 text-sm text-gris">Aucune alerte pour l’instant. Démarrez un trajet pour commencer.</p>
            ) : (
              <ul className="mt-5 space-y-3">
                {parClasse.map(([code, n]) => (
                  <li key={code} className="grid grid-cols-[minmax(0,170px)_1fr_32px] items-center gap-3 text-sm">
                    <span className="truncate"><b>{code}</b> <span className="text-gris">{NOMS[code]}</span></span>
                    <span className="h-2.5 overflow-hidden rounded-full bg-fond">
                      <span className="block h-full rounded-full bg-violet" style={{ width: `${(n / maxClasse) * 100}%` }} />
                    </span>
                    <span className="text-right tabular-nums">{n}</span>
                  </li>
                ))}
              </ul>
            )}
          </Card>

          {/* Alertes des 7 derniers jours */}
          <Card index={6} survol={false}>
            <h2 className="text-base font-semibold tracking-tight">Alertes des 7 derniers jours</h2>
            <p className="mt-1 text-xs text-gris">Nombre d’alertes par jour</p>
            <div className="mt-5 flex h-44 items-end gap-3" role="img" aria-label="Alertes par jour sur 7 jours">
              {jours.map((j, i) => {
                const n = stats?.alertes_par_jour?.[j] || 0
                return (
                  <div key={j} className="flex flex-1 flex-col items-center gap-2">
                    <span className="text-xs text-gris tabular-nums">{n || ''}</span>
                    <motion.div
                      initial={{ height: 0 }}
                      animate={{ height: `${Math.max(6, (n / maxJour) * 120)}px` }}
                      transition={{ duration: 0.5, delay: i * 0.04 }}
                      className={`w-full rounded-xl ${i === 6 ? 'bg-encre' : n ? 'bg-accent' : 'bg-fond'}`}
                    />
                    <span className="text-[11px] text-gris">{new Date(j).toLocaleDateString('fr-FR', { weekday: 'short' })}</span>
                  </div>
                )
              })}
            </div>
          </Card>
        </div>
      </div>

      {/* Colonne de droite */}
      <div className="space-y-5">
        <Card index={7} fond="bg-encre text-white" survol={false}>
          <div className="flex items-center gap-3">
            <span className="grid size-10 place-items-center rounded-2xl bg-white/10 text-actif"><BrainCircuit className="size-5" aria-hidden="true" /></span>
            <div>
              <p className="text-xs text-white/60">Modèle actif</p>
              <p className="font-semibold">{actif ? actif.dossier : 'aucun modèle entraîné'}</p>
            </div>
          </div>
          <dl className="mt-5 grid grid-cols-2 gap-3 text-sm">
            <div className="rounded-2xl bg-white/10 p-3"><dt className="text-xs text-white/60">F1 macro (test)</dt><dd className="mt-1 text-lg font-bold">{scoreTest ? pourcent(scoreTest.f1_macro, 1) : '—'}</dd></div>
            <div className="rounded-2xl bg-white/10 p-3"><dt className="text-xs text-white/60">Prétraitement</dt><dd className="mt-1 text-lg font-bold">{actif?.variante || '—'}</dd></div>
          </dl>
          <Link to="/modele" className="mt-4 inline-block text-sm font-semibold text-actif underline-offset-4 hover:underline">Voir les résultats du modèle</Link>
        </Card>

        <Card index={8} survol={false}>
          <h2 className="text-base font-semibold tracking-tight">Dernières alertes</h2>
          {chargement ? (
            <Skeleton className="mt-4 h-32" />
          ) : stats.dernieres_alertes.length === 0 ? (
            <p className="mt-4 text-sm text-gris">Rien à signaler.</p>
          ) : (
            <ul className="mt-4 space-y-3">
              {stats.dernieres_alertes.map((a, i) => (
                <li key={i} className="flex items-center gap-3">
                  <span className={`grid size-9 shrink-0 place-items-center rounded-xl text-xs font-bold ${COULEUR_GRAVITE[a.gravite]}`}>{a.classe}</span>
                  <div className="min-w-0">
                    <p className="truncate text-sm font-medium">{NOMS[a.classe]}</p>
                    <p className="text-xs text-gris">{date(a.moment)} · {heure(a.moment)} · gravité {GRAVITE[a.gravite]}</p>
                  </div>
                </li>
              ))}
            </ul>
          )}
        </Card>
      </div>
    </div>
  )
}
