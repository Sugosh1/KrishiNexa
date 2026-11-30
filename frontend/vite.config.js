import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'

// The FastAPI backend runs on 8001 in development; Vite proxies API, uploads and WebSockets to it.
const API = process.env.VITE_API_PROXY || 'http://127.0.0.1:8001'

export default defineConfig({
  plugins: [react()],
  server: {
    host: true,
    port: 5173,
    proxy: {
      '/api': { target: API, ws: true, changeOrigin: true },
      '/uploads': { target: API, changeOrigin: true },
    },
  },
  build: { chunkSizeWarningLimit: 900 },
})
