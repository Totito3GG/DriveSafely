// Point d'entrée : monte l'application React dans <div id="root">

import { MotionConfig } from 'framer-motion'
import { StrictMode } from 'react'
import { createRoot } from 'react-dom/client'
import { BrowserRouter } from 'react-router-dom'
import App from './App.jsx'
import { AuthProvider } from './context/AuthContext.jsx'
import './index.css'

createRoot(document.getElementById('root')).render(
  <StrictMode>
    {/* BrowserRouter : navigation entre pages sans recharger le navigateur */}
    <BrowserRouter>
      {/* AuthProvider : l'utilisateur connecté est accessible partout via useAuth() */}
      <AuthProvider>
        {/* reducedMotion="user" : animations réduites si le système le demande (accessibilité) */}
        <MotionConfig reducedMotion="user">
          <App />
        </MotionConfig>
      </AuthProvider>
    </BrowserRouter>
  </StrictMode>,
)
