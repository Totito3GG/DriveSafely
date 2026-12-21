// =====================================================================
// Barre latérale : pilule noire flottante (en bas de l'écran sur mobile)
// - élément actif : cercle lavande qui glisse d'un lien à l'autre (layoutId)
// - au survol / focus clavier : info-bulle noire à droite de l'icône
// =====================================================================

import { motion } from 'framer-motion'
import { BrainCircuit, CarFront, History, LayoutGrid, LogOut, ScanSearch, UserRound, Video } from 'lucide-react'
import { Link, NavLink } from 'react-router-dom'
import { useAuth } from '../context/AuthContext.jsx'

const LIENS = [
  { vers: '/tableau-de-bord', texte: 'Tableau de bord', Icone: LayoutGrid },
  { vers: '/conduite', texte: 'Conduite en direct', Icone: Video },
  { vers: '/analyser', texte: 'Analyser une image', Icone: ScanSearch },
  { vers: '/historique', texte: 'Historique', Icone: History },
  { vers: '/modele', texte: 'Le modèle', Icone: BrainCircuit },
  { vers: '/profil', texte: 'Profil', Icone: UserRound },
]

// Info-bulle (visible seulement sur grand écran ; le texte est déjà dans aria-label)
function InfoBulle({ texte }) {
  return (
    <span
      aria-hidden="true"
      className="pointer-events-none absolute top-1/2 left-full ml-5 hidden -translate-x-1 -translate-y-1/2 rounded-full bg-encre px-3 py-1.5 text-xs font-medium whitespace-nowrap text-white opacity-0 shadow-lg transition duration-200 group-focus-within:translate-x-0 group-focus-within:opacity-100 group-hover:translate-x-0 group-hover:opacity-100 md:block"
    >
      {texte}
    </span>
  )
}

export default function Sidebar() {
  const { deconnexion } = useAuth()

  return (
    <nav
      aria-label="Navigation principale"
      className="fixed inset-x-3 bottom-3 z-40 flex h-16 items-center gap-1 rounded-full bg-encre px-2 shadow-xl md:inset-x-auto md:top-4 md:bottom-4 md:left-4 md:h-auto md:w-16 md:flex-col md:px-0 md:py-5"
    >
      {/* Logo (grand écran uniquement) */}
      <Link
        to="/tableau-de-bord"
        aria-label="Accueil : tableau de bord"
        className="hidden size-10 place-items-center rounded-2xl bg-white/10 text-actif md:grid"
      >
        <CarFront className="size-5" aria-hidden="true" />
      </Link>

      {/* Liens des pages, au milieu */}
      <ul className="flex flex-1 items-center justify-around md:flex-col md:justify-center md:gap-3">
        {LIENS.map(({ vers, texte, Icone }) => (
          <li key={vers} className="group relative">
            <NavLink
              to={vers}
              aria-label={texte}
              className={({ isActive }) =>
                `relative grid size-11 place-items-center rounded-full transition-colors ${
                  isActive ? 'text-encre' : 'text-white/60 hover:text-white'
                }`
              }
            >
              {({ isActive }) => (
                <>
                  {isActive && (
                    <>
                      {/* Cercle lavande partagé : framer-motion l'anime d'un lien à l'autre */}
                      <motion.span
                        layoutId="lien-actif"
                        className="absolute inset-0 rounded-full bg-actif"
                        transition={{ type: 'spring', stiffness: 420, damping: 34 }}
                      />
                      {/* Petite encoche noire collée à droite de la pilule (comme sur les captures) */}
                      <motion.span
                        layoutId="encoche"
                        className="absolute top-1/2 -right-4 hidden h-3.5 w-1.5 -translate-y-1/2 rounded-r-full bg-encre md:block"
                        transition={{ type: 'spring', stiffness: 420, damping: 34 }}
                      />
                    </>
                  )}
                  <Icone className="relative size-5" aria-hidden="true" />
                </>
              )}
            </NavLink>
            <InfoBulle texte={texte} />
          </li>
        ))}
      </ul>

      {/* Déconnexion, tout en bas */}
      <div className="group relative">
        <button
          type="button"
          onClick={deconnexion}
          aria-label="Se déconnecter"
          className="grid size-11 cursor-pointer place-items-center rounded-full text-white/60 transition-colors hover:bg-white/10 hover:text-white"
        >
          <LogOut className="size-5" aria-hidden="true" />
        </button>
        <InfoBulle texte="Se déconnecter" />
      </div>
    </nav>
  )
}
