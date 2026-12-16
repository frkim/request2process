import { defineConfig, loadEnv } from 'vite'
import react from '@vitejs/plugin-react'
import tailwindcss from '@tailwindcss/vite'

export default defineConfig(({ mode }) => {
  // Local API port is 18000 (8000 is reserved on some Windows hosts); `npm run dev:mock` targets the mock on 18100.
  const apiTarget = process.env.VITE_API_TARGET ?? loadEnv(mode, process.cwd(), '').VITE_API_TARGET ?? 'http://localhost:18000'
  return {
    plugins: [react(), tailwindcss()],
    server: {
      port: 5173,
      strictPort: true,
      proxy: {
        '/api': {
          target: apiTarget,
          changeOrigin: false,
          configure: (proxy) => {
            // Keep the SSE stream unbuffered through the dev proxy.
            proxy.on('proxyRes', (proxyRes) => {
              if (String(proxyRes.headers['content-type'] ?? '').includes('text/event-stream')) {
                proxyRes.headers['cache-control'] = 'no-cache'
                proxyRes.headers['x-accel-buffering'] = 'no'
              }
            })
          },
        },
      },
    },
    preview: {
      port: 4173,
      proxy: { '/api': { target: apiTarget, changeOrigin: false } },
    },
    build: {
      chunkSizeWarningLimit: 1200,
      rollupOptions: {
        output: {
          manualChunks(id: string) {
            if (id.includes('node_modules')) {
              if (id.includes('recharts') || id.includes('d3-')) return 'charts'
              if (id.includes('motion') || id.includes('framer')) return 'motion'
              if (id.includes('react')) return 'react'
            }
            return undefined
          },
        },
      },
    },
  }
})
