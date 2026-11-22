<script>
  // 작은 위치 지도 (SVG). 고른 건물은 노란색, 다른 요일 건물은 주황 점선, 현위치는 빨간 점.
  import { MINI_BUILDINGS, MINI_BY_ID, MINI_OTHERS, MINI_WALKS, MINI_VIEWBOX, project } from '../lib/minimap.js';
  import { BUILDING_BY_ID } from '../lib/buildings.js';

  /**
   * primaryTag / secondaryTags 를 주지 않으면 고른 건물에 '번호 이름' 이름표를 단다.
   * @type {{ height?: number, primary?: string | null, primaryTag?: string, secondary?: string[], secondaryTags?: Record<string, string>, here?: {latitude:number, longitude:number} | null, label?: string, onpick?: (id: string) => void }}
   */
  let { height = 500, primary = null, primaryTag, secondary = [], secondaryTags = {}, here = null, label = '캠퍼스 위치 지도', onpick } = $props();

  const FAC = new Set(['7', '12', '21', '27']);
  const herePt = $derived(here ? project(here.longitude, here.latitude) : null);
  const nameOf = (id) => `${id} ${BUILDING_BY_ID.get(id)?.short ?? ''}`;
  // 이름표 너비: 글자 수로 어림 (지도 단위)
  const widthOf = (text) => [...text].reduce((w, ch) => w + (/[0-9 ·]/.test(ch) ? 9 : 16), 26);

  const tags = $derived.by(() => {
    const out = [];
    for (const id of secondary) {
      const b = MINI_BY_ID.get(id);
      if (b && id !== primary) { const text = secondaryTags[id] ?? nameOf(id); out.push({ id, kind: 'sec', text, x: b.cx, y: b.cy, w: widthOf(text) }); }
    }
    const p = primary ? MINI_BY_ID.get(primary) : null;
    if (p) { const text = primaryTag ?? nameOf(primary); out.push({ id: primary, kind: 'pri', text, x: p.cx, y: p.cy, w: widthOf(text) }); }
    return out;
  });
</script>

<div class="mini" style="height: {height}px">
  <svg role="img" aria-label={label} viewBox={MINI_VIEWBOX} preserveAspectRatio="xMidYMid meet">
    <path d={MINI_WALKS} class="walk" />
    <path d={MINI_OTHERS} class="etc" />
    {#each MINI_BUILDINGS as b (b.id)}
      {@const isP = b.id === primary}
      {@const isS = !isP && secondary.includes(b.id)}
      <!-- svelte-ignore a11y_click_events_have_key_events, a11y_no_static_element_interactions -->
      <path
        d={b.d}
        class={isP ? 'm-pri' : isS ? 'm-sec' : FAC.has(b.id) ? 'm-fac' : 'm-aca'}
        onclick={onpick ? () => onpick(b.id) : undefined}
        style:cursor={onpick ? 'pointer' : undefined}
      />
    {/each}

    {#if herePt}
      <circle cx={herePt[0]} cy={herePt[1]} r="17" class="here-ring" />
      <circle cx={herePt[0]} cy={herePt[1]} r="8" class="here-dot" />
      <rect x={herePt[0] - 34} y={herePt[1] - 48} width="68" height="26" rx="2" class="here-tag" />
      <text x={herePt[0]} y={herePt[1] - 29.5} text-anchor="middle" class="here-text">현위치</text>
    {/if}

    {#each tags as t (t.kind + t.id)}
      <rect x={t.x - t.w / 2} y={t.y - 54} width={t.w} height="28" rx="2" class="tag {t.kind}" />
      <text x={t.x} y={t.y - 34.5} text-anchor="middle" class="tag-text {t.kind}">{t.text}</text>
    {/each}
  </svg>
  <span class="osm">© OpenStreetMap</span>
</div>

<style>
  .mini { position: relative; background: var(--floor); border-top: 1px solid var(--line); border-bottom: 1px solid var(--line); flex-shrink: 0; }
  svg { display: block; width: 100%; height: 100%; }
  .walk { fill: none; stroke: #fff; stroke-width: 5; stroke-linecap: round; stroke-linejoin: round; }
  .etc { fill: #d3d7de; }
  .m-aca { fill: #c9d6f6; stroke: #93a9e2; stroke-width: 1; }
  .m-fac { fill: #bfe6d9; stroke: #7fbfaa; stroke-width: 1; }
  .m-pri { fill: #ffd45c; stroke: #c99512; stroke-width: 3; }
  .m-sec { fill: #ffe9c7; stroke: #8a4300; stroke-width: 2; stroke-dasharray: 6 4; }
  .here-ring { fill: rgba(215, 55, 61, .18); }
  .here-dot { fill: var(--here); stroke: #fff; stroke-width: 3; }
  .here-tag { fill: var(--here); }
  .here-text { fill: #fff; font-family: var(--font-ui); font-size: 15px; font-weight: 800; }
  .tag.pri { fill: var(--navy); }
  .tag.sec { fill: #fff; stroke: #8a4300; stroke-width: 1.5; }
  .tag-text { font-family: var(--font-ui); font-size: 16px; font-weight: 800; }
  .tag-text.pri { fill: #fff; }
  .tag-text.sec { fill: #8a4300; }
  .osm {
    position: absolute; right: 8px; bottom: 6px; font-size: 12px; color: var(--ink-2);
    background: rgba(255, 255, 255, .85); padding: 2px 6px; border-radius: 2px;
  }
</style>
