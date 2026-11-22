<script>
  // 홈이 아닌 화면의 맨 윗줄: [처음으로] 제목 ......... (오른쪽 칸)
  /** @type {{ title: string, id?: string, backLabel?: string, onback: () => void, right?: import('svelte').Snippet }} */
  let { title, id = 'page-title', backLabel = '처음으로', onback, right } = $props();
</script>

<div class="head">
  <button type="button" class="back" onclick={onback}>
    <svg aria-hidden="true" viewBox="0 0 24 24"><path d="M15 6l-6 6 6 6" /></svg>
    {backLabel}
  </button>
  <h1 {id}>{title}</h1>
  {#if right}<div class="right">{@render right()}</div>{/if}
</div>

<style>
  .head { display: flex; align-items: center; gap: 18px; height: 64px; flex-shrink: 0; min-width: 0; }
  .back {
    height: 60px; display: flex; align-items: center; gap: 8px; padding: 0 20px 0 14px; flex-shrink: 0;
    border: 1px solid var(--line-2); border-radius: var(--r); background: var(--panel);
    color: var(--navy); font-size: 19px; font-weight: 700; cursor: pointer;
  }
  .back:active { background: var(--soft); }
  .back svg { width: 24px; height: 24px; fill: none; stroke: var(--navy); stroke-width: 2.2; stroke-linecap: round; stroke-linejoin: round; }
  h1 {
    margin: 0; font-size: 34px; font-weight: 800; letter-spacing: -0.03em; color: var(--navy);
    white-space: nowrap; overflow: hidden; text-overflow: ellipsis; min-width: 0;
  }
  .right { margin-left: auto; flex-shrink: 0; }
</style>
