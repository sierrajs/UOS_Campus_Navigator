// 화면 여러 곳이 같이 쓰는 상태 (Svelte 5 runes)
export const ui = $state({
  screen: 'home',     // 'home' | 'building' | 'course' | 'notices'
  screenKey: 0,       // 같은 화면을 다시 열 때 처음 상태로 새로 그리기 위한 번호
  noticeId: null,     // 공지 화면에서 처음 펼칠 공지
  selectedId: null,   // 홈 지도에서 선택한 건물 번호
  focusRequest: 0,    // 홈 지도가 선택한 건물로 이동해야 할 때 1씩 늘린다
  route: null,        // 지도에 그린 경로: { buildingId, coords: [[위도, 경도]...], distanceM, durationSec }
  avoidStairs: false,
  mapSource: null,    // 지도 표시를 띄운 찾기 화면: 'building' | 'course' | null (오른쪽 버튼 강조용)
  toast: ''           // 잠깐 뜨는 안내 문구
});

let toastTimer = null;

export function showToast(message) {
  ui.toast = message;
  clearTimeout(toastTimer);
  toastTimer = setTimeout(() => { ui.toast = ''; }, 2600);
}

export function selectBuilding(id) {
  // 지도·목록에서 다른 건물을 직접 고르면 찾기 결과 표시는 끝난 것으로 본다
  if (ui.selectedId !== id) clearRoute();
  ui.selectedId = id;
}

export function clearSelection() {
  ui.selectedId = null;
  clearRoute();
}

export function setAvoidStairs(avoidStairs) {
  ui.avoidStairs = avoidStairs;
  if (ui.screen === 'home') void refreshRoute();
}

/** 경로와 버튼 강조를 함께 지운다 (버튼 색 = 지금 지도에 찾기 결과 경로가 있음) */
export function clearRoute() {
  routeToken += 1; // 아직 오는 중인 경로 응답은 버린다
  routeRequest = null;
  ui.route = null;
  ui.mapSource = null;
}

let routeToken = 0;
let routeRequest = null;

/** 홈 위에 덮는 화면 열기 */
export function openScreen(screen, opts = {}) {
  ui.screen = screen;
  ui.screenKey += 1;
  ui.noticeId = opts.noticeId ?? null;
}

/** '처음으로': 지도에 새로 띄운 것 없이 돌아오면 버튼 강조도 기본으로 */
export function goHome() {
  ui.screen = 'home';
  clearRoute();
}

/** 다른 화면에서 고른 건물을 홈 지도에 보여 준다 (경로 없이 위치만) */
export function showOnMap(buildingId, message) {
  ui.screen = 'home';
  clearRoute();
  ui.selectedId = buildingId;
  ui.focusRequest += 1;
  if (message) showToast(message);
}

/**
 * 홈 지도로 돌아가 키오스크 → 건물 경로를 그린다.
 * fetchRoute(): 서버 Route 응답(geometry 포함)을 돌려주는 함수.
 * source: 경로를 띄운 찾기 화면 ('building' | 'course' | null) — 오른쪽 버튼 강조용
 */
export function showRoute(buildingId, fetchRoute, source = null) {
  ui.screen = 'home';
  ui.selectedId = buildingId;
  routeRequest = { buildingId, fetchRoute, source };
  return refreshRoute();
}

export async function refreshRoute() {
  if (!routeRequest) return;
  const { buildingId, fetchRoute, source } = routeRequest;
  const token = ++routeToken;
  ui.route = null;
  ui.mapSource = source;
  try {
    const r = await fetchRoute();
    if (token !== routeToken) return; // 그사이 처음으로 가거나 다른 건물을 골랐다
    ui.route = {
      buildingId,
      coords: (r.geometry?.coordinates ?? []).map(([lng, lat]) => [lat, lng]),
      distanceM: r.distanceM,
      durationSec: r.estimatedDurationSec,
      stairs: r.preferences?.avoidStairs,
      // 도착 지점 이름 (예: '창공관 중앙 현관'). 건물 이름과 같으면 따로 보여 주지 않는다
      toLabel: r.destination?.label ?? null
    };
  } catch (err) {
    if (token !== routeToken) return;
    // 경로를 못 받으면 건물 위치(장소 카드)만 보여 주고 이유를 알린다
    ui.mapSource = null;
    ui.focusRequest += 1;
    showToast(err?.message || '길을 찾지 못했습니다. 건물 위치만 보여 드려요.');
  }
}
