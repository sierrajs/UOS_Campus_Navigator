<script>
  // 공지사항: 왼쪽 목록, 오른쪽 내용. 글자 크게, 소리로 듣기, 관련 건물을 지도에서 보기.
  import { onDestroy } from 'svelte';
  import { CONFIG } from '../lib/config.js';
  import { BUILDING_BY_ID } from '../lib/buildings.js';
  import { now } from '../lib/schedule.js';
  import PageHead from '../components/PageHead.svelte';

  /** @type {{ notices: any[], initialId?: string | null, onhome: () => void, onmap: (buildingId: string) => void }} */
  let { notices = [], initialId = null, onhome, onmap } = $props();

  let selectedId = $state(null);
  let large = $state(false);
  let speaking = $state(false);

  const index = $derived(Math.max(0, notices.findIndex((n) => n.id === (selectedId ?? initialId))));
  const current = $derived(notices[index] ?? null);

  const dateFmt = new Intl.DateTimeFormat('en-CA', { timeZone: 'Asia/Seoul', year: 'numeric', month: '2-digit', day: '2-digit' });
  const dateOf = (iso) => { try { return dateFmt.format(new Date(iso)); } catch { return ''; } };
  const isNew = (n) => {
    const age = now().getTime() - new Date(n.startsAt).getTime();
    return age >= 0 && age <= CONFIG.newNoticeDays * 86400_000;
  };
  const paragraphs = (body) => (body ?? '').split('\n').map((p) => p.trim()).filter(Boolean);
  const related = $derived((current?.relatedBuildingIds ?? []).map((id) => ({ id, b: BUILDING_BY_ID.get(id) })));

  // 소리로 듣기: 브라우저 음성 합성. 한국어 음성이 없는 기기면 버튼을 끈다.
  const synth = typeof window !== 'undefined' ? window.speechSynthesis : null;
  let hasKorean = $state(!!synth);
  if (synth) {
    const check = () => {
      const voices = synth.getVoices();
      // 목록이 아직 안 왔으면(빈 배열) 일단 켜 두고, 오면 한국어가 있는지 본다
      hasKorean = voices.length === 0 || voices.some((v) => v.lang?.toLowerCase().startsWith('ko'));
    };
    check();
    synth.addEventListener?.('voiceschanged', check);
    onDestroy(() => synth.removeEventListener?.('voiceschanged', check));
  }

  function stopSpeech() {
    if (synth) synth.cancel();
    speaking = false;
  }

  function speak() {
    if (!synth || !current) return;
    if (speaking) { stopSpeech(); return; }
    synth.cancel();
    const u = new SpeechSynthesisUtterance(`${current.title}. ${paragraphs(current.body).join(' ')}`);
    u.lang = 'ko-KR';
    u.rate = 0.95;
    const ko = synth.getVoices().find((v) => v.lang?.toLowerCase().startsWith('ko'));
    if (ko) u.voice = ko;
    u.onend = () => { speaking = false; };
    u.onerror = () => { speaking = false; };
    speaking = true;
    synth.speak(u);
  }

  function go(i) {
    if (i < 0 || i >= notices.length) return;
    stopSpeech();
    selectedId = notices[i].id;
  }

  onDestroy(stopSpeech);
</script>

<div class="page" class:large>
  <section class="left" aria-labelledby="nt-title">
    <PageHead id="nt-title" title="공지사항" onback={onhome} />

    <div class="list-panel">
      <div class="lh">
        <span class="lt">게시 중인 공지</span>
        <span class="cnt">{notices.length}</span>
        <span class="ord">최신순</span>
      </div>
      {#if notices.length === 0}
        <div class="none">지금 게시 중인 공지가 없어요.</div>
      {:else}
        <div class="list" role="listbox" aria-label="공지 목록">
          {#each notices as n, i (n.id)}
            <button type="button" role="option" class="row" class:on={i === index} aria-selected={i === index} onclick={() => go(i)}>
              <span class="ico" aria-hidden="true"><svg viewBox="0 0 24 24"><path d="M3 11v2a1 1 0 0 0 1 1h2l5 4V6L6 10H4a1 1 0 0 0-1 1z" /><path d="M15.5 8.5a5 5 0 0 1 0 7M18.5 5.5a9 9 0 0 1 0 13" /></svg></span>
              <span class="txt">
                <span class="meta">
                  {#if isNew(n)}<span class="new">새 공지</span>{/if}
                  <span class="date">{dateOf(n.startsAt)}</span>
                </span>
                <span class="title">{n.title}</span>
                {#if n.body}<span class="pre">{paragraphs(n.body).join(' ')}</span>{/if}
              </span>
              <svg class="chev" aria-hidden="true" viewBox="0 0 24 24"><path d="M9 6l6 6-6 6" /></svg>
            </button>
          {/each}
        </div>
      {/if}
    </div>
  </section>

  <article class="right" aria-labelledby="nt-detail">
    <div class="dh">
      <span class="dt">공지 내용</span>
      <button type="button" class="tool" aria-pressed={large} onclick={() => (large = !large)}>
        <span aria-hidden="true" class="ga">가<small>{large ? '−' : '+'}</small></span>
        {large ? '글자 보통' : '글자 크게'}
      </button>
      <button type="button" class="tool" aria-pressed={speaking} disabled={!synth || !hasKorean || !current} onclick={speak}>
        <svg aria-hidden="true" viewBox="0 0 24 24"><path d="M11 5L6 9H3v6h3l5 4z" />{#if speaking}<path d="M16 9l5 6M21 9l-5 6" />{:else}<path d="M15.5 8.5a5 5 0 0 1 0 7M18.5 5.5a9 9 0 0 1 0 13" />{/if}</svg>
        {!synth || !hasKorean ? '소리 지원 안 됨' : speaking ? '그만 듣기' : '소리로 듣기'}
      </button>
    </div>

    {#if current}
      <div class="body" aria-live="polite">
        <div class="meta big">
          {#if isNew(current)}<span class="new">새 공지</span>{/if}
          <span class="date">{dateOf(current.startsAt)} 게시{#if current.endsAt}{` · ${dateOf(current.endsAt)}까지`}{/if}</span>
        </div>
        <h2 id="nt-detail">{current.title}</h2>
        <div class="rule"></div>
        {#each paragraphs(current.body) as p}<p>{p}</p>{/each}

        {#if current.closedEdgeIds?.length}
          <div class="closure">
            <span class="cl-mark" aria-hidden="true"></span>
            <span>이 공지로 <b>통행이 막힌 길 {current.closedEdgeIds.length}곳</b>은 지도에 빨간 선으로 표시되고, 길안내는 그 길을 피해 돌아가요.</span>
          </div>
        {/if}

        {#if related.length}
          <div class="related">
            <span class="rl">관련 건물</span>
            {#each related as r (r.id)}
              <button type="button" class="rb" onclick={() => onmap(r.id)}>
                <span class="badge-num {r.b?.cat.cls ?? 'aca'}">{r.id}</span>
                <span class="rn">{r.b?.short ?? `${r.id}번 건물`}</span>
                <span class="rv">지도에서 보기</span>
                <svg aria-hidden="true" viewBox="0 0 24 24"><path d="M9 6l6 6-6 6" /></svg>
              </button>
            {/each}
          </div>
        {/if}
      </div>

      <div class="nav">
        <button type="button" class="prev" disabled={index === 0} onclick={() => go(index - 1)}>
          <svg aria-hidden="true" viewBox="0 0 24 24"><path d="M15 6l-6 6 6 6" /></svg>
          {index === 0 ? '이전 공지 없음' : '이전 공지'}
        </button>
        <button type="button" class="next" disabled={index >= notices.length - 1} onclick={() => go(index + 1)}>
          {index >= notices.length - 1 ? '마지막 공지' : '다음 공지'}
          <span class="pos">{index + 1} / {notices.length}</span>
          <svg aria-hidden="true" viewBox="0 0 24 24"><path d="M9 6l6 6-6 6" /></svg>
        </button>
      </div>
    {:else}
      <div class="none">표시할 공지가 없어요.</div>
    {/if}
  </article>
</div>

<style>
  .closure {
    display: flex; align-items: center; gap: 14px; margin-top: 22px; padding: 16px 20px;
    background: #fdecec; border: 1px solid #f3c4c6; border-radius: var(--r); color: #7a1d22; font-size: .95em; line-height: 1.5;
  }
  .closure b { font-weight: 800; }
  .cl-mark { position: relative; width: 26px; height: 26px; flex-shrink: 0; border-radius: 50%; background: var(--here); box-shadow: 0 0 0 2px #fff; }
  .cl-mark::after { content: ""; position: absolute; left: 6px; right: 6px; top: 11.5px; height: 3px; border-radius: 1px; background: #fff; }
  .page {
    width: 1920px; height: 1080px; padding: 24px; display: grid; gap: 16px;
    grid-template-columns: 1096px 760px; grid-template-rows: 1032px;
  }
  .left { display: flex; flex-direction: column; gap: 14px; min-height: 0; }

  .list-panel { flex: 1; min-height: 0; border: 1px solid var(--line); border-radius: var(--r); display: flex; flex-direction: column; overflow: hidden; }
  .lh { display: flex; align-items: baseline; gap: 10px; height: 64px; flex-shrink: 0; padding: 20px 24px 0; border-bottom: 1px solid var(--line); }
  .lt { font-size: 20px; font-weight: 800; }
  .cnt { font-family: var(--font-num); font-size: 19px; font-weight: 600; color: var(--ink-3); }
  .ord { margin-left: auto; font-size: 17px; font-weight: 700; color: #3f4552; }
  .list { flex: 1; min-height: 0; overflow-y: auto; display: flex; flex-direction: column; }
  .row {
    width: 100%; flex-shrink: 0; display: flex; align-items: flex-start; gap: 20px; padding: 26px 24px;
    border: 0; border-bottom: 1px solid var(--line); background: var(--panel); text-align: left; cursor: pointer;
  }
  .row:active { background: var(--soft); }
  .row.on { background: var(--tint); box-shadow: inset 0 0 0 2px var(--navy); }
  .ico { width: 54px; height: 54px; flex-shrink: 0; border: 1px solid #f1d3a9; border-radius: var(--r-sm); background: var(--notice-bg); display: grid; place-items: center; }
  .ico svg { width: 28px; height: 28px; fill: none; stroke: var(--notice); stroke-width: 2; stroke-linecap: round; stroke-linejoin: round; }
  .txt { flex: 1; min-width: 0; display: flex; flex-direction: column; gap: 8px; }
  .meta { display: flex; align-items: center; gap: 12px; }
  .new { height: 28px; padding: 0 10px; border-radius: var(--r-sm); background: var(--here); color: #fff; font-size: 15px; font-weight: 800; display: flex; align-items: center; }
  .date { font-family: var(--font-num); font-size: 18px; font-weight: 600; color: #3f4552; }
  .title { font-size: 27px; font-weight: 800; letter-spacing: -0.02em; line-height: 1.3; }
  .pre { font-size: 19px; line-height: 1.5; color: #3f4552; overflow: hidden; display: -webkit-box; -webkit-line-clamp: 1; line-clamp: 1; -webkit-box-orient: vertical; }
  .chev { width: 28px; height: 28px; flex-shrink: 0; align-self: center; fill: none; stroke: #8a909c; stroke-width: 2.2; stroke-linecap: round; stroke-linejoin: round; }
  .none { flex: 1; display: flex; align-items: center; justify-content: center; font-size: 24px; color: #3f4552; padding: 24px; }

  .right { border: 1px solid var(--line); border-radius: var(--r); background: var(--panel); display: flex; flex-direction: column; overflow: hidden; min-height: 0; }
  .dh { display: flex; align-items: center; gap: 10px; height: 88px; flex-shrink: 0; padding: 0 20px 0 24px; border-bottom: 1px solid var(--line); }
  .dt { font-size: 21px; font-weight: 800; margin-right: auto; }
  .tool {
    height: 56px; display: flex; align-items: center; gap: 8px; padding: 0 16px; border: 1px solid var(--line-2);
    border-radius: var(--r-sm); background: var(--panel); color: var(--navy); font-size: 18px; font-weight: 700; cursor: pointer;
  }
  .tool[aria-pressed='true'] { background: var(--tint); border-color: var(--navy); }
  .tool:disabled { color: var(--ink-3); background: var(--soft); cursor: default; }
  .tool svg { width: 24px; height: 24px; fill: none; stroke: currentColor; stroke-width: 2; stroke-linecap: round; stroke-linejoin: round; }
  .ga { font-size: 22px; font-weight: 800; line-height: 1; }
  .ga small { font-size: 15px; }

  .body { flex: 1; min-height: 0; overflow-y: auto; display: flex; flex-direction: column; gap: 20px; padding: 32px 32px 24px; }
  .meta.big .new { height: 32px; padding: 0 12px; font-size: 16px; }
  .meta.big .date { font-size: 20px; }
  h2 { margin: 0; font-size: 38px; font-weight: 800; letter-spacing: -0.03em; line-height: 1.3; }
  .rule { height: 1px; background: var(--line); flex-shrink: 0; }
  p { margin: 0; font-size: 25px; line-height: 1.75; }
  .large h2 { font-size: 46px; }
  .large p { font-size: 32px; line-height: 1.7; }

  .related { display: flex; flex-direction: column; gap: 10px; margin-top: 8px; }
  .rl { font-size: 17px; font-weight: 700; color: #3f4552; }
  .rb {
    height: 76px; display: flex; align-items: center; gap: 14px; padding: 0 18px; border: 1px solid var(--line-2);
    border-radius: var(--r); background: var(--panel); text-align: left; cursor: pointer;
  }
  .rb:active { background: var(--soft); }
  .rb .badge-num { width: 44px; height: 44px; font-size: 18px; }
  .rn { font-size: 24px; font-weight: 800; letter-spacing: -0.02em; }
  .rv { margin-left: auto; font-size: 19px; font-weight: 700; color: var(--navy); }
  .rb svg { width: 24px; height: 24px; fill: none; stroke: var(--navy); stroke-width: 2.2; stroke-linecap: round; stroke-linejoin: round; }

  .nav { display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 12px; padding: 20px 24px 24px; border-top: 1px solid var(--line); flex-shrink: 0; }
  .nav button {
    height: 76px; display: flex; align-items: center; justify-content: center; gap: 10px; border-radius: var(--r);
    font-size: 21px; cursor: pointer;
  }
  .nav svg { width: 26px; height: 26px; fill: none; stroke: currentColor; stroke-width: 2.2; stroke-linecap: round; stroke-linejoin: round; }
  .prev { border: 1px solid var(--line-2); background: var(--panel); color: var(--navy); font-weight: 700; }
  .next { border: 0; background: var(--navy); color: #fff; font-weight: 800; }
  .next:active { background: #2c3b63; }
  .pos { font-family: var(--font-num); font-size: 18px; font-weight: 600; color: #c9d1e6; }
  .nav button:disabled { border: 1px solid var(--line); background: var(--soft); color: var(--ink-3); cursor: default; }
  .nav button:disabled .pos { color: var(--ink-3); }
</style>
