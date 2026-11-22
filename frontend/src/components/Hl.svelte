<script>
  // 검색어와 맞는 부분을 노란 형광펜으로 표시
  import { matchRange, splitByRange } from '../lib/hangul.js';

  /** @type {{ text: string, query: string }} */
  let { text, query } = $props();
  const parts = $derived(splitByRange(text, query ? matchRange(text, query) : null));
</script>

{parts.pre}{#if parts.hit}<mark class="hl">{parts.hit}</mark>{/if}{parts.post}
