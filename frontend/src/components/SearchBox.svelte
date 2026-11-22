<script>
  // 큰 검색창. 글자는 화면 키보드(typing)로 넣고, 개발할 때는 실제 키보드로도 칠 수 있다.
  /** @type {{ typing: ReturnType<typeof import('../lib/typing.svelte.js').createTyping>, id: string, placeholder: string, label: string, onsubmit?: () => void, onclear?: () => void, onfocus?: () => void, muted?: boolean, trailing?: import('svelte').Snippet }} */
  let { typing, id, placeholder, label, onsubmit, onclear, onfocus, muted = false, trailing } = $props();
</script>

<div class="box">
  <label for={id} class="field" class:muted>
    <svg aria-hidden="true" class="mag" viewBox="0 0 24 24"><circle cx="11" cy="11" r="7" /><path d="M20 20l-4-4" /></svg>
    <input
      {id}
      type="text"
      inputmode="none"
      autocomplete="off"
      spellcheck="false"
      aria-label={label}
      {placeholder}
      value={typing.text}
      class:filled={!typing.empty}
      oninput={(e) => typing.set(e.currentTarget.value)}
      onkeydown={(e) => { if (e.key === 'Enter') onsubmit?.(); }}
      onfocus={onfocus}
    />
    {#if !typing.empty}
      <button type="button" class="clear" aria-label="입력 지우기" onclick={() => { typing.clear(); onclear?.(); }}>
        <svg viewBox="0 0 24 24" aria-hidden="true"><path d="M6 6l12 12M18 6L6 18" /></svg>
      </button>
    {/if}
  </label>
  {#if trailing}{@render trailing()}{/if}
</div>

<style>
  .box { display: flex; gap: 12px; height: 84px; flex-shrink: 0; }
  .field {
    flex: 1; min-width: 0; display: flex; align-items: center; gap: 16px; padding: 0 12px 0 24px;
    border: 2px solid var(--navy); border-radius: var(--r); background: var(--panel); cursor: text;
  }
  .mag { width: 30px; height: 30px; flex-shrink: 0; fill: none; stroke: var(--navy); stroke-width: 2.2; stroke-linecap: round; }
  input {
    flex: 1; min-width: 0; height: 60px; border: 0; outline: none; background: transparent; padding: 0;
    font-family: inherit; font-size: 26px; color: var(--ink); caret-color: var(--navy);
  }
  .muted { border: 1px solid #b4bac6; padding-left: 25px; }
  .muted input { font-size: 30px; }
  input::placeholder { color: #8a909c; }
  input.filled { font-weight: 700; letter-spacing: -0.01em; }
  .clear {
    width: 60px; height: 60px; flex-shrink: 0; border: 0; border-radius: var(--r-sm); background: #f1f3f7;
    display: grid; place-items: center; cursor: pointer;
  }
  .clear svg { width: 26px; height: 26px; stroke: var(--ink-2); stroke-width: 2.4; stroke-linecap: round; fill: none; }
  .clear:active { background: #e4e8ef; }
</style>
