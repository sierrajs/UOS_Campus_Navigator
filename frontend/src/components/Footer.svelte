<script>
  import { CAMPUS } from '../lib/campus-data.js';

  /** @type {{ semester: string, health: 'checking'|'mock'|'ok'|'down' }} */
  let { semester = '', health = 'checking' } = $props();

  const STATUS = {
    checking: '확인 중',
    mock: '목업 데이터로 실행 중',
    ok: '서버 연결됨',
    down: '서버 연결 끊김 · 저장된 지도로 표시'
  };
</script>

<footer>
  <span>{CAMPUS.attribution}</span>
  <span class="spacer"></span>
  {#if semester}<span>{semester}</span>{/if}
  <span class="num">지도 {CAMPUS.mapVersion}</span>
  <span class="status" class:ok={health === 'ok'}><i aria-hidden="true"></i>{STATUS[health]}</span>
</footer>

<style>
  footer { grid-area: foot; display: flex; align-items: center; gap: 18px; flex-wrap: wrap; font-size: .78em; color: var(--ink-3); padding: 0 6px; }
  .spacer { flex: 1; }
  .num { font-family: var(--font-num); }
  .status { display: inline-flex; align-items: center; gap: 7px; }
  .status i { width: 9px; height: 9px; border-radius: 50%; background: var(--notice-icon); display: inline-block; }
  .status.ok i { background: var(--fac-mark); }
</style>
