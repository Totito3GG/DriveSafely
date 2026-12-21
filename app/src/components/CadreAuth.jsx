// =====================================================================
// Cadre commun aux pages Connexion et Inscription :
// carte blanche (formulaire) + panneau décoratif zellige
// =====================================================================

import { CarFront, CircleAlert, Eye, EyeOff } from 'lucide-react'
import { useId, useState } from 'react'
import zellige from '../assets/zellige.jpg'

export default function CadreAuth({ titre, sousTitre, children }) {
  return (
    <div className="grid min-h-screen place-items-center p-4">
      <div className="grid w-full max-w-5xl overflow-hidden rounded-[28px] bg-white shadow-[0_20px_60px_rgba(20,18,24,0.08)] md:grid-cols-[1fr_1.05fr]">
        {/* Bandeau zellige sur mobile */}
        <div className="relative h-24 md:hidden">
          <img src={zellige} alt="" className="absolute inset-0 h-full w-full object-cover" />
          <div className="absolute inset-0 bg-linear-to-r from-lavande/80 to-accent/40" />
        </div>

        {/* Formulaire */}
        <div className="flex flex-col justify-center p-7 sm:p-10 md:p-12">
          <div className="mb-8 flex items-center gap-3">
            <span className="grid size-10 place-items-center rounded-2xl bg-encre text-actif">
              <CarFront className="size-5" aria-hidden="true" />
            </span>
            <span className="text-sm font-semibold tracking-tight">DriveSafely</span>
          </div>
          <h1 className="text-[28px] leading-tight font-bold tracking-tight">{titre}</h1>
          <p className="mt-2 mb-7 text-sm text-gris">{sousTitre}</p>
          {children}
        </div>

        {/* Panneau décoratif zellige (grand écran) */}
        <div className="relative m-3 hidden min-h-[560px] overflow-hidden rounded-3xl md:block">
          <img src={zellige} alt="" className="absolute inset-0 h-full w-full object-cover" />
          {/* Voile lavande par-dessus le zellige */}
          <div className="absolute inset-0 bg-linear-to-br from-lavande/75 via-accent/35 to-encre/45" />
          <div className="absolute right-6 bottom-6 left-6 rounded-2xl bg-white/85 p-5 backdrop-blur-md">
            <p className="text-xs font-semibold tracking-wider text-violet uppercase">State Farm · 26 conducteurs</p>
            <p className="mt-1 text-lg leading-snug font-bold tracking-tight">
              Gardez les yeux sur la route : DriveSafely vous alerte au bon moment.
            </p>
            <p className="mt-2 text-sm text-gris">CNN pré-entraîné · alerte avec hystérésis · aucune image stockée</p>
          </div>
        </div>
      </div>
    </div>
  )
}

// Champ de formulaire : <label> relié à l'<input> + message d'erreur éventuel
// type="password" : ajoute un bouton pour afficher / masquer le mot de passe
export function ChampAuth({ label, type = 'text', erreur, aide, ...props }) {
  const id = useId()
  const [visible, setVisible] = useState(false)
  const motDePasse = type === 'password'

  return (
    <div className="mb-4">
      <label htmlFor={id} className="mb-1.5 block text-sm font-medium">
        {label}
      </label>
      <div className="relative">
        <input
          id={id}
          type={motDePasse && visible ? 'text' : type}
          aria-invalid={Boolean(erreur)}
          aria-describedby={erreur || aide ? `${id}-info` : undefined}
          className={`w-full rounded-2xl border bg-fond/50 px-4 py-3 text-sm transition outline-none focus:bg-white focus:ring-4 ${
            erreur
              ? 'border-red-400 focus:ring-red-100'
              : 'border-transparent focus:border-violet focus:ring-violet/15'
          } ${motDePasse ? 'pr-12' : ''}`}
          {...props}
        />
        {motDePasse && (
          <button
            type="button"
            onClick={() => setVisible(!visible)}
            aria-label={visible ? 'Masquer le mot de passe' : 'Afficher le mot de passe'}
            className="absolute top-1/2 right-2 grid size-9 -translate-y-1/2 cursor-pointer place-items-center rounded-full text-gris hover:bg-fond"
          >
            {visible ? <EyeOff className="size-4" aria-hidden="true" /> : <Eye className="size-4" aria-hidden="true" />}
          </button>
        )}
      </div>
      {(erreur || aide) && (
        <p id={`${id}-info`} className={`mt-1.5 text-xs ${erreur ? 'text-red-600' : 'text-gris'}`}>
          {erreur || aide}
        </p>
      )}
    </div>
  )
}

// Encadré d'erreur renvoyée par l'API (lu par les lecteurs d'écran grâce à role="alert")
export function MessageErreur({ children }) {
  if (!children) return null
  return (
    <div role="alert" className="mb-4 flex items-start gap-2 rounded-2xl bg-red-50 px-4 py-3 text-sm text-red-700">
      <CircleAlert className="mt-0.5 size-4 shrink-0" aria-hidden="true" />
      <span>{children}</span>
    </div>
  )
}
