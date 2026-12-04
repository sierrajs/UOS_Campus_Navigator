<script>
  // 오른쪽 패널: 찾기 버튼 세 개 + 고른 건물·길안내 정보 + 건물 안내 목록
  // (고른 건물 카드를 지도 위가 아니라 여기에 띄워 지도를 가리지 않는다)
  import { DIRECTORY, BUILDING_BY_ID } from '../lib/buildings.js';
  import { ui } from '../lib/ui.svelte.js';
  import StairPreference from './StairPreference.svelte';

  /** @type {{ noticeCount: number, active: 'building' | 'course' | null, route: { buildingId: string, distanceM: number, durationSec: number, toLabel?: string | null, stairs?: { requested: boolean, applied: boolean, reason?: string | null } } | null, onclose: () => void, ongo: (id: string) => void, onbuilding: () => void, oncourse: () => void, onnotices: () => void, onpick: (id: string) => void }} */
  let { noticeCount = 0, active = null, route = null, onclose, ongo, onbuilding, oncourse, onnotices, onpick } = $props();

  const sel = $derived(ui.selectedId ? BUILDING_BY_ID.get(ui.selectedId) : null);
  const routed = $derived(!!route && route.buildingId === ui.selectedId);
  const loading = $derived(!!sel && !routed && !!active); // 찾기 화면에서 길안내를 눌러 경로를 받는 중
  const stairStatus = $derived.by(() => {
    const stairs = route?.stairs;
    if (!stairs?.requested) return '';
    if (stairs.applied) return '계단 없음이 확인된 경로입니다.';
    if (stairs.reason === 'STAIRS_DATA_INCOMPLETE') return '일부 구간의 계단 여부가 미확인입니다.';
    if (stairs.reason === 'NO_STAIR_FREE_ROUTE') return '계단을 피할 길이 없어 일반 경로로 안내합니다.';
    return '';
  });

  const items = {};
  // 지도에서 건물을 고르면 목록에서도 그 줄이 보이게 스크롤
  $effect(() => {
    const id = ui.selectedId;
    if (id) items[id]?.scrollIntoView({ block: 'nearest' });
  });
</script>

<aside class="rail">
  <nav class="actions" aria-label="찾기">
    <button class="action" class:primary={active === 'building'} type="button" onclick={onbuilding}>
      <span class="ico" aria-hidden="true"><svg viewBox="0 0 24 24"><path d="M4 21V7l8-4 8 4v14" /><path d="M9 21v-5h6v5M8 10h.01M12 10h.01M16 10h.01M8 13.5h.01M12 13.5h.01M16 13.5h.01" /></svg></span>
      <span class="txt"><b>건물로 찾기</b><span class="sub">건물 이름 · 건물 번호</span></span>
      <span class="end"><svg class="chev" viewBox="0 0 24 24" aria-hidden="true"><path d="M9 6l6 6-6 6" /></svg></span>
    </button>
    <button class="action" class:primary={active === 'course'} type="button" onclick={oncourse}>
      <span class="ico" aria-hidden="true"><svg viewBox="0 0 24 24"><path d="M4 5.5A2.5 2.5 0 0 1 6.5 3H20v15H6.5A2.5 2.5 0 0 0 4 20.5z" /><path d="M4 20.5A2.5 2.5 0 0 0 6.5 23H20v-5" /><path d="M8 7h8M8 10.5h5" /></svg></span>
      <span class="txt"><b>강의로 찾기</b><span class="sub">강의 이름으로 강의실 찾기</span></span>
      <span class="end"><svg class="chev" viewBox="0 0 24 24" aria-hidden="true"><path d="M9 6l6 6-6 6" /></svg></span>
    </button>
    <button class="action" type="button" onclick={onnotices}>
      <span class="ico" aria-hidden="true"><svg viewBox="0 0 24 24"><path d="M6 8a6 6 0 1 1 12 0c0 7 3 8 3 8H3s3-1 3-8" /><path d="M10.3 21a1.9 1.9 0 0 0 3.4 0" /></svg></span>
      <span class="txt"><b>공지사항</b><span class="sub">캠퍼스 안내와 통행 제한</span></span>
      <span class="end">
        {#if noticeCount > 0}<span class="count">{noticeCount}건</span>{/if}
        <svg class="chev" viewBox="0 0 24 24" aria-hidden="true"><path d="M9 6l6 6-6 6" /></svg>
      </span>
    </button>
  </nav>

  <div class="route-options"><StairPreference /></div>

  {#if sel}
    <section class="place" aria-live="polite" aria-label="고른 건물">
      <div class="p-head">
        <span class="badge-num {sel.cat.cls}">{sel.id}</span>
        <div class="p-txt">
          <span class="cat {sel.cat.cls}">{sel.cat.label}</span>
          <b>{sel.short}</b>
          {#if routed}
            <span>현위치에서 걸어서 <em>약 {Math.max(1, Math.round(route.durationSec / 60))}분</em> · {Math.round(route.distanceM)}m</span>
            {#if route.toLabel && route.toLabel !== sel.short && route.toLabel !== sel.name}
              <span class="door">{route.toLabel} 쪽으로 안내</span>
            {/if}
          {:else if loading}
            <span>길을 찾고 있어요…</span>
          {:else}
            <span>{sel.oldName ? `옛 이름 ${sel.oldName}` : `강의실 표기 ${sel.id}-101`}</span>
          {/if}
        </div>
        <button class="p-close" type="button" aria-label={routed ? '길안내 끝내기' : '닫기'} onclick={onclose}>
          <svg viewBox="0 0 24 24"><path d="M6 6l12 12M18 6L6 18" /></svg>
        </button>
      </div>
      {#if routed && stairStatus}
        <p class="stair-status">{stairStatus}</p>
      {/if}
      {#if !routed && !loading}
        <button class="go" type="button" onclick={() => ongo(sel.id)}>
          <svg viewBox="0 0 24 24" aria-hidden="true"><path d="M5 12h14M13 6l6 6-6 6" /></svg>
          여기로 길안내
        </button>
      {/if}
    </section>
  {/if}

  <section class="directory" aria-labelledby="dir-title">
    <div class="dir-head">
      <h2 id="dir-title">건물 안내</h2>
      <span>{DIRECTORY.length}</span>
      <small>번호를 누르면 위치를 보여 줘요</small>
    </div>
    <ul>
      {#each DIRECTORY as b (b.id)}
        <li>
          <button
            type="button"
            class:on={ui.selectedId === b.id}
            aria-label="{b.id}번 {b.name}"
            bind:this={items[b.id]}
            onclick={() => onpick(b.id)}
          >
            <span class="badge-num {b.cat.cls}">{b.id}</span>
            <span class="nm">{b.short}</span>
          </button>
        </li>
      {/each}
    </ul>
  </section>
</aside>

<style>
  .rail {
    grid-area: rail; display: flex; flex-direction: column; min-height: 0; overflow: hidden;
    background: var(--panel); border: 1px solid var(--line); border-radius: var(--r);
  }
  .actions { display: flex; flex-direction: column; }
  .route-options { padding: 0 clamp(14px, 1.2vw, 24px); border-bottom: 1px solid var(--line); }
  .action {
    display: flex; align-items: center; gap: 16px; text-align: left; cursor: pointer;
    min-height: 5.4em; padding: 0 clamp(14px, 1.2vw, 24px); color: var(--ink);
    background: var(--panel); border: 0; border-bottom: 1px solid var(--line); border-radius: 0;
  }
  .action:active { background: var(--soft); }
  .ico {
    width: 3.1em; height: 3.1em; flex-shrink: 0; display: grid; place-items: center; color: var(--navy);
    border: 1px solid var(--line); border-radius: var(--r); background: var(--soft);
  }
  .ico svg { width: 1.6em; height: 1.6em; stroke: currentColor; fill: none; stroke-width: 1.9; stroke-linecap: round; stroke-linejoin: round; }
  .txt { display: grid; gap: 2px; min-width: 0; }
  .txt b { font-size: 1.35em; font-weight: 800; letter-spacing: -0.02em; line-height: 1.2; }
  .sub { font-size: .84em; color: var(--ink-3); }
  .end { margin-left: auto; display: flex; align-items: center; gap: 8px; flex-shrink: 0; }
  .chev { width: 1.35em; height: 1.35em; stroke: #8a909c; fill: none; stroke-width: 2.2; stroke-linecap: round; stroke-linejoin: round; }
  .primary { background: var(--tint); color: var(--navy); }
  .primary .ico { background: var(--panel); border-color: #dde2ea; }
  .primary .sub { color: var(--ink-2); }
  .primary:active { background: #e4e9f1; }
  .count {
    font-family: var(--font-num); font-weight: 600; font-size: .84em; padding: .2em .65em;
    background: var(--notice-bg); color: var(--notice); border-radius: var(--r-sm);
  }

  .place {
    display: grid; gap: 12px; padding: 14px clamp(14px, 1.2vw, 24px);
    background: var(--soft); border-bottom: 1px solid var(--line);
  }
  .p-head { display: flex; align-items: center; gap: 12px; }
  .p-head .badge-num { width: 2.4em; height: 2.4em; font-size: 1em; }
  .p-txt { display: grid; gap: 1px; min-width: 0; }
  .p-txt .cat { font-size: .78em; font-weight: 700; }
  .p-txt .cat.aca { color: var(--aca-mark); }
  .p-txt .cat.fac { color: var(--fac-mark); }
  .p-txt b { font-size: 1.15em; font-weight: 800; letter-spacing: -0.02em; line-height: 1.25; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
  .p-txt > span:last-child { font-size: .86em; color: var(--ink-3); }
  .p-txt > span.door { font-size: .84em; font-weight: 600; color: var(--ink-2); }
  .p-txt em { font-style: normal; font-weight: 800; color: var(--navy); }
  .stair-status { margin: 0; font-size: .86em; color: var(--ink-2); }
  .p-close {
    margin-left: auto; align-self: flex-start; width: 2.2em; height: 2.2em; flex-shrink: 0; cursor: pointer;
    border: 1px solid var(--line); background: var(--panel); border-radius: var(--r); display: grid; place-items: center;
  }
  .p-close svg { width: .95em; height: .95em; stroke: var(--ink-2); stroke-width: 2.4; stroke-linecap: round; }
  .go {
    border: 0; border-radius: var(--r); background: var(--navy); color: #fff; font-weight: 700; font-size: 1em;
    padding: .75em 1em; cursor: pointer; display: flex; align-items: center; justify-content: center; gap: 10px;
  }
  .go:active { transform: scale(.99); }
  .go svg { width: 1.1em; height: 1.1em; stroke: currentColor; fill: none; stroke-width: 2.4; stroke-linecap: round; stroke-linejoin: round; }

  .directory { flex: 1; min-height: 0; display: flex; flex-direction: column; overflow: hidden; }
  .dir-head { display: flex; align-items: baseline; gap: 10px; padding: 18px 20px 10px; }
  .dir-head h2 { margin: 0; font-size: 1.1em; font-weight: 800; letter-spacing: -0.01em; }
  .dir-head span { font-family: var(--font-num); font-size: .9em; color: var(--ink-3); font-weight: 600; }
  .dir-head small { margin-left: auto; font-size: .76em; color: var(--ink-3); }
  ul {
    list-style: none; margin: 0; padding: 0 10px 12px; overflow-y: auto; flex: 1; min-height: 0;
    display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); align-content: start; gap: 2px;
  }
  li button {
    width: 100%; min-height: 2.6em; min-width: 0; display: flex; align-items: center; gap: 10px;
    padding: 4px 10px; border: 0; background: transparent; border-radius: 2px; cursor: pointer; text-align: left;
  }
  li button:active { background: var(--soft); }
  li button.on { background: #fff6d6; }
  li .badge-num { width: 1.9em; height: 1.9em; font-size: .82em; }
  .nm { font-size: .92em; font-weight: 600; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; min-width: 0; }

  @media (max-width: 1100px) {
    .action { gap: 10px; min-height: 4.4em; }
    .ico { width: 2.5em; height: 2.5em; }
    .txt b { font-size: 1.08em; }
    .sub, .dir-head small { display: none; }
    ul { grid-template-columns: 1fr; }
  }
  @media (max-width: 560px) {
    .directory { max-height: 24rem; }
    .sub { display: block; }
    ul { grid-template-columns: 1fr 1fr; }
  }
</style>
