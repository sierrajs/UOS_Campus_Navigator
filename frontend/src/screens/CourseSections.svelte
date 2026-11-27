<script>
  // 강의로 찾기 2단계: 분반 고르기. 지금 진행 중 → 오늘 이따가 → 오늘 끝남 → 오늘 없음 순서로 보여 준다.
  import { onMount } from 'svelte';
  import { api } from '../lib/api.js';
  import { BUILDING_BY_ID, catOf } from '../lib/buildings.js';
  import { withRo } from '../lib/hangul.js';
  import { now, DAYS, WEEK, sectionStatus, groupMeetings, spanText, clockText, roomLabel } from '../lib/schedule.js';
  import PageHead from '../components/PageHead.svelte';
  import Stepper from '../components/Stepper.svelte';
  import MiniMap from '../components/MiniMap.svelte';
  import CourseLookupSource from '../components/CourseLookupSource.svelte';

  /** @type {{ course: { name: string }, kiosk: any, source: 'cache' | 'live', onsourcechange: (source: 'cache' | 'live') => void, onback: () => void, onroute: (id: string) => void }} */
  let { course, kiosk, source, onsourcechange, onback, onroute } = $props();

  let sections = $state([]);
  let loading = $state(true);
  let error = $state('');
  let day = $state('전체');
  let selectedKey = $state(null);

  // 시각은 30초마다 다시 읽어 '진행 중' 표시를 맞춘다
  let at = $state(now());
  onMount(() => {
    const t = setInterval(() => { at = now(); }, 30_000);
    return () => clearInterval(t);
  });
  const today = $derived(DAYS[at.getDay()]);
  const nowMin = $derived(at.getHours() * 60 + at.getMinutes());

  $effect(() => {
    const name = course.name;
    const mode = source;
    const controller = new AbortController();
    sections = [];
    error = '';
    selectedKey = null;
    loading = true;
    api.courseSections(name, mode, controller.signal)
      .then((res) => {
        if (!controller.signal.aborted) sections = res.sections ?? [];
      })
      .catch((e) => {
        if (!controller.signal.aborted) error = e.message || '분반 정보를 받지 못했어요. 잠시 후 다시 해 주세요.';
      })
      .finally(() => {
        if (!controller.signal.aborted) loading = false;
      });
    return () => controller.abort();
  });

  const rows = $derived(
    sections
      .map((s) => ({ key: `${s.subjectNo}-${s.section}`, s, st: sectionStatus(s, at), groups: groupMeetings(s.meetings ?? []) }))
      .sort((a, b) => a.st.order - b.st.order || (a.st.start ?? 0) - (b.st.start ?? 0) || a.s.section.localeCompare(b.s.section))
  );

  const DAY_CHIPS = $derived(['전체', ...(WEEK.includes(today) ? [`오늘 (${today})`] : []), ...WEEK]);
  const dayOf = (chip) => (chip.startsWith('오늘') ? today : chip);
  const visible = $derived(day === '전체' ? rows : rows.filter((r) => r.s.meetings.some((m) => m.day === dayOf(day))));

  // 고른 분반: 기본은 맨 위 (보통 '진행 중'이나 다음 수업)
  const selected = $derived(visible.find((r) => r.key === selectedKey) ?? visible[0] ?? null);

  // 고른 분반의 수업 장소 카드: 오늘 수업이 있는 장소를 맨 위로
  const cards = $derived.by(() => {
    if (!selected) return [];
    return selected.groups
      .map((g) => {
        const isToday = g.days.includes(today);
        let chip = { kind: 'day', text: g.days.length === 1 ? `${g.days[0]}요일` : g.days.join('·') };
        if (isToday && g.span) {
          chip = nowMin < g.span.start ? { kind: 'later', text: `오늘 · ${clockText(g.span.start)}` }
            : nowMin < g.span.end ? { kind: 'now', text: '오늘 · 진행 중' }
            : { kind: 'done', text: '오늘 · 끝남' };
        } else if (isToday) {
          chip = { kind: 'later', text: '오늘' };
        }
        const b = g.building;
        return {
          ...g, isToday, chip,
          bid: b?.id ?? null,
          bname: (b?.id && BUILDING_BY_ID.get(b.id)?.short) || b?.name || '장소 미정',
          cat: b?.id ? catOf(b.id) : null,
          routable: !!b?.id && b.routable !== false
        };
      })
      .sort((a, b) => Number(b.isToday) - Number(a.isToday));
  });

  const primary = $derived(cards.find((c) => c.bid) ?? null);
  const secondaryIds = $derived([...new Set(cards.filter((c) => c.bid && c.bid !== primary?.bid).map((c) => c.bid))]);
  const secondaryTags = $derived(Object.fromEntries(cards.filter((c) => c.bid && c.bid !== primary?.bid).map((c) => [c.bid, `${c.days.join('·')} · ${c.bid} ${c.bname}`])));
  const primaryTag = $derived(primary ? `${primary.isToday ? '오늘' : primary.days.join('·')} · ${primary.bid} ${primary.bname}` : undefined);

  const whenText = (g) => `${g.days.join('·') || '요일 미정'} ${spanText(g.span)}`;
</script>

<div class="page">
  <section class="left" aria-labelledby="sec-title">
    <PageHead id="sec-title" title={course.name} backLabel="다시 검색" {onback}>
      {#snippet right()}<Stepper step={2} />{/snippet}
    </PageHead>

    <div class="info">
      <span>분반 <b class="num">{sections.length}</b>개</span>
      <span class="sep" aria-hidden="true"></span>
      <span class="clock">
        <svg aria-hidden="true" viewBox="0 0 24 24"><circle cx="12" cy="12" r="9" /><path d="M12 7v5l3 2" /></svg>
        지금 <b>{today}요일 {clockText(nowMin)}</b> · 오늘 수업 순서로 보여 드려요
      </span>
      <div class="source-control"><CourseLookupSource {source} onchange={onsourcechange} /></div>
    </div>

    <div class="days" role="group" aria-label="요일로 거르기">
      {#each DAY_CHIPS as c}
        <button type="button" class="chip" class:on={day === c} class:wide={c.length > 1} aria-pressed={day === c} onclick={() => (day = c)}>{c}</button>
      {/each}
    </div>

    <div class="table" role="listbox" aria-label="분반 목록">
      <div class="thead" aria-hidden="true">
        <span>오늘</span><span>분반</span><span>요일 · 시간</span><span>장소</span><span>교수</span><span></span>
      </div>
      {#if loading}
        <div class="center" role="status">{source === 'live' ? '학교 API에서 분반을 조회하는 중이에요…' : '분반 정보를 받는 중이에요…'}</div>
      {:else if error}
        <div class="center"><b>{error}</b></div>
      {:else if visible.length === 0}
        <div class="center"><b>{sections.length ? `${dayOf(day)}요일에 수업하는 분반이 없어요` : '이번 학기에 열린 분반이 없어요'}</b></div>
      {:else}
        <div class="tbody">
          {#each visible as r (r.key)}
            <button
              type="button"
              role="option"
              class="tr"
              class:on={selected?.key === r.key}
              aria-selected={selected?.key === r.key}
              onclick={() => (selectedKey = r.key)}
            >
              <span class="c-st">{#if r.st.kind !== 'none'}<span class="chip-st {r.st.kind}">{r.st.label}</span>{/if}</span>
              <span class="c-no num">{r.s.section}</span>
              <span class="stack">
                {#each r.groups as g (g.key)}
                  <span class="when">{g.days.join('·') || '요일 미정'} <span class="num">{spanText(g.span)}</span></span>
                {/each}
              </span>
              <span class="stack">
                {#each r.groups as g (g.key)}
                  {@const cat = g.building?.id ? catOf(g.building.id) : null}
                  <span class="where">
                    {#if g.building?.id}<span class="badge-num {cat.cls} sm">{g.building.id}</span>{/if}
                    <span class="bn">{(g.building?.id && BUILDING_BY_ID.get(g.building.id)?.short) || g.building?.name || '장소 미정'}</span>
                    <span class="rm num">{roomLabel(g.building?.id, g.room)}</span>
                  </span>
                {/each}
              </span>
              <span class="prof">{r.s.professor ?? ''}</span>
              <svg class="chev" aria-hidden="true" viewBox="0 0 24 24"><path d="M9 6l6 6-6 6" /></svg>
            </button>
          {/each}
        </div>
      {/if}
    </div>
  </section>

  <aside class="right" aria-labelledby="sec-picked">
    <div class="rh">
      <h2 id="sec-picked">선택한 분반</h2>
      {#if selected}<span class="who"><span class="num">{selected.s.section}</span>분반{selected.s.professor ? ` · ${selected.s.professor} 교수` : ''}</span>{/if}
    </div>
    <MiniMap
      height={400}
      primary={primary?.bid ?? null}
      {primaryTag}
      secondary={secondaryIds}
      {secondaryTags}
      here={kiosk?.location ?? null}
      label={primary ? `수업 장소 ${cards.map((c) => c.bname).join(', ')}와 현위치를 표시한 캠퍼스 지도` : '현위치를 표시한 캠퍼스 지도'}
    />

    <div class="cards">
      {#if selected}
        <span class="cl">이 분반 수업 장소 <b class="num">{cards.length}</b>곳</span>
        {#each cards as c (c.key)}
          <div class="card" class:today={c.isToday}>
            <div class="ctop">
              <span class="chip-st {c.chip.kind}">{c.chip.text}</span>
              <span class="cw">{c.days.join('·') || '요일 미정'} <span class="num">{spanText(c.span)}</span></span>
            </div>
            <div class="cplace">
              {#if c.bid}<span class="badge-num {c.cat.cls} md">{c.bid}</span>{/if}
              <span class="cbn">{c.bname}</span>
              <span class="crm num">{roomLabel(c.bid, c.room)}</span>
              {#if !c.isToday}
                <button type="button" class="go-sm" disabled={!c.routable} onclick={() => onroute(c.bid)}>{c.routable ? '길안내' : '안내 준비 중'}</button>
              {/if}
            </div>
            {#if c.isToday}
              <button type="button" class="go" disabled={!c.routable} onclick={() => onroute(c.bid)}>
                <svg aria-hidden="true" viewBox="0 0 24 24"><path d="M5 12h14M13 6l6 6-6 6" /></svg>
                {c.routable ? `${withRo(c.bname)} 길안내` : '이 건물은 길안내를 준비 중이에요'}
              </button>
            {/if}
          </div>
        {/each}
      {:else if !loading}
        <p class="hint">왼쪽에서 분반을 고르세요.</p>
      {/if}
    </div>
  </aside>
</div>

<style>
  .page {
    width: 1920px; height: 1080px; padding: 24px; display: grid; gap: 16px;
    grid-template-columns: 1096px 760px; grid-template-rows: 1032px;
  }
  .left { display: flex; flex-direction: column; gap: 14px; min-height: 0; }
  .num { font-family: var(--font-num); }

  .info { display: flex; align-items: center; gap: 14px; min-height: 48px; flex-shrink: 0; font-size: 19px; color: #3f4552; }
  .info b { color: var(--ink); }
  .source-control { margin-left: auto; }
  .sep { width: 1px; height: 18px; background: #c9cfd9; }
  .clock { display: flex; align-items: center; gap: 8px; }
  .clock svg { width: 20px; height: 20px; fill: none; stroke: #3f4552; stroke-width: 2; stroke-linecap: round; stroke-linejoin: round; }

  .days { display: flex; gap: 6px; height: 56px; flex-shrink: 0; }
  .chip {
    flex: 1 1 0; height: 56px; border: 1px solid var(--line-2); border-radius: var(--r-sm); background: var(--panel);
    color: var(--ink); font-size: 21px; font-weight: 700; cursor: pointer;
  }
  .chip.wide { flex-grow: 1.4; }
  .chip.on { background: var(--navy); border-color: var(--navy); color: #fff; }

  .table { flex: 1; min-height: 0; border: 1px solid var(--line); border-radius: var(--r); display: flex; flex-direction: column; overflow: hidden; }
  .thead, .tr { display: grid; grid-template-columns: 140px 64px 270px minmax(0, 1fr) 104px 28px; column-gap: 16px; align-items: center; }
  .thead { height: 48px; flex-shrink: 0; padding: 0 22px; background: var(--soft); border-bottom: 1px solid var(--line); font-size: 16px; font-weight: 700; color: #3f4552; }
  .tbody { flex: 1; min-height: 0; overflow-y: auto; }
  .tr {
    width: 100%; min-height: 84px; padding: 14px 22px; border: 0; border-bottom: 1px solid var(--line);
    background: var(--panel); text-align: left; cursor: pointer;
  }
  .tr:active { background: var(--soft); }
  .tr.on { background: var(--tint); box-shadow: inset 0 0 0 2px var(--navy); }
  .c-st { display: flex; }
  .c-st .chip-st { height: 36px; padding: 0 12px; font-size: 16px; }
  .c-no { font-size: 26px; font-weight: 700; }
  .stack { display: flex; flex-direction: column; gap: 10px; min-width: 0; }
  .when { font-size: 21px; font-weight: 700; white-space: nowrap; }
  .when .num { font-weight: 600; }
  .where { display: flex; align-items: center; gap: 10px; min-width: 0; }
  .badge-num.sm { width: 30px; height: 30px; font-size: 14px; }
  .bn { font-size: 21px; font-weight: 700; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
  .rm { font-size: 18px; color: var(--ink-2); white-space: nowrap; }
  .prof { font-size: 19px; }
  .chev { width: 26px; height: 26px; fill: none; stroke: #8a909c; stroke-width: 2.2; stroke-linecap: round; stroke-linejoin: round; }
  .center { flex: 1; display: flex; align-items: center; justify-content: center; padding: 24px; text-align: center; font-size: 22px; color: #3f4552; }
  .center b { font-size: 26px; color: var(--ink); }

  .right { display: flex; flex-direction: column; min-height: 0; overflow: hidden; border: 1px solid var(--line); border-radius: var(--r); background: var(--panel); }
  .rh { display: flex; align-items: baseline; gap: 12px; padding: 22px 24px 16px; }
  .rh h2 { margin: 0; font-size: 21px; font-weight: 800; }
  .who { font-size: 19px; font-weight: 700; }
  .cards { flex: 1; min-height: 0; overflow-y: auto; display: flex; flex-direction: column; gap: 14px; padding: 22px 24px 24px; }
  .cl { font-size: 18px; font-weight: 700; color: #3f4552; }
  .cl b { color: var(--ink); }
  .card { border: 1px solid var(--line-2); border-radius: var(--r); padding: 18px 20px; display: flex; flex-direction: column; gap: 14px; flex-shrink: 0; }
  .card.today { border: 2px solid var(--navy); }
  .ctop { display: flex; align-items: center; gap: 12px; }
  .ctop .chip-st { height: 34px; padding: 0 12px; font-size: 16px; }
  .cw { font-size: 22px; font-weight: 800; }
  .cw .num { font-weight: 700; }
  .cplace { display: flex; align-items: center; gap: 12px; min-width: 0; }
  .badge-num.md { width: 44px; height: 44px; font-size: 18px; }
  .cbn { font-size: 28px; font-weight: 800; letter-spacing: -0.02em; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
  .crm { font-size: 22px; font-weight: 600; color: #3f4552; white-space: nowrap; }
  .go-sm {
    margin-left: auto; height: 60px; padding: 0 22px; flex-shrink: 0; border: 1px solid #c9cfd9; border-radius: var(--r);
    background: var(--panel); color: var(--navy); font-size: 20px; font-weight: 800; cursor: pointer;
  }
  .go {
    height: 76px; border: 0; border-radius: var(--r); background: var(--navy); color: #fff; font-size: 24px; font-weight: 800;
    display: flex; align-items: center; justify-content: center; gap: 12px; cursor: pointer;
  }
  .go:active { background: #2c3b63; }
  .go svg { width: 26px; height: 26px; fill: none; stroke: #fff; stroke-width: 2.4; stroke-linecap: round; stroke-linejoin: round; }
  .go:disabled, .go-sm:disabled { background: var(--soft); color: var(--ink-3); border: 1px solid var(--line); cursor: default; }
  .go:disabled svg { stroke: var(--ink-3); }
  .hint { margin: 0; font-size: 20px; color: #3f4552; }
</style>
