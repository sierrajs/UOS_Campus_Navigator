<script>
  // 건물로 찾기: 이름·옛 이름·번호·첫소리로 찾고, 오른쪽에서 위치를 확인한 뒤 길안내로 넘어간다.
  import { CONFIG } from '../lib/config.js';
  import { api } from '../lib/api.js';
  import { BUILDINGS, BUILDING_BY_ID, catOf } from '../lib/buildings.js';
  import { initialOf, josaRoForJamo, withRo } from '../lib/hangul.js';
  import { createTyping } from '../lib/typing.svelte.js';
  import PageHead from '../components/PageHead.svelte';
  import SearchBox from '../components/SearchBox.svelte';
  import Keyboard from '../components/Keyboard.svelte';
  import MiniMap from '../components/MiniMap.svelte';
  import StairPreference from '../components/StairPreference.svelte';
  import Hl from '../components/Hl.svelte';

  /** @type {{ kiosk: any, onhome: () => void, onroute: (id: string) => void }} */
  let { kiosk, onhome, onroute } = $props();

  const typing = createTyping();
  let kbMode = $state('ko');
  let chip = $state('전체');
  let selectedId = $state(null);
  let suggestOpen = $state(false);   // 입력하는 동안 뜨는 추천 목록
  let submitted = $state('');        // [검색]을 누른 검색어 → 목록이 검색 결과로 바뀜
  let hits = $state([]);             // 서버(목업) 검색 결과
  let error = $state('');

  const QUICK = ['21', '12', '7', '27']; // 자주 찾는 곳: 중앙도서관, 학생회관, 본관, 대강당

  // 가나다순, 숫자로 시작하는 이름은 맨 뒤
  const SORTED = [...BUILDINGS].sort((a, b) => {
    const na = /^\d/.test(a.short), nb = /^\d/.test(b.short);
    return na !== nb ? (na ? 1 : -1) : a.short.localeCompare(b.short, 'ko');
  });
  const ORDER = ['ㄱ', 'ㄴ', 'ㄷ', 'ㄹ', 'ㅁ', 'ㅂ', 'ㅅ', 'ㅇ', 'ㅈ', 'ㅊ', 'ㅋ', 'ㅌ', 'ㅍ', 'ㅎ', '숫자'];
  const present = new Set(SORTED.map((b) => initialOf(b.short)));
  const CHIPS = ['전체', ...ORDER.filter((c) => present.has(c))];

  const text = $derived(typing.text.trim());
  const isNumber = $derived(/^\d+$/.test(text));

  // 입력이 바뀌면 잠깐 기다렸다가 검색 (서버 모드에서 매 글자마다 부르지 않도록)
  let seq = 0;
  $effect(() => {
    const q = text;
    error = '';
    if (!q) { hits = []; suggestOpen = false; submitted = ''; return; }
    const my = ++seq;
    const t = setTimeout(async () => {
      try {
        const res = await api.searchBuildings(q);
        if (my === seq) hits = res.items ?? [];
      } catch (e) {
        if (my === seq) { hits = []; error = e.message || '검색하지 못했어요. 잠시 후 다시 해 주세요.'; }
      }
    }, CONFIG.useMock ? 0 : CONFIG.searchDebounceMs);
    return () => clearTimeout(t);
  });

  // 검색 결과 → 화면에 쓸 건물 정보 (모르는 번호면 서버가 준 이름으로)
  const hitRows = $derived(hits.map((h) => {
    const b = BUILDING_BY_ID.get(h.building.id);
    return {
      id: h.building.id, name: b?.short ?? h.building.name, cat: catOf(h.building.id),
      alias: h.matchedAlias, routable: h.building.routable !== false
    };
  }));

  const listRows = $derived.by(() => {
    if (submitted) return hitRows;
    const all = SORTED.map((b) => ({ id: b.id, name: b.short, cat: b.cat, alias: null, oldName: b.oldName, routable: true }));
    return chip === '전체' ? all : all.filter((b) => initialOf(b.name) === chip);
  });

  const listTitle = $derived(
    submitted ? `‘${submitted}’ 검색 결과`
      : chip === '전체' ? '전체 건물'
      : chip === '숫자' ? '숫자로 시작하는 건물'
      : `${chip}${josaRoForJamo(chip)} 시작하는 건물`
  );

  const selected = $derived(selectedId ? (BUILDING_BY_ID.get(selectedId) ?? null) : null);

  function pick(id) {
    selectedId = id;
    suggestOpen = false;
  }

  function submit() {
    if (!text) return;
    submitted = text;
    suggestOpen = false;
    chip = '전체';
    if (hits.length === 1) selectedId = hits[0].building.id;
  }

  function pickChip(c) {
    chip = c;
    typing.clear();
    submitted = '';
  }

  // 글자를 치면 추천 목록을 연다 (검색을 누른 뒤 다시 고치면 다시 열림)
  let lastText = '';
  $effect(() => {
    if (text !== lastText) {
      lastText = text;
      if (text) { suggestOpen = true; submitted = ''; }
    }
  });

  const sub = (row) => (row.oldName ? `옛 이름 ${row.oldName}` : `${row.cat.label} · ${row.id}번`);
</script>

<div class="page">
  <section class="left" aria-labelledby="bs-title">
    <PageHead id="bs-title" title="건물로 찾기" onback={onhome} />

    <div class="search-area">
      <SearchBox
        {typing}
        id="building-q"
        label="건물 이름이나 번호"
        placeholder="건물 이름이나 번호 (예: 정보기술관, 19)"
        onsubmit={submit}
        onclear={() => { submitted = ''; }}
      />

      <div class="chips" role="group" aria-label="첫 글자로 거르기">
        {#each CHIPS as c}
          <button
            type="button"
            class="chip"
            class:on={!submitted && chip === c}
            class:wide={c.length > 1}
            aria-pressed={!submitted && chip === c}
            onclick={() => pickChip(c)}
          >{c}</button>
        {/each}
      </div>

      <!-- 추천 목록이 떠 있을 때 흐린 목록을 누르면 추천 목록을 닫는다 -->
      <!-- svelte-ignore a11y_click_events_have_key_events, a11y_no_static_element_interactions -->
      <div class="list-panel" class:dim={suggestOpen} onclickcapture={(e) => { if (suggestOpen) { e.stopPropagation(); e.preventDefault(); suggestOpen = false; } }}>
        <div class="list-head">
          <span class="lt">{listTitle}</span>
          <span class="cnt">{listRows.length}</span>
          {#if submitted}
            <button type="button" class="link" onclick={() => { typing.clear(); submitted = ''; }}>전체 목록 보기</button>
          {/if}
        </div>
        {#if listRows.length}
          <div class="grid">
            {#each listRows as r (r.id)}
              <button type="button" class="tile" class:on={selectedId === r.id} aria-pressed={selectedId === r.id} onclick={() => pick(r.id)}>
                <span class="badge-num {r.cat.cls}">{r.id}</span>
                <span class="tt">
                  <span class="nm">{#if submitted}<Hl text={r.name} query={submitted} />{:else}{r.name}{/if}</span>
                  <span class="sb">{r.alias ? `옛 이름 ${r.alias}` : sub(r)}</span>
                </span>
              </button>
            {/each}
          </div>
        {:else}
          <div class="none">
            <b>‘{submitted}’에 맞는 건물이 없어요</b>
            <span>이름을 다르게 넣어 보거나, 건물 번호로 찾아 보세요.</span>
          </div>
        {/if}
      </div>

      {#if suggestOpen && text}
        <div class="suggest" role="listbox" aria-label="추천 검색어">
          <div class="sg-head">
            <span>추천 검색어</span>
            <span class="cnt">{hitRows.length}</span>
          </div>
          {#if error}
            <p class="sg-empty">{error}</p>
          {:else if hitRows.length === 0}
            <p class="sg-empty">‘{text}’에 맞는 건물이 아직 없어요. 계속 입력해 보세요.</p>
          {:else}
            <div class="sg-list">
              {#each hitRows as r (r.id)}
                <button type="button" role="option" aria-selected={selectedId === r.id} class="sg" onclick={() => pick(r.id)}>
                  <span class="badge-num {r.cat.cls} big">
                    <span>{#if isNumber}<mark class="hl num">{r.id.slice(0, text.length)}</mark>{r.id.slice(text.length)}{:else}{r.id}{/if}</span>
                  </span>
                  <span class="tt">
                    <span class="sg-nm">{#if isNumber || r.alias}{r.name}{:else}<Hl text={r.name} query={text} />{/if}</span>
                    {#if r.alias}
                      <span class="sg-sb">옛 이름 <b><Hl text={r.alias} query={text} /></b>{withRo(r.alias).slice(r.alias.length)} 찾았어요</span>
                    {:else}
                      <span class="sg-sb">{r.cat.label} · {r.id}번 건물</span>
                    {/if}
                  </span>
                  <svg class="chev" aria-hidden="true" viewBox="0 0 24 24"><path d="M9 6l6 6-6 6" /></svg>
                </button>
              {/each}
            </div>
          {/if}
        </div>
      {/if}
    </div>

    <Keyboard {typing} bind:mode={kbMode} onsearch={submit} />
  </section>

  <aside class="right" aria-labelledby="bs-pick">
    <h2 id="bs-pick" class="rh">선택한 건물</h2>
    <MiniMap
      height={selected ? 480 : 500}
      primary={selectedId}
      here={kiosk?.location ?? null}
      label={selected ? `${selected.short} 위치와 현위치를 표시한 캠퍼스 지도` : '현위치를 표시한 캠퍼스 지도'}
      onpick={pick}
    />

    {#if selected}
      <div class="detail">
        <div class="who">
          <span class="badge-num {selected.cat.cls} xl">{selected.id}</span>
          <div>
            <span class="cat {selected.cat.cls}">{selected.cat.label}</span>
            <b>{selected.short}</b>
          </div>
        </div>
        <dl>
          <dt>건물 번호</dt>
          <dd><span class="num">{selected.id}</span>번</dd>
          {#if selected.oldName}
            <dt>옛 이름</dt>
            <dd>{selected.oldName}</dd>
          {/if}
          <dt>출발</dt>
          <dd>현위치{kiosk?.name ? ` (${kiosk.name})` : ''}</dd>
        </dl>
      </div>
      <div class="go-wrap">
        <StairPreference />
        <button type="button" class="go" onclick={() => onroute(selected.id)}>
          <svg aria-hidden="true" viewBox="0 0 24 24"><path d="M5 12h14M13 6l6 6-6 6" /></svg>
          여기로 길안내
        </button>
      </div>
    {:else}
      <div class="empty">
        <div class="eh">
          <span class="ebox"><svg aria-hidden="true" viewBox="0 0 24 24"><path d="M4 21V7l8-4 8 4v14" /><path d="M9 21v-5h6v5" /></svg></span>
          <span class="et">아직 고른 건물이 없어요</span>
        </div>
        <p>왼쪽 목록에서 건물을 누르거나, 건물 이름이나 번호를 입력하세요.</p>
      </div>
      <div class="quick">
        <span class="ql">자주 찾는 곳</span>
        <div class="qg">
          {#each QUICK as id}
            {@const b = BUILDING_BY_ID.get(id)}
            {#if b}
              <button type="button" class="qb" onclick={() => pick(id)}>
                <span class="badge-num {b.cat.cls}">{id}</span>
                <span>{b.short}</span>
              </button>
            {/if}
          {/each}
        </div>
      </div>
    {/if}
  </aside>
</div>

<style>
  .page {
    width: 1920px; height: 1080px; padding: 24px; display: grid; gap: 16px;
    grid-template-columns: 1096px 760px; grid-template-rows: 1032px;
  }
  .left { display: flex; flex-direction: column; gap: 14px; min-height: 0; }
  .search-area { position: relative; flex: 1; min-height: 0; display: flex; flex-direction: column; gap: 14px; }

  .chips { display: flex; gap: 6px; height: 56px; flex-shrink: 0; }
  .chip {
    flex: 1 1 0; height: 56px; border: 1px solid var(--line-2); border-radius: var(--r-sm); background: var(--panel);
    color: var(--ink); font-size: 21px; font-weight: 700; cursor: pointer;
  }
  .chip.wide { flex-grow: 1.5; }
  .chip.on { background: var(--navy); border-color: var(--navy); color: #fff; }

  .list-panel {
    position: relative; flex: 1; min-height: 0; display: flex; flex-direction: column; padding: 0 16px 16px;
    border: 1px solid var(--line); border-radius: var(--r);
  }
  .list-panel.dim::after { content: ''; position: absolute; inset: 0; background: rgba(255, 255, 255, .72); }
  .list-head { display: flex; align-items: baseline; gap: 10px; height: 52px; flex-shrink: 0; padding: 14px 4px 0; }
  .lt { font-size: 19px; font-weight: 800; }
  .cnt { font-family: var(--font-num); font-size: 18px; font-weight: 600; color: var(--ink-3); }
  .link {
    margin-left: auto; align-self: center; height: 40px; padding: 0 14px; border: 1px solid var(--line-2); border-radius: var(--r-sm);
    background: var(--panel); color: var(--navy); font-size: 16px; font-weight: 700; cursor: pointer;
  }
  .grid {
    display: grid; grid-template-columns: repeat(3, minmax(0, 1fr)); gap: 10px; align-content: start;
    overflow-y: auto; min-height: 0; flex: 1; padding: 2px;
  }
  .tile {
    height: 96px; display: flex; align-items: center; gap: 16px; padding: 0 18px; min-width: 0;
    border: 1px solid var(--line); border-radius: var(--r); background: var(--panel); text-align: left; cursor: pointer;
  }
  .tile:active { background: var(--soft); }
  .tile.on { background: var(--tint); border-color: var(--navy); box-shadow: inset 0 0 0 1px var(--navy); }
  .tile .badge-num { width: 46px; height: 46px; font-size: 19px; }
  .tt { display: flex; flex-direction: column; gap: 3px; min-width: 0; }
  .nm { font-size: 24px; font-weight: 800; letter-spacing: -0.02em; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
  .sb { font-size: 15px; color: var(--ink-3); white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
  .none { flex: 1; display: flex; flex-direction: column; align-items: center; justify-content: center; gap: 10px; text-align: center; }
  .none b { font-size: 26px; font-weight: 800; }
  .none span { font-size: 19px; color: var(--ink-2); }

  .suggest {
    position: absolute; left: 0; right: 0; top: 98px; z-index: 5; max-height: calc(100% - 98px); display: flex; flex-direction: column;
    background: var(--panel); border: 1px solid #c9cfd9; border-radius: var(--r);
    box-shadow: 0 12px 32px rgba(20, 28, 48, .14); overflow: hidden;
  }
  .sg-head { display: flex; align-items: baseline; gap: 10px; padding: 18px 24px 14px; flex-shrink: 0; }
  .sg-head span:first-child { font-size: 18px; font-weight: 800; color: var(--navy); }
  .sg-head .cnt { font-size: 17px; }
  .sg-list { overflow-y: auto; min-height: 0; }
  .sg {
    width: 100%; height: 104px; display: flex; align-items: center; gap: 20px; padding: 0 24px;
    border: 0; border-top: 1px solid var(--line); background: var(--panel); text-align: left; cursor: pointer;
  }
  .sg:active { background: var(--soft); }
  .badge-num.big { width: 54px; height: 54px; font-size: 22px; }
  .sg-nm { font-size: 28px; font-weight: 800; letter-spacing: -0.02em; }
  .sg-sb { font-size: 16px; color: var(--ink-2); }
  .sg-sb b { font-weight: 700; color: var(--ink); }
  .sg-empty { margin: 0; padding: 26px 24px 30px; border-top: 1px solid var(--line); font-size: 20px; color: var(--ink-2); }
  .chev { width: 28px; height: 28px; margin-left: auto; flex-shrink: 0; fill: none; stroke: #8a909c; stroke-width: 2.2; stroke-linecap: round; stroke-linejoin: round; }
  mark.num { background: #ffe58f; color: var(--ink); padding: 0 1px; }

  .right { display: flex; flex-direction: column; min-height: 0; overflow: hidden; border: 1px solid var(--line); border-radius: var(--r); background: var(--panel); }
  .rh { margin: 0; padding: 22px 24px 16px; font-size: 21px; font-weight: 800; }

  .detail { display: flex; flex-direction: column; gap: 18px; padding: 24px; }
  .who { display: flex; align-items: center; gap: 18px; }
  .who > div { display: flex; flex-direction: column; gap: 2px; }
  .badge-num.xl { width: 64px; height: 64px; font-size: 26px; }
  .cat { font-size: 16px; font-weight: 700; }
  .cat.aca { color: var(--aca-mark); }
  .cat.fac { color: var(--fac-mark); }
  .who b { font-size: 34px; font-weight: 800; letter-spacing: -0.03em; line-height: 1.15; }
  dl { margin: 0; display: grid; grid-template-columns: 140px 1fr; row-gap: 10px; font-size: 18px; border-top: 1px solid var(--line); padding-top: 18px; }
  dt { color: var(--ink-3); }
  dd { margin: 0; font-weight: 600; }
  .num { font-family: var(--font-num); }
  .go-wrap { margin-top: auto; padding: 0 24px 24px; }
  .go {
    width: 100%; height: 84px; border: 0; border-radius: var(--r); background: var(--navy); color: #fff;
    font-size: 26px; font-weight: 800; display: flex; align-items: center; justify-content: center; gap: 12px; cursor: pointer;
  }
  .go:active { background: #2c3b63; }
  .go svg { width: 28px; height: 28px; fill: none; stroke: #fff; stroke-width: 2.4; stroke-linecap: round; stroke-linejoin: round; }

  .empty { display: flex; flex-direction: column; gap: 10px; padding: 28px 24px 24px; border-bottom: 1px solid var(--line); }
  .eh { display: flex; align-items: center; gap: 14px; }
  .ebox { width: 52px; height: 52px; border: 1px dashed #aeb4c0; border-radius: var(--r-sm); display: grid; place-items: center; flex-shrink: 0; }
  .ebox svg { width: 28px; height: 28px; fill: none; stroke: var(--ink-3); stroke-width: 2; stroke-linecap: round; stroke-linejoin: round; }
  .et { font-size: 28px; font-weight: 800; letter-spacing: -0.03em; }
  .empty p { margin: 0; font-size: 19px; line-height: 1.55; color: var(--ink-2); }
  .quick { display: flex; flex-direction: column; gap: 12px; padding: 22px 24px 24px; }
  .ql { font-size: 17px; font-weight: 700; color: #3f4552; }
  .qg { display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 10px; }
  .qb {
    height: 72px; display: flex; align-items: center; gap: 14px; padding: 0 16px; border: 1px solid var(--line);
    border-radius: var(--r); background: var(--panel); text-align: left; cursor: pointer; font-size: 22px; font-weight: 800; letter-spacing: -0.02em;
  }
  .qb:active { background: var(--soft); }
  .qb .badge-num { width: 40px; height: 40px; font-size: 17px; }
</style>
