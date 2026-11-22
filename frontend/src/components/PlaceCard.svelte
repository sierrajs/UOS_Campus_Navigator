<script>
  import { BUILDING_BY_ID } from '../lib/buildings.js';

  /** @type {{ id: string, onclose: () => void, ongo: (id: string) => void }} */
  let { id, onclose, ongo } = $props();

  const b = $derived(BUILDING_BY_ID.get(id));
</script>

{#if b}
  <section class="place" aria-live="polite">
    <div class="head">
      <div class="badge-num {b.cat.cls}">{b.id}</div>
      <div class="title">
        <span class="cat {b.cat.cls}">{b.cat.label}</span>
        <b>{b.short}</b>
        <span class="sub">{b.oldName ? `옛 이름 ${b.oldName}` : `${b.id}번 건물 · 강의실 표기 ${b.id}-101`}</span>
      </div>
      <button class="close" type="button" aria-label="닫기" onclick={onclose}>
        <svg viewBox="0 0 24 24"><path d="M6 6l12 12M18 6L6 18" /></svg>
      </button>
    </div>
    <button class="go" type="button" onclick={() => ongo(b.id)}>
        <svg viewBox="0 0 24 24" aria-hidden="true"><path d="M5 12h14M13 6l6 6-6 6" /></svg>
        여기로 길안내
      </button>
  </section>
{/if}

<style>
  .place {
    position: absolute; left: 20px; bottom: 20px; z-index: 850; width: min(26rem, calc(100% - 6.5em));
    background: var(--panel); border: 1px solid var(--line-2); border-radius: var(--r); padding: 18px 20px;
    display: grid; gap: 14px; box-shadow: 0 8px 24px rgba(20, 28, 48, .10);
  }
  .head { display: flex; align-items: center; gap: 14px; }
  .head .badge-num { width: 2.8em; height: 2.8em; font-size: 1.1em; }
  .title { min-width: 0; display: grid; gap: 2px; }
  .cat { font-size: .8em; font-weight: 700; }
  .cat.aca { color: var(--aca-mark); }
  .cat.fac { color: var(--fac-mark); }
  .title b { font-size: 1.35em; font-weight: 800; letter-spacing: -0.02em; line-height: 1.2; }
  .sub { font-size: .86em; color: var(--ink-3); }
  .close {
    margin-left: auto; align-self: flex-start; width: 2.4em; height: 2.4em; flex-shrink: 0;
    border: 1px solid var(--line); background: var(--panel); border-radius: var(--r);
    display: grid; place-items: center; cursor: pointer;
  }
  .close svg { width: 1em; height: 1em; stroke: var(--ink-2); stroke-width: 2.4; stroke-linecap: round; }
  .go {
    border: 0; border-radius: var(--r); background: var(--navy); color: #fff; font-weight: 700; font-size: 1.05em;
    padding: .85em 1em; cursor: pointer; display: flex; align-items: center; justify-content: center; gap: 10px;
  }
  .go:active { transform: scale(.99); }
  .go svg { width: 1.15em; height: 1.15em; stroke: currentColor; fill: none; stroke-width: 2.4; stroke-linecap: round; stroke-linejoin: round; }
</style>
