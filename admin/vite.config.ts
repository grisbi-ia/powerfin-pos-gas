import { sveltekit } from '@sveltejs/kit/vite';
import { defineConfig } from 'vitest/config';

/**
 * Hosts the dev server accepts.
 *
 * Vite (≥5.4.12 / 6.x) rejects requests whose Host is not in this list to stop
 * DNS rebinding, and the POS/Admin run as dev servers behind nginx per station
 * — so every station domain must be declared here or the browser shows
 * "Blocked request. This host is not allowed".
 *
 * PAUTE's values stay as defaults; each station adds its own without editing
 * this file: `VITE_ALLOWED_HOSTS` (comma-separated) in the systemd unit, which
 * `scripts/estacion.sh <estacion> hosts` writes from `ESTACION.env`.
 */
const DEFAULT_ALLOWED_HOSTS = [
  'neoguayas-paute.apx5.com',
  'localhost',
  '127.0.0.1',
  '192.168.1.25'
];

const envAllowedHosts = (process.env.VITE_ALLOWED_HOSTS ?? '')
  .split(',')
  .map((host) => host.trim())
  .filter(Boolean);

const allowedHosts = [...new Set([...DEFAULT_ALLOWED_HOSTS, ...envAllowedHosts])];

export default defineConfig({
  plugins: [sveltekit()],
  css: {
    postcss: './postcss.config.js',
  },
  optimizeDeps: {
    include: ['svelte-sonner'],
  },
  ssr: {
    noExternal: ['svelte-sonner'],
  },
  test: {
    include: ['src/**/*.{test,spec}.{js,ts}']
  },
  server: {
    allowedHosts,
    proxy: {
      '/api': 'http://localhost:8080'
    }
  }
});
