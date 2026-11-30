import { defineConfig } from 'vite';
import { svelte } from '@sveltejs/vite-plugin-svelte';

export default defineConfig({
  plugins: [svelte()],
  // 빌드 결과(dist/)를 어느 폴더에 두어도 열리도록 상대 경로로 만든다.
  base: './',
  server: {
    // 개발 중 /v1 요청은 백엔드로 넘긴다 (브라우저는 같은 주소로만 요청하므로 CORS 문제가 없다).
    // 백엔드 노트북 주소가 바뀌면 여기만 고친다. 백엔드는 --host 0.0.0.0 으로 실행해야 다른 기기에서 접속된다.
    proxy: { '/v1': 'http://127.0.0.1:8000' }
  }
});
