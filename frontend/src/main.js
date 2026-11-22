import { mount } from 'svelte';

// 글꼴과 지도 라이브러리 스타일을 빌드에 함께 묶는다 → 키오스크가 인터넷 없이도 같은 모양으로 뜬다.
import '@fontsource/gothic-a1/400.css';
import '@fontsource/gothic-a1/600.css';
import '@fontsource/gothic-a1/700.css';
import '@fontsource/gothic-a1/800.css';
import '@fontsource/outfit/600.css';
import '@fontsource/outfit/700.css';
import 'leaflet/dist/leaflet.css';
import './app.css';

import App from './App.svelte';

mount(App, { target: document.getElementById('app') });
