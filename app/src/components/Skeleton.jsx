// Bloc gris animé affiché pendant le chargement des données (squelette)

export default function Skeleton({ className = '', style }) {
  return <div aria-hidden="true" style={style} className={`animate-pulse rounded-2xl bg-black/[0.07] ${className}`} />
}
