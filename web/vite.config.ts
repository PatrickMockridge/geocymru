import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import react from '@vitejs/plugin-react';
import { defineConfig, type Plugin } from 'vite';

// Vite's SPA fallback serves the map app for /docs/ instead of the mdBook's
// directory index. Serve the generated book index before the fallback in dev
// and preview. Production GitHub Pages serves docs/index.html directly.
const docsIndex: Plugin = {
  name: 'docs-index',
  configureServer(server) {
    server.middlewares.use((request, response, next) => {
      const url = (request.url ?? '').split('?')[0];
      if (url !== '/docs' && url !== '/docs/') return next();
      const file = path.join(
        path.dirname(fileURLToPath(import.meta.url)),
        'public',
        'docs',
        'index.html',
      );
      if (!fs.existsSync(file)) return next();
      response.setHeader('Content-Type', 'text/html; charset=utf-8');
      fs.createReadStream(file).pipe(response);
    });
  },
  configurePreviewServer(server) {
    server.middlewares.use((request, response, next) => {
      const url = (request.url ?? '').split('?')[0];
      if (url !== '/docs' && url !== '/docs/') return next();
      const file = path.join(
        path.dirname(fileURLToPath(import.meta.url)),
        'dist',
        'docs',
        'index.html',
      );
      if (!fs.existsSync(file)) return next();
      response.setHeader('Content-Type', 'text/html; charset=utf-8');
      fs.createReadStream(file).pipe(response);
    });
  },
};

// The preview server's SPA fallback otherwise returns index.html with HTTP 200
// for a missing /data/* file. A published data path must 404, not look like a
// valid document.
const dataNotFound: Plugin = {
  name: 'data-not-found',
  configurePreviewServer(server) {
    server.middlewares.use((request, response, next) => {
      const url = (request.url ?? '').split('?')[0];
      if (!url.startsWith('/data/')) return next();
      const file = path.join(path.dirname(fileURLToPath(import.meta.url)), 'dist', url);
      if (!fs.existsSync(file)) {
        response.statusCode = 404;
        response.end('Not found');
        return;
      }
      next();
    });
  },
};

export default defineConfig({
  plugins: [react(), docsIndex, dataNotFound],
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
