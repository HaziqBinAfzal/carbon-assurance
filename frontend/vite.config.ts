import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'
import tailwindcss from '@tailwindcss/vite'

export default defineConfig({
  plugins: [react(), tailwindcss()],
  server: {
    host: '127.0.0.1',
    port: 18080,
    strictPort: true,
    proxy: {
      '/api': 'http://127.0.0.1:18081',
      '/health': 'http://127.0.0.1:18081',
      '/ready': 'http://127.0.0.1:18081',
    },
  },
})
