<script>
  import { CONFIG } from '../lib/config.js';

  /** @type {{ notices: Array<{id:string,title:string}>, onopen: () => void }} */
  let { notices = [], onopen } = $props();

  // 시계
  const DAYS = ['일', '월', '화', '수', '목', '금', '토'];
  let now = $state(new Date());
  $effect(() => {
    const t = setInterval(() => { now = new Date(); }, 10_000);
    return () => clearInterval(t);
  });
  const time = $derived(`${String(now.getHours()).padStart(2, '0')}:${String(now.getMinutes()).padStart(2, '0')}`);
  const date = $derived(`${now.getMonth() + 1}월 ${now.getDate()}일 ${DAYS[now.getDay()]}요일`);

  // 공지 한 줄씩 돌리기
  let idx = $state(0);
  let fading = $state(false);
  $effect(() => {
    const count = notices.length;
    idx = 0;
    fading = false;
    if (count < 2) return;
    let swap;
    const t = setInterval(() => {
      fading = true;
      swap = setTimeout(() => { idx = (idx + 1) % count; fading = false; }, 350);
    }, CONFIG.tickerMs);
    return () => { clearInterval(t); clearTimeout(swap); };
  });
  const current = $derived(notices[idx]);
</script>

<header class="top">
  <div class="brand">
    <!-- 학교 로고 자리: 공식 로고 파일을 public/uos-logo.png 로 넣고
         이 div를 <img class="logo" src="./uos-logo.png" alt="서울시립대학교"> 로 바꾼다. -->
    <img class="logo" src="./logo.svg" alt="서울시립대학교">
    <div class="brand-name">
      <small>UNIVERSITY OF SEOUL</small>
      <b>서울시립대학교 지도</b>
    </div>
  </div>

  <button class="ticker" class:fading type="button" aria-label="공지사항 열기" onclick={onopen}>
    <svg viewBox="0 0 24 24" aria-hidden="true"><path d="M3 11v2a1 1 0 0 0 1 1h2l5 4V6L6 10H4a1 1 0 0 0-1 1z" /><path d="M15.5 8.5a5 5 0 0 1 0 7M18.5 5.5a9 9 0 0 1 0 13" /></svg>
    <span class="tag">공지</span>
    <span class="text" aria-live="polite">{current ? current.title : '새 공지가 없습니다'}</span>
    {#if notices.length > 1}
      <span class="count">{idx + 1} / {notices.length}</span>
    {/if}
  </button>

  <div class="clock">
    <time>{time}</time>
    <span>{date}</span>
  </div>
</header>

<style>
  .top { grid-area: top; display: flex; align-items: center; gap: clamp(14px, 1.3vw, 24px); min-width: 0; }

  .brand { display: flex; align-items: center; gap: 16px; flex-shrink: 0; padding-left: 2px; }
  .logo-slot {
    width: 3.6em; height: 3.6em; border: 1px dashed #aeb4c0; border-radius: var(--r);
    display: grid; place-items: center; text-align: center;
    font-size: .72em; font-weight: 700; line-height: 1.2; color: var(--ink-3);
  }
  .brand-name { display: flex; flex-direction: column; gap: 3px; line-height: 1.1; }
  .brand-name small { font-family: var(--font-num); font-size: .72em; letter-spacing: .16em; font-weight: 600; color: var(--ink-3); }
  .brand-name b { font-size: 1.85em; font-weight: 800; letter-spacing: -0.03em; color: var(--navy); }

  .ticker {
    flex: 1; min-width: 0; min-height: 3.6em; margin-left: 10px;
    display: flex; align-items: center; gap: 14px; padding: 0 1.3em;
    background: var(--panel); border: 1px solid var(--line); border-radius: var(--r);
    color: var(--ink); text-align: left; cursor: pointer;
  }
  .ticker svg { width: 1.3em; height: 1.3em; flex-shrink: 0; stroke: var(--notice-icon); fill: none; stroke-width: 2; stroke-linecap: round; stroke-linejoin: round; }
  .tag { font-weight: 700; color: var(--notice); flex-shrink: 0; }
  .text { white-space: nowrap; overflow: hidden; text-overflow: ellipsis; min-width: 0; transition: opacity .35s ease; }
  .fading .text { opacity: 0; }
  .count { font-family: var(--font-num); font-size: .86em; color: var(--ink-3); flex-shrink: 0; margin-left: auto; }

  .clock { display: flex; align-items: baseline; gap: 12px; flex-shrink: 0; padding: 0 6px 0 10px; }
  .clock time { font-family: var(--font-num); font-weight: 600; font-size: 2.3em; line-height: 1; color: var(--navy); font-variant-numeric: tabular-nums; }
  .clock span { font-size: .92em; color: var(--ink-3); }

  @media (max-width: 1100px) {
    .brand-name b { font-size: 1.4em; }
    .brand-name small, .clock span { display: none; }
  }
  @media (max-width: 560px) {
    .top { flex-wrap: wrap; }
    .ticker { order: 3; flex-basis: 100%; margin-left: 0; }
    .clock { margin-left: auto; }
  }
  @media (prefers-reduced-motion: reduce) { .text { transition: none; } }

  .logo { height: 3.6em; width: auto; display: block; }
</style>
