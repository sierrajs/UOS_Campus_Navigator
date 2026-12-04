<script>
  import { setAvoidStairs, ui } from '../lib/ui.svelte.js';
</script>

<label class="preference">
  <input type="checkbox" checked={ui.avoidStairs} onchange={(event) => setAvoidStairs(event.currentTarget.checked)} />
  계단 피하기
</label>

<style>
  .preference {
    display: flex; align-items: center; gap: .65em; min-height: 44px;
    width: fit-content; color: var(--ink); font-weight: 700; cursor: pointer;
  }
  input { width: 1.15em; height: 1.15em; margin: 0; accent-color: var(--navy); }
</style>
