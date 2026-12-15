import react from '@vitejs/plugin-react'
import { defineConfig } from 'vite'

export default defineConfig({
  build: {
    rollupOptions: {
      input: {
        workspace: 'index.html',
        auditor: 'auditor.html',
      },
    },
  },

  plugins: [react()],
  server: {
    host: '127.0.0.1',
    port: 5173,
    strictPort: true,
    proxy: {
      '/api': {
        target: 'http://127.0.0.1:18176',
        changeOrigin: true,
        configure(proxy) {
          proxy.on('proxyReq', (proxyReq, req) => {
            if ([
              'http://127.0.0.1:5173',
              'http://localhost:5173',
            ].includes(req.headers.origin ?? '')) {
              proxyReq.setHeader(
                'Origin',
                'http://127.0.0.1:18175'
              )
            }
          })
        },
      },
      '/health': {
        target: 'http://127.0.0.1:18176',
      },
      '/ready': {
        target: 'http://127.0.0.1:18176',
      },
    },
  },
})
