<script>
  // 강의로 찾기 1단계: 강의 이름(정식 이름·줄임말·첫소리)으로 찾기.
  // 고르면 2단계(CourseSections)에서 분반을 고르고, 분반의 수업 장소로 길안내를 넘긴다.
  import { CONFIG } from '../lib/config.js';
  import { api } from '../lib/api.js';
  import { createTyping } from '../lib/typing.svelte.js';
  import PageHead from '../components/PageHead.svelte';
  import Stepper from '../components/Stepper.svelte';
  import SearchBox from '../components/SearchBox.svelte';
  import Keyboard from '../components/Keyboard.svelte';
  import Hl from '../components/Hl.svelte';
  import CourseLookupSource from '../components/CourseLookupSource.svelte';
  import CourseSections from './CourseSections.svelte';

  /** @type {{ kiosk: any, onhome: () => void, onroute: (id: string) => void }} */
  let { kiosk, onhome, onroute } = $props();

  const typing = createTyping();
  let phase = $state('input');       // 'input' 입력 중 | 'results' 검색 결과 | 'sections' 분반 고르기
  let submitted = $state('');
  let items = $state([]);            // 입력 중 추천 / 검색 결과 (같은 API)
  let loading = $state(false);
  let error = $state('');
  let sort = $state('name');         // 'name' | 'today'
  let course = $state(null);         // 고른 강의 (CourseSearchItem)
  let source = $state('cache');
  let sectionSource = $state('cache');
  let liveRequest = $state(null);

  const text = $derived(typing.text.trim());
  const hasToday = $derived(items.some((c) => typeof c.xTodayCount === 'number'));

  $effect(() => {
    const q = text;
    const mode = source;
    const live = mode === 'live' ? liveRequest : null;
    items = [];
    error = '';
    loading = false;
    if (mode === 'live' && live?.query !== q) {
      if (live) liveRequest = null;
      return;
    }
    if (!q) return;

    const controller = new AbortController();
    loading = true;
    async function load() {
      try {
        const res = await api.searchCourses(q, mode, controller.signal);
        if (!controller.signal.aborted) items = res.items ?? [];
      } catch (e) {
        if (!controller.signal.aborted) error = e.message || '강의를 찾지 못했어요. 잠시 후 다시 해 주세요.';
      } finally {
        if (!controller.signal.aborted) loading = false;
      }
    }

    let timer;
    if (mode === 'live') void load();
    else timer = setTimeout(load, CONFIG.useMock ? 0 : CONFIG.searchDebounceMs);
    return () => {
      clearTimeout(timer);
      controller.abort();
    };
  });

  const sorted = $derived.by(() => {
    const list = [...items];
    if (sort === 'today') {
      list.sort((a, b) => (b.xTodayCount ?? 0) - (a.xTodayCount ?? 0) || (b.sectionCount ?? 0) - (a.sectionCount ?? 0) || a.name.localeCompare(b.name, 'ko'));
    } else {
      list.sort((a, b) => a.name.localeCompare(b.name, 'ko'));
    }
    return list;
  });

  // '찾는 강의가 안 보이면': 결과 이름에서 끝의 숫자를 뗀 묶음 가운데 많은 순으로 3개
  const refine = $derived.by(() => {
    const groups = new Map();
    for (const c of items) {
      const key = c.name.replace(/\s*\d+$/, '');
      if (key === submitted) continue;
      groups.set(key, (groups.get(key) ?? 0) + 1);
    }
    return [...groups.entries()]
      .sort((a, b) => b[1] - a[1] || a[0].localeCompare(b[0], 'ko'))
      .slice(0, 3)
      .map(([q, n]) => ({ q, n }));
  });

  function submit() {
    submitQuery(text);
  }

  function submitQuery(query) {
    if (!query || (source === 'live' && loading && phase === 'results' && query === submitted)) return;
    submitted = query;
    sort = 'name';
    phase = 'results';
    if (source === 'live') liveRequest = { query };
  }

  function editSearch() {
    phase = 'input';
    if (source === 'live') liveRequest = null;
  }

  function changeSource(next) {
    if (source === next) return;
    source = next;
    liveRequest = null;
    submitted = '';
    phase = 'input';
  }

  function choose(c) {
    course = c;
    sectionSource = source;
    phase = 'sections';
  }

  function tryExample(q) {
    typing.set(q);
    editSearch();
  }

  function refineTo(q) {
    typing.set(q);
    submitQuery(q);
  }

  const WAYS = [
    { label: '정식 이름', example: '창의공학기초설계' },
    { label: '줄임말', example: '창공기설' },
    { label: '첫 글자', example: 'ㅊㅇㄱㅎ' }
  ];
  const PREVIEW = [
    { kind: 'now', status: '진행 중', sec: '02', when: '수 10:00–11:50' },
    { kind: 'later', status: '오늘 13:00', sec: '03', when: '수 13:00–14:50' },
    { kind: 'none', status: '오늘 없음', sec: '04', when: '화·목 10:00–11:50' }
  ];
</script>

{#if phase === 'sections' && course}
  <CourseSections
    {course}
    {kiosk}
    source={sectionSource}
    onsourcechange={(next) => (sectionSource = next)}
    onback={() => { phase = submitted ? 'results' : 'input'; }}
    {onroute}
  />
{:else}
  <div class="page">
    <section class="left" aria-labelledby="cs-title">
      <PageHead id="cs-title" title="강의로 찾기" onback={onhome}>
        {#snippet right()}<Stepper step={1} />{/snippet}
      </PageHead>

      <SearchBox
        {typing}
        id="course-q"
        label="강의 이름"
        placeholder="강의 이름 (예: 공학수학1, 창공기설)"
        muted={phase === 'results'}
        onsubmit={submit}
        onclear={() => { editSearch(); submitted = ''; }}
        onfocus={() => { if (phase === 'results') editSearch(); }}
      >
        {#snippet trailing()}
          {#if phase === 'results'}
            <button type="button" class="retype" onclick={editSearch}>
              <svg aria-hidden="true" viewBox="0 0 24 24"><rect x="2" y="6" width="20" height="12" rx="2" /><path d="M6 10h.01M10 10h.01M14 10h.01M18 10h.01M7 14h10" /></svg>
              다시 입력
            </button>
          {/if}
        {/snippet}
      </SearchBox>

      <CourseLookupSource {source} onchange={changeSource} />

      {#if phase === 'results'}
        <div class="panel">
          <div class="rhead">
            <span class="rt">‘{submitted}’ 검색 결과</span>
            <span class="cnt">{items.length}</span>
            {#if items.length > 1}
              <div class="sorts" role="group" aria-label="정렬">
                <button type="button" class:on={sort === 'name'} aria-pressed={sort === 'name'} onclick={() => (sort = 'name')}>이름순</button>
                <button type="button" class:on={sort === 'today'} aria-pressed={sort === 'today'} onclick={() => (sort = 'today')}>{hasToday ? '오늘 수업 많은 순' : '분반 많은 순'}</button>
              </div>
            {/if}
          </div>
          {#if loading}
            <div class="center" role="status"><span class="msg">{source === 'live' ? '학교 API에서 검색하는 중이에요…' : '찾는 중이에요…'}</span></div>
          {:else if error}
            <div class="center"><b>{error}</b></div>
          {:else if items.length === 0}
            <div class="center">
              <b>‘{submitted}’ 강의를 찾지 못했어요</b>
              <span class="msg">글자를 줄이거나 첫 글자만 넣어 보세요. 예: ㄱㅎㅅㅎ</span>
            </div>
          {:else}
            <div class="list" role="listbox" aria-label="검색 결과">
              {#each sorted as c (c.name)}
                <button type="button" role="option" aria-selected="false" class="row" onclick={() => choose(c)}>
                  <span class="book" aria-hidden="true"><svg viewBox="0 0 24 24"><path d="M4 5.5A2.5 2.5 0 0 1 6.5 3H20v15H6.5A2.5 2.5 0 0 0 4 20.5z" /><path d="M4 20.5A2.5 2.5 0 0 0 6.5 23H20v-5" /><path d="M8 7h8M8 10.5h5" /></svg></span>
                  <span class="tt">
                    <span class="nm"><Hl text={c.name} query={submitted} /></span>
                    <span class="sb">
                      {#if c.sectionCount != null}분반 <b>{c.sectionCount}</b>개{/if}
                      {#if typeof c.xTodayCount === 'number'} · 오늘 수업 있는 분반 <b>{c.xTodayCount}</b>개{/if}
                      {#if c.departments?.length} · {c.departments.join(', ')}{/if}
                    </span>
                  </span>
                  <svg class="chev" aria-hidden="true" viewBox="0 0 24 24"><path d="M9 6l6 6-6 6" /></svg>
                </button>
              {/each}
            </div>
          {/if}
        </div>
      {:else if text && source === 'live'}
        <div class="panel center">
          <b>검색을 눌러 실시간으로 조회하세요</b>
          <span class="msg">학교 API 응답까지 시간이 걸릴 수 있어요.</span>
        </div>
      {:else if text}
        <div class="panel">
          <div class="shead">
            <span class="st">추천 강의</span>
            <span class="cnt">{items.length}</span>
          </div>
          {#if error}
            <div class="center"><b>{error}</b></div>
          {:else if items.length === 0 && !loading}
            <div class="center">
              <b>‘{text}’에 맞는 강의가 아직 없어요</b>
              <span class="msg">계속 입력하거나, [검색]을 눌러 보세요.</span>
            </div>
          {:else}
            <div class="list" role="listbox" aria-label="추천 강의">
              {#each items as c (c.name)}
                <button type="button" role="option" aria-selected="false" class="row tall" onclick={() => choose(c)}>
                  <span class="book" aria-hidden="true"><svg viewBox="0 0 24 24"><path d="M4 5.5A2.5 2.5 0 0 1 6.5 3H20v15H6.5A2.5 2.5 0 0 0 4 20.5z" /><path d="M4 20.5A2.5 2.5 0 0 0 6.5 23H20v-5" /><path d="M8 7h8M8 10.5h5" /></svg></span>
                  <span class="tt">
                    <span class="nm big"><Hl text={c.name} query={text} /></span>
                    <span class="sb">
                      {#if c.aliases?.length && (c.matchType === 'alias_exact' || c.matchType === 'alias_prefix')}줄임말 ‘{c.aliases[0]}’ · {/if}
                      {#if c.sectionCount != null}분반 <b>{c.sectionCount}</b>개{/if}
                      {#if typeof c.xTodayCount === 'number'} · 오늘 수업 있는 분반 <b>{c.xTodayCount}</b>개{/if}
                    </span>
                  </span>
                  <svg class="chev" aria-hidden="true" viewBox="0 0 24 24"><path d="M9 6l6 6-6 6" /></svg>
                </button>
              {/each}
            </div>
          {/if}
        </div>
      {:else}
        <div class="panel center">
          <span class="ebox" aria-hidden="true"><svg viewBox="0 0 24 24"><path d="M4 5.5A2.5 2.5 0 0 1 6.5 3H20v15H6.5A2.5 2.5 0 0 0 4 20.5z" /><path d="M4 20.5A2.5 2.5 0 0 0 6.5 23H20v-5" /><path d="M8 7h8M8 10.5h5" /></svg></span>
          <span class="big-msg">찾을 강의 이름을 입력하세요</span>
          <span class="msg">이름이 정확히 기억나지 않으면 줄임말이나 첫 글자만 넣어도 돼요</span>
        </div>
      {/if}

      {#if phase !== 'results'}
        <Keyboard {typing} onsearch={submit} />
      {/if}
    </section>

    <aside class="right">
      {#if phase === 'results'}
        <section class="box" aria-labelledby="cs-narrow">
          <h2 id="cs-narrow" class="bh">찾는 강의가 안 보이면</h2>
          <p class="bp">글자를 더 넣으면 결과가 줄어들어요.</p>
          {#each refine as r (r.q)}
            <button type="button" class="way" onclick={() => refineTo(r.q)}>
              <span class="rq">{r.q}</span>
              <span class="rn">결과 <b>{r.n}</b>개</span>
              <svg class="chev" aria-hidden="true" viewBox="0 0 24 24"><path d="M9 6l6 6-6 6" /></svg>
            </button>
          {/each}
          <button type="button" class="way" onclick={editSearch}>
            <span class="rq">직접 더 입력하기</span>
            <svg class="chev" aria-hidden="true" viewBox="0 0 24 24"><path d="M9 6l6 6-6 6" /></svg>
          </button>
        </section>
      {:else}
        <section class="box" aria-labelledby="cs-ways">
          <h2 id="cs-ways" class="bh">이렇게 찾을 수 있어요</h2>
          {#each WAYS as w}
            <button type="button" class="way tall" onclick={() => tryExample(w.example)}>
              <span class="wl">{w.label}</span>
              <span class="rq">{w.example}</span>
              <svg class="chev" aria-hidden="true" viewBox="0 0 24 24"><path d="M9 6l6 6-6 6" /></svg>
            </button>
          {/each}
        </section>
      {/if}

      <section class="box soft" aria-labelledby="cs-next">
        <h2 id="cs-next" class="bh plain">강의를 고르면</h2>
        <p class="np">같은 강의라도 분반마다 교수님, 요일, 시간, 장소가 달라요. 다음 화면에서 <b>지금 진행 중인 수업과 오늘 수업</b>을 먼저 보여 드려요.</p>
        <div class="preview" aria-hidden="true">
          {#each PREVIEW as p}
            <div class="pv">
              <span class="chip-st {p.kind}">{p.status}</span>
              <span class="pvn">{p.sec}</span>
              <span class="pvw">{p.when}</span>
            </div>
          {/each}
        </div>
      </section>
    </aside>
  </div>
{/if}

<style>
  .page {
    width: 1920px; height: 1080px; padding: 24px; display: grid; gap: 16px;
    grid-template-columns: 1096px 760px; grid-template-rows: 1032px;
  }
  .left { display: flex; flex-direction: column; gap: 14px; min-height: 0; }
  .retype {
    width: 200px; flex-shrink: 0; display: flex; align-items: center; justify-content: center; gap: 10px;
    border: 1px solid var(--line-2); border-radius: var(--r); background: var(--panel); color: var(--navy);
    font-size: 20px; font-weight: 800; cursor: pointer;
  }
  .retype svg { width: 28px; height: 28px; fill: none; stroke: var(--navy); stroke-width: 1.9; stroke-linecap: round; stroke-linejoin: round; }

  .panel { flex: 1; min-height: 0; border: 1px solid var(--line); border-radius: var(--r); display: flex; flex-direction: column; overflow: hidden; }
  .center { flex: 1; display: flex; flex-direction: column; align-items: center; justify-content: center; gap: 14px; padding: 24px; text-align: center; }
  .center b { font-size: 28px; font-weight: 800; letter-spacing: -0.02em; }
  .msg { font-size: 20px; color: #3f4552; }
  .big-msg { font-size: 32px; font-weight: 800; letter-spacing: -0.03em; }
  .ebox { width: 88px; height: 88px; border: 1px dashed #aeb4c0; border-radius: var(--r); display: grid; place-items: center; margin-bottom: 4px; }
  .ebox svg { width: 44px; height: 44px; fill: none; stroke: var(--ink-3); stroke-width: 1.7; stroke-linecap: round; stroke-linejoin: round; }

  .rhead { display: flex; align-items: center; gap: 12px; height: 76px; flex-shrink: 0; padding: 0 16px 0 24px; border-bottom: 1px solid var(--line); }
  .rt { font-size: 21px; font-weight: 800; }
  .cnt { font-family: var(--font-num); font-size: 20px; font-weight: 600; color: var(--ink-3); }
  .sorts { margin-left: auto; display: flex; gap: 6px; }
  .sorts button {
    height: 52px; padding: 0 18px; border: 1px solid var(--line-2); border-radius: var(--r-sm); background: var(--panel);
    color: var(--ink); font-size: 18px; font-weight: 700; cursor: pointer;
  }
  .sorts button.on { background: var(--navy); border-color: var(--navy); color: #fff; }
  .shead { display: flex; align-items: baseline; gap: 10px; padding: 18px 24px 14px; flex-shrink: 0; border-bottom: 1px solid var(--line); }
  .st { font-size: 18px; font-weight: 800; color: var(--navy); }
  .shead .cnt { font-size: 17px; }

  .list { flex: 1; min-height: 0; overflow-y: auto; display: flex; flex-direction: column; }
  .row {
    width: 100%; height: 96px; flex-shrink: 0; display: flex; align-items: center; gap: 20px; padding: 0 24px;
    border: 0; border-bottom: 1px solid var(--line); background: var(--panel); text-align: left; cursor: pointer;
  }
  .row.tall { height: 104px; }
  .row:active { background: var(--soft); }
  .book { width: 54px; height: 54px; flex-shrink: 0; border: 1px solid #c9d3ea; border-radius: var(--r-sm); background: var(--tint); display: grid; place-items: center; }
  .book svg { width: 28px; height: 28px; fill: none; stroke: var(--navy); stroke-width: 1.9; stroke-linecap: round; stroke-linejoin: round; }
  .tt { display: flex; flex-direction: column; gap: 5px; min-width: 0; }
  .nm { font-size: 27px; font-weight: 800; letter-spacing: -0.02em; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
  .nm.big { font-size: 28px; }
  .sb { font-size: 16px; color: var(--ink-2); }
  .sb b { font-family: var(--font-num); font-weight: 700; color: var(--ink); }
  .chev { width: 28px; height: 28px; margin-left: auto; flex-shrink: 0; fill: none; stroke: #8a909c; stroke-width: 2.2; stroke-linecap: round; stroke-linejoin: round; }

  .right { display: flex; flex-direction: column; gap: 16px; min-height: 0; }
  .box { border: 1px solid var(--line); border-radius: var(--r); background: var(--panel); display: flex; flex-direction: column; }
  .box.soft { flex: 1; min-height: 0; background: var(--soft); gap: 18px; padding: 24px; }
  .bh { margin: 0; padding: 22px 24px 16px; font-size: 21px; font-weight: 800; }
  .bh.plain { padding: 0; }
  .bp { margin: -8px 0 0; padding: 0 24px 18px; font-size: 19px; line-height: 1.55; color: #3f4552; }
  .way {
    height: 84px; display: flex; align-items: center; gap: 14px; padding: 0 24px; border: 0; border-top: 1px solid var(--line);
    background: var(--panel); text-align: left; cursor: pointer;
  }
  .way.tall { height: 92px; gap: 18px; }
  .way:active { background: var(--soft); }
  .way .chev { width: 26px; height: 26px; }
  .wl { width: 96px; flex-shrink: 0; font-size: 17px; font-weight: 700; color: #3f4552; }
  .rq { font-size: 25px; font-weight: 800; letter-spacing: -0.02em; color: var(--navy); }
  .way.tall .rq { font-size: 26px; }
  .rn { font-size: 17px; color: #3f4552; }
  .rn b { font-family: var(--font-num); color: var(--ink); }
  .np { margin: 0; font-size: 20px; line-height: 1.6; color: #3f4552; }
  .np b { color: var(--ink); }
  .preview { display: flex; flex-direction: column; gap: 10px; }
  .pv { height: 72px; display: flex; align-items: center; gap: 16px; padding: 0 18px; background: var(--panel); border: 1px solid var(--line); border-radius: var(--r); }
  .pvn { font-family: var(--font-num); font-size: 18px; font-weight: 700; width: 54px; flex-shrink: 0; }
  .pvw { font-size: 18px; color: #3f4552; }
  .chip-st { width: 104px; flex-shrink: 0; height: 34px; border-radius: var(--r-sm); font-size: 15px; font-weight: 800; display: flex; align-items: center; justify-content: center; }
</style>
