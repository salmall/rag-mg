// vite.config.js — settings for Vite, the tool that runs the dev server and builds the app.
// The proxy lets the page (port 5173) call /api/... and have Vite forward it to
// Flask on port 5000, so the frontend code uses the same URLs in dev and production.

import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'

export default defineConfig({
  plugins: [react()],
  server: {
    proxy: {
      '/api': 'http://localhost:5000',
    },
  },
})
