import react from '@vitejs/plugin-react';
import { defineConfig } from 'vite';

// Arenduses suunab Vite /epr päringud kohalikule Ruuterile (docker compose up ruuter + port 8088 vajab override'i).
export default defineConfig({
  plugins: [react()],
  server: {
    proxy: {
      '/epr': { target: process.env.VITE_PROXY_API ?? 'http://localhost:8088', changeOrigin: true },
    },
  },
});
