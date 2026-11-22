// 검색창 하나의 입력 상태. 화면 키보드와 검색창이 같이 쓴다.
import { assemble, disassemble } from './hangul.js';

export function createTyping(max = 30) {
  let keys = $state([]);
  const text = $derived(assemble(keys));
  return {
    get text() { return text; },
    get empty() { return keys.length === 0; },
    press(k) { if (text.length < max || keys.length === 0) keys = [...keys, k]; },
    backspace() { keys = keys.slice(0, -1); },
    clear() { keys = []; },
    /** 실제 키보드로 쳤거나 예시 버튼을 눌렀을 때 */
    set(value) { keys = disassemble(value.slice(0, max)); }
  };
}
