// 화면 키보드용 한글 조합(두벌식)과 검색용 도우미.
// 입력은 '누른 자모 목록'으로 들고 있다가 매번 처음부터 글자로 조립한다.
// 이렇게 하면 지우기가 자모 한 개씩 지워지고(휴대폰과 같음), 상태가 꼬이지 않는다.

const CHO = 'ㄱㄲㄴㄷㄸㄹㅁㅂㅃㅅㅆㅇㅈㅉㅊㅋㅌㅍㅎ';
const JUNG = 'ㅏㅐㅑㅒㅓㅔㅕㅖㅗㅘㅙㅚㅛㅜㅝㅞㅟㅠㅡㅢㅣ';
const JONG = ['', 'ㄱ', 'ㄲ', 'ㄳ', 'ㄴ', 'ㄵ', 'ㄶ', 'ㄷ', 'ㄹ', 'ㄺ', 'ㄻ', 'ㄼ', 'ㄽ', 'ㄾ', 'ㄿ', 'ㅀ', 'ㅁ', 'ㅂ', 'ㅄ', 'ㅅ', 'ㅆ', 'ㅇ', 'ㅈ', 'ㅊ', 'ㅋ', 'ㅌ', 'ㅍ', 'ㅎ'];

const VOWEL_PAIRS = { 'ㅗㅏ': 'ㅘ', 'ㅗㅐ': 'ㅙ', 'ㅗㅣ': 'ㅚ', 'ㅜㅓ': 'ㅝ', 'ㅜㅔ': 'ㅞ', 'ㅜㅣ': 'ㅟ', 'ㅡㅣ': 'ㅢ' };
const FINAL_PAIRS = { 'ㄱㅅ': 'ㄳ', 'ㄴㅈ': 'ㄵ', 'ㄴㅎ': 'ㄶ', 'ㄹㄱ': 'ㄺ', 'ㄹㅁ': 'ㄻ', 'ㄹㅂ': 'ㄼ', 'ㄹㅅ': 'ㄽ', 'ㄹㅌ': 'ㄾ', 'ㄹㅍ': 'ㄿ', 'ㄹㅎ': 'ㅀ', 'ㅂㅅ': 'ㅄ' };
const SPLIT = {};
for (const [k, v] of Object.entries({ ...VOWEL_PAIRS, ...FINAL_PAIRS })) SPLIT[v] = [k[0], k[1]];

const BASE = 0xac00;
const isSyllable = (ch) => ch >= '가' && ch <= '힣';
export const isConsonant = (ch) => CHO.includes(ch) || (JONG.includes(ch) && ch !== '');
export const isVowel = (ch) => JUNG.includes(ch);

/** 자모 목록 → 글자. 예: ['ㅈ','ㅓ','ㅇ','ㅂ','ㅗ'] → '정보' */
export function assemble(keys) {
  let out = '';
  let cho = null, jung = null, jong = null;

  const flush = () => {
    if (cho && jung) {
      out += String.fromCharCode(BASE + (CHO.indexOf(cho) * 21 + JUNG.indexOf(jung)) * 28 + JONG.indexOf(jong ?? ''));
    } else {
      out += (cho ?? '') + (jung ?? '');
    }
    cho = jung = jong = null;
  };

  for (const k of keys) {
    if (isConsonant(k)) {
      if (cho && jung && !jong) {
        if (JONG.includes(k)) jong = k; // ㄸ ㅃ ㅉ 은 받침이 될 수 없음
        else { flush(); cho = k; }
      } else if (jong) {
        const pair = FINAL_PAIRS[jong + k];
        if (pair) jong = pair;
        else { flush(); cho = k; }
      } else {
        flush();
        cho = CHO.includes(k) ? k : null;
        if (!cho) out += k; // ㄳ 같은 겹받침 자모를 직접 넣은 경우
      }
    } else if (isVowel(k)) {
      if (jong) {
        // 받침이 다음 글자의 첫소리로 넘어간다 (겹받침이면 뒤쪽만)
        const parts = SPLIT[jong];
        let next;
        if (parts) { jong = parts[0]; next = parts[1]; } else { next = jong; jong = null; }
        flush();
        cho = next; jung = k;
      } else if (jung) {
        const pair = VOWEL_PAIRS[jung + k];
        if (pair) jung = pair;
        else { flush(); jung = k; }
      } else if (cho) {
        jung = k;
      } else {
        jung = k;
      }
    } else {
      flush();
      out += k;
    }
  }
  flush();
  return out;
}

/** 글자 → 자모 목록 (assemble의 반대). 실제 키보드로 입력했거나 예시 버튼을 눌렀을 때 쓴다. */
export function disassemble(text) {
  const keys = [];
  const push = (j) => { if (SPLIT[j]) keys.push(...SPLIT[j]); else keys.push(j); };
  for (const ch of text) {
    if (isSyllable(ch)) {
      const code = ch.charCodeAt(0) - BASE;
      keys.push(CHO[Math.floor(code / 588)]);
      push(JUNG[Math.floor((code % 588) / 28)]);
      const t = JONG[code % 28];
      if (t) push(t);
    } else if (SPLIT[ch]) {
      push(ch);
    } else {
      keys.push(ch);
    }
  }
  return keys;
}

/** 첫소리만. 예: '정보기술관' → 'ㅈㅂㄱㅅㄱ' (한글이 아닌 글자는 그대로) */
export function chosung(text) {
  let out = '';
  for (const ch of text) out += isSyllable(ch) ? CHO[Math.floor((ch.charCodeAt(0) - BASE) / 588)] : ch;
  return out;
}

const DOUBLE_TO_SINGLE = { 'ㄲ': 'ㄱ', 'ㄸ': 'ㄷ', 'ㅃ': 'ㅂ', 'ㅆ': 'ㅅ', 'ㅉ': 'ㅈ' };
/** 건물 목록의 첫 글자 칩용. 숫자로 시작하면 '숫자'. */
export function initialOf(name) {
  const c = chosung(name.trim()[0] ?? '');
  if (/[0-9]/.test(c)) return '숫자';
  return DOUBLE_TO_SINGLE[c] ?? c;
}

const isChosungOnly = (q) => q.length > 0 && [...q].every((c) => CHO.includes(c));

// 입력 중인 마지막 글자가 이름 글자의 앞부분인지 ('정보기ㅅ' 의 'ㅅ' 은 '술'의 앞부분)
function charStartsWith(full, part) {
  if (full === part) return true;
  const a = disassemble(full), b = disassemble(part);
  return b.length <= a.length && b.every((k, i) => k === a[i]);
}

/**
 * 이름 안에서 검색어가 맞는 범위 [시작, 끝]. 없으면 null.
 * - 마지막 글자는 덜 친 상태여도 맞는 것으로 본다 ('정보기ㅅ' → '정보기술관'의 앞 4글자)
 * - 첫소리만 쳤으면 첫소리로 비교한다 ('ㅈㅂㄱ' → '정보기')
 */
export function matchRange(name, query) {
  const q = query.trim();
  if (!q) return null;
  const hit = rangeOf(name, [...q]);
  if (hit) return hit;
  // 치는 중에는 다음 글자의 첫소리가 앞 글자 받침으로 붙어 보인다 ('정보ㄱ' → '정복').
  // 마지막 글자의 받침을 떼어 다음 글자의 시작으로 한 번 더 비교한다.
  const keys = disassemble(q);
  const last = keys[keys.length - 1];
  const lastCh = q.slice(-1);
  if (isSyllable(lastCh) && (lastCh.charCodeAt(0) - BASE) % 28 !== 0) {
    const alt = assemble(keys.slice(0, -1)) + last;
    if (alt !== q) return rangeOf(name, [...alt]);
  }
  return null;
}

function rangeOf(name, qs) {
  const q = qs.join('');
  const chars = [...name];
  const useCho = isChosungOnly(q);
  const hay = useCho ? [...chosung(name)] : chars;
  for (let i = 0; i + qs.length <= hay.length; i++) {
    let ok = true;
    for (let j = 0; j < qs.length; j++) {
      const h = hay[i + j], c = qs[j];
      const last = j === qs.length - 1;
      if (h === c) continue;
      if (last && !useCho && charStartsWith(h, c)) continue;
      ok = false;
      break;
    }
    if (ok) return [i, i + qs.length];
  }
  return null;
}

/** 강조 표시용으로 이름을 세 조각으로 나눈다 */
export function splitByRange(name, range) {
  const chars = [...name];
  if (!range) return { pre: name, hit: '', post: '' };
  return {
    pre: chars.slice(0, range[0]).join(''),
    hit: chars.slice(range[0], range[1]).join(''),
    post: chars.slice(range[1]).join('')
  };
}

/** 받침에 따라 '으로' / '로'. 예: 정보기술관 → 으로, 미래관 → 으로, 자작마루 → 로 */
export function withRo(word) {
  const ch = word.trim().slice(-1);
  if (isSyllable(ch)) {
    const jong = (ch.charCodeAt(0) - BASE) % 28;
    return word + (jong === 0 || jong === 8 ? '로' : '으로'); // 8 = ㄹ 받침
  }
  return word + '(으)로';
}

/** 받침에 따라 '으로' / '로' — 첫소리 칩 제목용 ('ㅈ으로 시작하는 건물') */
export function josaRoForJamo(j) {
  return 'ㄹ'.includes(j) ? '로' : '으로';
}
