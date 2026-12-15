import vue from '@vitejs/plugin-vue'
import { defineConfig } from 'vite'

// Backend target for the dev proxy. Override with VITE_PROXY_TARGET when the
// API runs on a non-default port (e.g. another service already owns 8000).
const apiTarget = process.env.VITE_PROXY_TARGET ?? 'http://localhost:8000'

// https://vite.dev/config/
export default defineConfig({
  plugins: [vue()],
  server: {
    proxy: {
      '/api': apiTarget,
      '/health': apiTarget,
    },
  },
})
