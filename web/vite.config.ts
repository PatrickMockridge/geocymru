import react from '@vitejs/plugin-react';
import { defineConfig } from 'vite';

export default defineConfig({
  plugins: [react()],
  base: process.env.VITE_BASE ?? '/',
  build: {
    outDir: 'dist',
    sourcemap: false,
  },
  server: {
    port: 5173,
    // This machine's shared inotify instance limit is exhausted by other
    // processes, so file watching can be disabled with VITE_NO_WATCH=1.
    watch: process.env.VITE_NO_WATCH === '1' ? null : {},
  },
});
