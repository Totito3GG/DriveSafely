// Laisse passer seulement un utilisateur connecté, sinon redirige vers /connexion

import { Navigate, useLocation } from 'react-router-dom'
import { useAuth } from '../context/AuthContext.jsx'
import Skeleton from './Skeleton.jsx'

export default function RouteProtegee({ children }) {
  const { utilisateur, verification } = useAuth()
  const location = useLocation()

  // Jeton en cours de vérification (GET /auth/moi) : squelette de la page
  if (verification) {
    return (
      <div className="min-h-screen p-4 md:pl-28" aria-busy="true" aria-label="Chargement">
        <Skeleton className="mb-6 h-40 w-full rounded-3xl" />
        <div className="grid gap-4 md:grid-cols-3">
          <Skeleton className="h-36 rounded-3xl" />
          <Skeleton className="h-36 rounded-3xl" />
          <Skeleton className="h-36 rounded-3xl" />
        </div>
      </div>
    )
  }

  // Pas connecté : on mémorise la page demandée pour y revenir après la connexion
  if (!utilisateur) {
    return <Navigate to="/connexion" replace state={{ depuis: location.pathname }} />
  }

  return children
}
