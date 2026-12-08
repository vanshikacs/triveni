import { defineConfig, type Plugin } from 'vite';
import { createHash } from 'node:crypto';
import { readFileSync } from 'node:fs';
import react from '@vitejs/plugin-react';
import tailwindcss from '@tailwindcss/vite';

function offlineAssets():Plugin {
  const publicFiles=['offline.html','offline.js','manifest.webmanifest','icon-192.png','icon-512.png','favicon.svg','lucknow.webp'];
  return {name:'triveni-public-offline-assets',apply:'build',generateBundle(_,bundle){
    const assets=Object.keys(bundle).filter(name=>/^assets\/[\w.-]+\.(?:js|css|woff2?)$/.test(name));
    const template=readFileSync('scripts/worker-template.js','utf8');
    const hash=createHash('sha256').update(template).update(assets.join('|'));
    publicFiles.forEach(file=>hash.update(readFileSync('public/'+file)));
    this.emitFile({type:'asset',fileName:'sw.js',source:template.replace('__BUILD_KEY__',hash.digest('hex').slice(0,14))
      .replace('/* PUBLIC_ASSETS */ []',JSON.stringify([...publicFiles,...assets]))});
  }};
}

// base './' keeps asset paths relative so the build works from any static host or sub-path.
export default defineConfig({
  base: './',
  plugins: [react(), tailwindcss(), offlineAssets()],
  server: {
    proxy: { '/api': { target: 'http://127.0.0.1:8000', changeOrigin: true } },
  },
});
