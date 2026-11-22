<script>
  // 강의로 찾기 진행 단계 (1 강의 고르기 → 2 분반 고르기 → 3 길안내)
  /** @type {{ step: 1 | 2 | 3 }} */
  let { step } = $props();
  const STEPS = ['강의 고르기', '분반 고르기', '길안내'];
</script>

<ol aria-label="진행 단계">
  {#each STEPS as label, i}
    {#if i > 0}<li class="bar" aria-hidden="true"></li>{/if}
    <li class:on={i + 1 === step} class:done={i + 1 < step} aria-current={i + 1 === step ? 'step' : undefined}>
      <span class="n">{#if i + 1 < step}<svg role="img" aria-label="완료" viewBox="0 0 24 24"><path d="M5 12l5 5L20 7" /></svg>{:else}{i + 1}{/if}</span>{label}
    </li>
  {/each}
</ol>

<style>
  ol { margin: 0; padding: 0; list-style: none; display: flex; align-items: center; gap: 10px; }
  li:not(.bar) {
    display: flex; align-items: center; gap: 8px; height: 44px; padding: 0 14px 0 8px;
    border: 1px solid var(--line-2); border-radius: var(--r-sm); color: var(--ink-2); font-size: 17px; font-weight: 700;
  }
  .n {
    width: 28px; height: 28px; border-radius: 50%; border: 1px solid #b4bac6;
    font-family: var(--font-num); font-size: 15px; display: flex; align-items: center; justify-content: center;
  }
  li.on { background: var(--navy); border-color: var(--navy); color: #fff; }
  li.on .n { background: #fff; color: var(--navy); border-color: #fff; }
  li.done .n { background: var(--line); border-color: var(--line); }
  li.done svg { width: 16px; height: 16px; fill: none; stroke: #3f4552; stroke-width: 3; stroke-linecap: round; stroke-linejoin: round; }
  .bar { width: 18px; height: 1px; background: #b4bac6; }
</style>
