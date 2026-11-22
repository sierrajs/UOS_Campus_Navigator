<script>
  // 홈 위에 덮는 화면 틀. 검색·공지 화면은 1920×1080 키오스크 화면 기준으로 그렸고,
  // 창 크기가 다르면 비율을 지킨 채 통째로 줄이거나 늘린다 (남는 곳은 흰색).
  /** @type {{ label: string, children: import('svelte').Snippet }} */
  let { label, children } = $props();

  let vw = $state(1920);
  let vh = $state(1080);
  const scale = $derived(Math.min(vw / 1920, vh / 1080));
  const left = $derived((vw - 1920 * scale) / 2);
  const top = $derived((vh - 1080 * scale) / 2);
</script>

<svelte:window bind:innerWidth={vw} bind:innerHeight={vh} />

<div class="cover" role="dialog" aria-modal="true" aria-label={label}>
  <div class="stage" style="transform: translate({left}px, {top}px) scale({scale})">
    {@render children()}
  </div>
</div>

<style>
  .cover { position: fixed; inset: 0; z-index: 2000; background: var(--page); overflow: hidden; }
  .stage {
    position: absolute; left: 0; top: 0; width: 1920px; height: 1080px; transform-origin: 0 0;
    font-size: 19px; line-height: 1.5;
  }
</style>
