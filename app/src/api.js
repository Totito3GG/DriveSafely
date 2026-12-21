// =====================================================================
// Appels à l'API FastAPI de DriveSafely (même logique que le TP3)
// - ajoute automatiquement "Authorization: Bearer <jeton>"
// - sur 401 : efface le jeton et renvoie vers /connexion
// - envoie les images en multipart/form-data (jamais stockées par l'API)
// =====================================================================

const URL_API = import.meta.env.VITE_API_URL || 'http://127.0.0.1:8000'
const CLE_JETON = 'jeton'

export function lireJeton() {
  return localStorage.getItem(CLE_JETON)
}
export function enregistrerJeton(jeton) {
  localStorage.setItem(CLE_JETON, jeton)
}
export function effacerJeton() {
  localStorage.removeItem(CLE_JETON)
}
export function urlFigure(nom) {
  return `${URL_API}/api/figures/${nom}`
}

const NOMS_CHAMPS = { nom: 'Nom', email: 'Email', mot_de_passe: 'Mot de passe' }

function traduireErreur(erreur) {
  const ctx = erreur.ctx || {}
  switch (erreur.type) {
    case 'missing':
      return 'champ obligatoire'
    case 'string_too_short':
      return `au moins ${ctx.min_length} caractères`
    case 'string_too_long':
      return `au plus ${ctx.max_length} caractères`
    case 'string_pattern_mismatch':
      return 'format invalide'
    default:
      return erreur.msg
  }
}

function messageErreur(donnees, statut) {
  const detail = donnees?.detail
  if (typeof detail === 'string') return detail
  if (Array.isArray(detail)) {
    return detail
      .map((e) => {
        const champ = e.loc?.[e.loc.length - 1]
        return `${NOMS_CHAMPS[champ] || champ} : ${traduireErreur(e)}`
      })
      .join(' · ')
  }
  return `Erreur inattendue de l'API (code ${statut}).`
}

async function requete(chemin, { methode = 'GET', corps, fichier, avecJeton = true } = {}) {
  const entetes = {}
  let body
  if (fichier) {
    body = new FormData()
    body.append('image', fichier, 'image.jpg')
  } else if (corps !== undefined) {
    entetes['Content-Type'] = 'application/json'
    body = JSON.stringify(corps)
  }
  const jeton = lireJeton()
  if (avecJeton && jeton) entetes.Authorization = `Bearer ${jeton}`

  let reponse
  try {
    reponse = await fetch(URL_API + chemin, { method: methode, headers: entetes, body })
  } catch {
    throw new Error("Impossible de joindre l'API. Vérifiez qu'elle tourne : uvicorn api:app --app-dir src --port 8000")
  }
  const donnees = await reponse.json().catch(() => null)

  if (reponse.status === 401 && avecJeton) {
    effacerJeton()
    if (window.location.pathname !== '/connexion') window.location.assign('/connexion')
    throw new Error('Session expirée : veuillez vous reconnecter.')
  }
  if (!reponse.ok) throw new Error(messageErreur(donnees, reponse.status))
  return donnees
}

export const api = {
  sante: () => requete('/api/sante', { avecJeton: false }),
  classes: () => requete('/api/classes', { avecJeton: false }),
  inscription: (nom, email, mot_de_passe) =>
    requete('/api/auth/inscription', { methode: 'POST', corps: { nom, email, mot_de_passe }, avecJeton: false }),
  connexion: (email, mot_de_passe) =>
    requete('/api/auth/connexion', { methode: 'POST', corps: { email, mot_de_passe }, avecJeton: false }),
  moi: () => requete('/api/auth/moi'),
  predire: (fichier, explication = true) =>
    requete(`/api/predire?explication=${explication}`, { methode: 'POST', fichier }),
  imageFlux: (session, fichier) => requete(`/api/flux/${session}/image`, { methode: 'POST', fichier }),
  terminerFlux: (session) => requete(`/api/flux/${session}/terminer`, { methode: 'POST' }),
  simulation: (dureeS = 60) => requete(`/api/simulation?duree_s=${dureeS}`),
  imageSimulation: async (classe, image) => {
    const reponse = await fetch(`${URL_API}/api/simulation/image/${classe}/${image}`, {
      headers: { Authorization: `Bearer ${lireJeton()}` },
    })
    if (!reponse.ok) throw new Error('Image de simulation introuvable.')
    return reponse.blob()
  },
  statistiques: () => requete('/api/statistiques'),
  historique: () => requete('/api/historique'),
  effacerHistorique: () => requete('/api/historique', { methode: 'DELETE' }),
  modele: () => requete('/api/modele'),
}
