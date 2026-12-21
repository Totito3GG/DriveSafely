// Page /profil : nom, email, date d'inscription, nombre de trajets, déconnexion

import { Calendar, LogOut, Mail, Route, UserRound } from 'lucide-react'
import { useEffect, useState } from 'react'
import { api } from '../api.js'
import { MessageErreur } from '../components/CadreAuth.jsx'
import Card from '../components/Card.jsx'
import Skeleton from '../components/Skeleton.jsx'
import { useAuth } from '../context/AuthContext.jsx'
import { date } from '../outils.js'

export default function Profil() {
  const { utilisateur, deconnexion } = useAuth()
  const [stats, setStats] = useState(null)
  const [erreur, setErreur] = useState('')
  useEffect(() => {
    api.statistiques().then(setStats).catch((e) => setErreur(e.message))
  }, [])
  const chargement = stats === null
  const trajets = stats?.trajets || 0

  // Initiales pour l'avatar : "Yassir Drissi" -> "YD"
  const initiales = utilisateur.nom
    .split(/\s+/)
    .map((mot) => mot[0])
    .join('')
    .slice(0, 2)
    .toUpperCase()

  const lignes = [
    { Icone: UserRound, terme: 'Nom', valeur: utilisateur.nom },
    { Icone: Mail, terme: 'Email', valeur: utilisateur.email },
    // cree_le vient de GET /auth/moi (vérification du jeton par AuthContext)
    { Icone: Calendar, terme: "Date d'inscription", valeur: utilisateur.cree_le ? date(utilisateur.cree_le) : '—' },
  ]

  return (
    <>
      <header className="mb-6">
        <h1 className="text-[28px] leading-tight font-bold tracking-tight">Profil</h1>
        <p className="mt-1 text-sm text-gris">Les informations de votre compte.</p>
      </header>

      <MessageErreur>{erreur}</MessageErreur>

      <div className="grid max-w-4xl gap-5 md:grid-cols-[minmax(0,1fr)_260px]">
        <Card index={0} survol={false} className="overflow-hidden p-0">
          <div className="h-24 bg-linear-to-r from-lavande via-rose to-bleu" />
          <div className="px-6 pb-6">
            <span className="-mt-10 grid size-20 place-items-center rounded-3xl border-4 border-white bg-encre text-2xl font-bold text-actif">
              {initiales}
            </span>
            <p className="mt-3 text-xl font-bold tracking-tight">{utilisateur.nom}</p>
            <dl className="mt-5 divide-y divide-black/5">
              {lignes.map(({ Icone, terme, valeur }) => (
                <div key={terme} className="flex items-center gap-3 py-3">
                  <span className="grid size-9 shrink-0 place-items-center rounded-xl bg-fond">
                    <Icone className="size-4" aria-hidden="true" />
                  </span>
                  <dt className="w-36 shrink-0 text-sm text-gris">{terme}</dt>
                  <dd className="min-w-0 truncate text-sm font-medium">{valeur}</dd>
                </div>
              ))}
            </dl>
          </div>
        </Card>

        <div className="space-y-5">
          <Card index={1}>
            <span className="grid size-9 place-items-center rounded-full bg-lavande">
              <Route className="size-4" aria-hidden="true" />
            </span>
            {chargement ? (
              <Skeleton className="mt-5 h-10 w-1/2" />
            ) : (
              <p className="mt-5 text-[40px] leading-none font-bold tracking-tight">{trajets}</p>
            )}
            <p className="mt-2 text-sm text-gris">trajet{trajets > 1 ? 's' : ''} enregistré{trajets > 1 ? 's' : ''} · {stats?.alertes || 0} alerte(s)</p>
          </Card>

          <button
            type="button"
            onClick={deconnexion}
            className="flex w-full cursor-pointer items-center justify-center gap-2 rounded-full bg-encre px-5 py-3.5 text-sm font-semibold text-white transition hover:bg-black"
          >
            <LogOut className="size-4" aria-hidden="true" />
            Se déconnecter
          </button>
        </div>
      </div>
    </>
  )
}
