<script>
  // 화면 키보드: 한글 두벌식 + 숫자. 글자는 typing 에 넣는다.
  /** @type {{ typing: ReturnType<typeof import('../lib/typing.svelte.js').createTyping>, onsearch: () => void, mode?: 'ko' | 'num', allowNumbers?: boolean, height?: number }} */
  let { typing, onsearch, mode = $bindable('ko'), allowNumbers = true, height = 300 } = $props();

  let shift = $state(false);

  const ROW1 = [...'ㅂㅈㄷㄱㅅㅛㅕㅑㅐㅔ'];
  const ROW1_SHIFT = [...'ㅃㅉㄸㄲㅆㅛㅕㅑㅒㅖ'];
  const ROW2 = [...'ㅁㄴㅇㄹㅎㅗㅓㅏㅣ'];
  const ROW3 = [...'ㅋㅌㅊㅍㅠㅜㅡ'];
  const NUM1 = [...'12345'];
  const NUM2 = [...'67890'];

  function press(k) {
    typing.press(k);
    shift = false; // 쌍자음은 한 번만 적용
  }
  function search() {
    shift = false;
    onsearch();
  }
</script>

<div class="kb" role="group" aria-label="화면 키보드" style="height: {height}px">
  {#if mode === 'ko'}
    <div class="row">
      {#each shift ? ROW1_SHIFT : ROW1 as k}
        <button type="button" class="key" onclick={() => press(k)}>{k}</button>
      {/each}
    </div>
    <div class="row" style="padding: 0 52px">
      {#each ROW2 as k}<button type="button" class="key" onclick={() => press(k)}>{k}</button>{/each}
    </div>
    <div class="row">
      <button type="button" class="key fn" style="flex-grow: 1.6" aria-pressed={shift} class:on={shift} onclick={() => (shift = !shift)}>쌍자음</button>
      {#each ROW3 as k}<button type="button" class="key" onclick={() => press(k)}>{k}</button>{/each}
      <button type="button" class="key fn" style="flex-grow: 1.6" aria-label="한 글자 지우기" onclick={() => typing.backspace()}>지우기</button>
    </div>
    <div class="row">
      {#if allowNumbers}
        <button type="button" class="key fn" style="flex-grow: 1.4; font-size: 20px" aria-label="숫자 자판으로 바꾸기" onclick={() => (mode = 'num')}>123</button>
      {/if}
      <button type="button" class="key fn" style="flex-grow: 5" onclick={() => press(' ')}>띄어쓰기</button>
      <button type="button" class="key go" style="flex-grow: 2.6" onclick={search}>검색</button>
    </div>
  {:else}
    <div class="row">{#each NUM1 as k}<button type="button" class="key num" onclick={() => press(k)}>{k}</button>{/each}</div>
    <div class="row">{#each NUM2 as k}<button type="button" class="key num" onclick={() => press(k)}>{k}</button>{/each}</div>
    <div class="row">
      <button type="button" class="key fn" style="flex-grow: 1.2; font-size: 22px" aria-label="한글 자판으로 바꾸기" onclick={() => (mode = 'ko')}>한글</button>
      <button type="button" class="key fn" style="flex-grow: 1.2; font-size: 22px" aria-label="한 글자 지우기" onclick={() => typing.backspace()}>지우기</button>
      <button type="button" class="key go" style="flex-grow: 1.6; font-size: 24px" onclick={search}>검색</button>
    </div>
  {/if}
</div>

<style>
  .kb {
    flex-shrink: 0; display: flex; flex-direction: column; gap: 8px; padding: 16px;
    background: var(--soft); border: 1px solid var(--line); border-radius: var(--r);
  }
  .row { flex: 1; display: flex; gap: 8px; min-height: 0; }
  .key {
    flex: 1 1 0; min-width: 0; border: 1px solid #dde1e8; border-radius: var(--r-sm); background: var(--panel);
    color: var(--ink); font-size: 26px; font-weight: 600; cursor: pointer; touch-action: manipulation;
  }
  .key:active { background: var(--tint); }
  .fn { font-size: 19px; }
  .fn.on { background: var(--tint); border-color: var(--navy); color: var(--navy); }
  .num { font-family: var(--font-num); font-size: 34px; }
  .go { background: var(--navy); border-color: var(--navy); color: #fff; font-size: 22px; font-weight: 700; }
  .go:active { background: #2c3b63; }
</style>
