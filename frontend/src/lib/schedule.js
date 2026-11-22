// 시각 계산: 지금 시각, 교시 → 시각, 분반의 '오늘' 상태.
import { CONFIG } from './config.js';

export const DAYS = ['일', '월', '화', '수', '목', '금', '토'];
export const WEEK = ['월', '화', '수', '목', '금', '토'];

// 목업에서는 고정 시각을 기준으로 시계를 흘린다 (화면을 연 뒤로 실제처럼 시간이 지나감)
const bootReal = Date.now();
const bootFake = CONFIG.useMock && CONFIG.demoNow ? new Date(CONFIG.demoNow).getTime() : null;
export function now() {
  return bootFake == null ? new Date() : new Date(bootFake + (Date.now() - bootReal));
}

const hm = (min) => `${String(Math.floor(min / 60)).padStart(2, '0')}:${String(min % 60).padStart(2, '0')}`;
const toMin = (s) => { const [h, m] = s.split(':').map(Number); return h * 60 + m; };

/** 교시 목록 → { start, end } (자정부터 분). 교시 정보가 없으면 null */
export function periodSpan(periods) {
  if (!periods?.length) return null;
  const { firstStart, stepMin, lengthMin } = CONFIG.periods;
  const base = toMin(firstStart);
  const lo = Math.min(...periods), hi = Math.max(...periods);
  return { start: base + (lo - 1) * stepMin, end: base + (hi - 1) * stepMin + lengthMin };
}

export const spanText = (span) => (span ? `${hm(span.start)}–${hm(span.end)}` : '시간 미정');
export const clockText = (min) => hm(min);

/**
 * 한 분반의 오늘 상태.
 * now: 오늘 수업이 지금 진행 중 / later: 오늘 이따가 / done: 오늘 수업이 끝남 / none: 오늘 수업 없음
 */
export function sectionStatus(section, at = now()) {
  const today = DAYS[at.getDay()];
  const nowMin = at.getHours() * 60 + at.getMinutes();
  const spans = section.meetings
    .filter((m) => m.day === today)
    .map((m) => periodSpan(m.periods))
    .filter(Boolean)
    .sort((a, b) => a.start - b.start);
  if (!spans.length) return { kind: 'none', order: 3, label: '' };
  const cur = spans.find((s) => s.start <= nowMin && nowMin < s.end);
  if (cur) return { kind: 'now', order: 0, label: '진행 중', start: cur.start };
  const next = spans.find((s) => s.start > nowMin);
  if (next) return { kind: 'later', order: 1, label: `오늘 ${hm(next.start)}`, start: next.start };
  return { kind: 'done', order: 2, label: '오늘 끝남', start: spans[0].start };
}

/**
 * 같은 장소·같은 교시인 요일을 한 줄로 묶는다.
 * [{월 1,2 19-101}, {수 1,2 19-101}] → [{days:['월','수'], span, building, room}]
 */
export function groupMeetings(meetings) {
  const groups = [];
  for (const m of meetings) {
    const span = periodSpan(m.periods);
    const key = `${m.building?.id}|${m.room}|${span?.start}|${span?.end}`;
    let g = groups.find((x) => x.key === key);
    if (!g) {
      g = { key, days: [], span, building: m.building, room: m.room, spaceName: m.spaceName };
      groups.push(g);
    }
    if (m.day && !g.days.includes(m.day)) g.days.push(m.day);
  }
  for (const g of groups) g.days.sort((a, b) => WEEK.indexOf(a) - WEEK.indexOf(b));
  return groups;
}

/** 건물 번호 + 호실 → '19-101' (WISE 시간표 표기와 같음) */
export const roomLabel = (buildingId, room) => (room ? (buildingId ? `${buildingId}-${room}` : room) : '');
