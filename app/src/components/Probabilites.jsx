// Les 10 probabilités du modèle, triées, en barres (vert = conduite sûre)

import { motion } from 'framer-motion'
import { NOMS, pourcent } from '../outils.js'

export default function Probabilites({ probas, limite = 10 }) {
  const lignes = Object.entries(probas).sort((a, b) => b[1] - a[1]).slice(0, limite)
  return (
    <ul className="space-y-2.5">
      {lignes.map(([code, p], i) => (
        <li key={code} className="grid grid-cols-[minmax(0,180px)_1fr_56px] items-center gap-3 text-sm">
          <span className="truncate">
            <span className="mr-1.5 font-semibold">{code}</span>
            <span className="text-gris">{NOMS[code]}</span>
          </span>
          <span className="h-2.5 overflow-hidden rounded-full bg-fond">
            <motion.span
              initial={{ width: 0 }}
              animate={{ width: `${p * 100}%` }}
              transition={{ duration: 0.5, delay: i * 0.03 }}
              className={`block h-full rounded-full ${code === 'c0' ? 'bg-emerald-500' : i === 0 ? 'bg-violet' : 'bg-accent'}`}
            />
          </span>
          <span className="text-right text-gris tabular-nums">{pourcent(p, 1)}</span>
        </li>
      ))}
    </ul>
  )
}
