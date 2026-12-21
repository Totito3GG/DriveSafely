import tailwindcss from '@tailwindcss/vite'
import react from '@vitejs/plugin-react'
import { defineConfig } from 'vite'

// Même configuration que le TP3 : React + Tailwind CSS 4
export default defineConfig({
  plugins: [react(), tailwindcss()],
  server: { port: 5173 },
})
