// =====================================================================
// Constantes et petites fonctions partagées par les pages
// =====================================================================

// Les 10 comportements (mêmes noms que config/pretraitement.json)
export const NOMS = {
  c0: 'Conduite sûre',
  c1: 'SMS main droite',
  c2: 'Téléphone main droite',
  c3: 'SMS main gauche',
  c4: 'Téléphone main gauche',
  c5: 'Régler la radio',
  c6: 'Boire',
  c7: 'Objet à l’arrière',
  c8: 'Coiffure / maquillage',
  c9: 'Parler au passager',
}

// Gravité pour l'alerte (PROJECT_CONTEXT.md)
export const GRAVITE = { elevee: 'élevée', moyenne: 'moyenne', faible: 'faible' }
export const COULEUR_GRAVITE = { elevee: 'bg-rose', moyenne: 'bg-lavande', faible: 'bg-bleu' }

// États de la logique d'alerte
export const ETATS = {
  calme: { texte: 'Calme', detail: 'Conduite attentive', classe: 'bg-menthe', anneau: 'ring-menthe' },
  suspicion: { texte: 'Suspicion', detail: 'Distraction possible…', classe: 'bg-lavande', anneau: 'ring-accent' },
  alerte: { texte: 'ALERTE', detail: 'Regardez la route !', classe: 'bg-rose', anneau: 'ring-rose' },
}

export function pourcent(valeur, decimales = 0) {
  return `${(valeur * 100).toLocaleString('fr-FR', { maximumFractionDigits: decimales, minimumFractionDigits: decimales })} %`
}

export function nombre(valeur, decimales = 0) {
  return Number(valeur).toLocaleString('fr-FR', { maximumFractionDigits: decimales })
}

// Dates SQLite "AAAA-MM-JJ HH:MM:SS" (UTC) -> objet Date
function lireDate(texte) {
  return new Date(texte.replace(' ', 'T') + (texte.endsWith('Z') ? '' : 'Z'))
}
export function date(texte) {
  return lireDate(texte).toLocaleDateString('fr-FR', { day: 'numeric', month: 'short', year: 'numeric' })
}
export function heure(texte) {
  return lireDate(texte).toLocaleTimeString('fr-FR', { hour: '2-digit', minute: '2-digit' })
}
export function duree(secondes) {
  const s = Math.round(secondes)
  if (s < 60) return `${s} s`
  return `${Math.floor(s / 60)} min ${String(s % 60).padStart(2, '0')}`
}
