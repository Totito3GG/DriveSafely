// Carte blanche aux coins arrondis
// - apparition en cascade : chaque carte attend un peu plus que la précédente (index)
// - au survol : elle monte légèrement (y: -4), sauf si survol={false}
// - fond : couleur de la carte (blanche par défaut)

import { motion } from 'framer-motion'

export default function Card({ index = 0, survol = true, fond = 'bg-white', className = '', children, ...props }) {
  return (
    <motion.div
      initial={{ opacity: 0, y: 16 }}
      animate={{ opacity: 1, y: 0 }}
      transition={{ duration: 0.45, delay: index * 0.06, ease: [0.22, 1, 0.36, 1] }}
      whileHover={survol ? { y: -4, transition: { duration: 0.2 } } : undefined}
      className={`rounded-3xl p-5 shadow-[0_8px_30px_rgba(20,18,24,0.05)] ${fond} ${className}`}
      {...props}
    >
      {children}
    </motion.div>
  )
}
