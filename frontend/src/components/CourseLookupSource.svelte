<script>
  /** @type {{ source: 'cache' | 'live', onchange: (source: 'cache' | 'live') => void }} */
  let { source, onchange } = $props();
</script>

<div class="source" role="group" aria-label="조회 방식">
  <span aria-hidden="true">조회 방식</span>
  <button type="button" aria-pressed={source === 'cache'} onclick={() => onchange('cache')}>캐시</button>
  <button type="button" aria-pressed={source === 'live'} onclick={() => onchange('live')}>실시간</button>
</div>

<style>
  .source { display: flex; align-items: center; gap: 8px; flex-shrink: 0; }
  span { margin-right: 4px; color: var(--ink-2); font-size: 18px; font-weight: 700; }
  button {
    min-width: 88px; min-height: 48px; padding: 0 14px;
    border: 1px solid var(--line-2); border-radius: var(--r-sm);
    background: var(--panel); color: var(--ink); font-size: 18px; font-weight: 800; cursor: pointer;
  }
  button[aria-pressed='true'] { border-color: var(--navy); background: var(--navy); color: #fff; }
</style>
