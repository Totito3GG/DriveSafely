// =====================================================================
// Les routes de DriveSafely (même organisation que le TP3)
// - /connexion et /inscription : publiques
// - toutes les autres : protégées (RouteProtegee), avec la barre latérale
// =====================================================================

import { AnimatePresence } from 'framer-motion'
import { Navigate, Route, Routes, useLocation, useOutlet } from 'react-router-dom'
import PageTransition from './components/PageTransition.jsx'
import RouteProtegee from './components/RouteProtegee.jsx'
import Sidebar from './components/Sidebar.jsx'
import Analyser from './pages/Analyser.jsx'
import Conduite from './pages/Conduite.jsx'
import Connexion from './pages/Connexion.jsx'
import Historique from './pages/Historique.jsx'
import Inscription from './pages/Inscription.jsx'
import Modele from './pages/Modele.jsx'
import Profil from './pages/Profil.jsx'
import TableauDeBord from './pages/TableauDeBord.jsx'

function MiseEnPage() {
  const location = useLocation()
  const page = useOutlet()
  return (
    <div className="min-h-screen">
      <Sidebar />
      <main className="mx-auto max-w-[1440px] px-4 pt-6 pb-28 md:pt-5 md:pr-6 md:pb-8 md:pl-28">
        <AnimatePresence mode="wait">
          <PageTransition key={location.pathname}>{page}</PageTransition>
        </AnimatePresence>
      </main>
    </div>
  )
}

export default function App() {
  const location = useLocation()
  const publique = ['/connexion', '/inscription'].includes(location.pathname)

  return (
    <AnimatePresence mode="wait">
      <Routes location={location} key={publique ? location.pathname : 'application'}>
        <Route path="/connexion" element={<PageTransition><Connexion /></PageTransition>} />
        <Route path="/inscription" element={<PageTransition><Inscription /></PageTransition>} />

        <Route element={<RouteProtegee><MiseEnPage /></RouteProtegee>}>
          <Route path="/tableau-de-bord" element={<TableauDeBord />} />
          <Route path="/conduite" element={<Conduite />} />
          <Route path="/analyser" element={<Analyser />} />
          <Route path="/historique" element={<Historique />} />
          <Route path="/modele" element={<Modele />} />
          <Route path="/profil" element={<Profil />} />
        </Route>

        <Route path="*" element={<Navigate to="/tableau-de-bord" replace />} />
      </Routes>
    </AnimatePresence>
  )
}
