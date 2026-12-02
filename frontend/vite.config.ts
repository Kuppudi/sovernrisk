import { defineConfig, loadEnv } from 'vite'
import react from '@vitejs/plugin-react'
import tailwindcss from '@tailwindcss/vite'

export default defineConfig(({ mode }) => {
  const env = loadEnv(mode, '..', '')
  const target = process.env.API_PROXY_TARGET || env.API_PROXY_TARGET || 'http://127.0.0.1:8000'
  return {
    envDir: '..',
    plugins: [react(), tailwindcss()],
    server: { proxy: { '/api': target, '/health': target } },
    build: {
      rollupOptions: {
        output: {
          manualChunks: {
            charts: ['recharts'],
            framework: [
              'react',
              'react-dom',
              'react-router-dom',
              '@tanstack/react-query',
            ],
          },
        },
      },
    },
  }
})
