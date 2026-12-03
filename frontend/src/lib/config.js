const requestedKioskId = new URLSearchParams(globalThis.location?.search).get('kioskId');
const demoKioskIds = ['kiosk-01', 'kiosk-02', 'kiosk-03'];

export const CONFIG = {
  kioskId: demoKioskIds.includes(requestedKioskId) ? requestedKioskId : 'kiosk-01',
  apiBase: (import.meta.env.VITE_API_BASE?.trim() || '/v1').replace(/\/+$/, ''),
  useMock: false,           // true: lib/api.js의 MockApi 사용, false: 명세대로 서버 호출
  idleResetMs: 90 * 1000,  // 이 시간 동안 입력이 없으면 홈 화면으로 되돌림
  tickerMs: 6000,          // 상단 공지가 바뀌는 간격
  noticePollMs: 3000,      // 공지와 통제 구간을 다시 조회하는 간격
  searchDebounceMs: 250,   // 검색창 입력 후 서버에 묻기까지 기다리는 시간
  newNoticeDays: 3,        // 게시한 지 이 날짜 안이면 '새 공지'

  // 목업으로 볼 때만 쓰는 고정 시각. 주말에 열어도 '진행 중', '오늘' 표시를 확인할 수 있게 수요일 오전으로 둔다.
  // useMock이 false면 무시하고 실제 시각을 쓴다. 목업에서도 실제 시각을 보려면 null.
  demoNow: '2026-11-11T10:32:00+09:00',

  // 교시 → 시각. 명세의 meetings[].periods는 교시 번호만 주므로 화면에서 시각으로 바꾼다.
  // [가정] 1교시 09:00 시작, 교시마다 1시간, 수업 50분. 학교 시간표 기준이 확인되면 이 값만 고친다.
  periods: { firstStart: '09:00', stepMin: 60, lengthMin: 50 }
};
