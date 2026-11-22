import { vitePreprocess } from '@sveltejs/vite-plugin-svelte';

// VS Code Svelte 확장(언어 서버)이 이 파일을 읽어 .svelte 파일을 검사한다.
export default {
  preprocess: vitePreprocess()
};
