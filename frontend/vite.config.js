import { fileURLToPath } from 'node:url';
import { defineConfig, loadEnv } from 'vite';
import { svelte } from '@sveltejs/vite-plugin-svelte';

export default defineConfig(({ mode }) => {
  const env = loadEnv(mode, process.cwd(), '');
  const backend = env.BACKEND_PROXY_TARGET?.trim() || 'http://127.0.0.1:8000';
  const proxy = { '/v1': backend };

  return {
    plugins: [svelte()],
    base: './',
    server: {
      proxy,
      fs: {
        allow: [
          fileURLToPath(new URL('.', import.meta.url)),
          fileURLToPath(new URL('../aaa/map_graph.json', import.meta.url))
        ]
      }
    },
    preview: { proxy }
  };
});
