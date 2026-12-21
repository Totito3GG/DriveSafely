// Titre de page + sous-titre (+ éléments à droite)
export default function EnTete({ titre, sousTitre, children }) {
  return (
    <header className="mb-6 flex flex-wrap items-end justify-between gap-4">
      <div>
        <h1 className="text-[28px] leading-tight font-bold tracking-tight">{titre}</h1>
        {sousTitre && <p className="mt-1 text-sm text-gris">{sousTitre}</p>}
      </div>
      {children}
    </header>
  )
}
