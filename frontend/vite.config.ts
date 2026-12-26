import { defineConfig } from 'vitest/config'
import react from '@vitejs/plugin-react'
import tailwind from '@tailwindcss/vite'

export default defineConfig({
  plugins: [react(), tailwind()],
  build: {
    rollupOptions: {
      output: {
        manualChunks(id) {
          if (id.includes('node_modules/recharts') || id.includes('node_modules/d3-'))
            return 'charts'
          if (id.includes('node_modules/react-dom') || id.includes('node_modules/react-router'))
            return 'react'
        },
      },
    },
  },
  test: { environment: 'jsdom' },
})
