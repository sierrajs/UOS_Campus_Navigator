// 화면 코드는 api.* 만 부른다. CONFIG.useMock을 끄면 OpenAPI 명세의 경로로 요청한다.
// 응답 형식은 목업과 서버가 같다 (명세 기준). 목업만 덧붙이는 필드는 이름 앞에 x가 붙는다.
import { CONFIG } from './config.js';
import { CAMPUS } from './campus-data.js';
import { BUILDINGS } from './buildings.js';
import { MOCK_COURSES } from './mock-courses.js';
import { matchRange, chosung } from './hangul.js';
import { sectionStatus } from './schedule.js';
import { mockRoute, nodePosition } from './route-mock.js';

// 예시 공지 (목업). 실제 공지는 GET /notices?kioskId= 로 받는다. startsAt 최신순.
// closedEdgeIds: 게시 중 양방향 통행을 막는 보행 그래프 구간 (명세 Notice.closedEdgeIds).
// 지도에 빨간 선으로 표시되고, 길안내는 이 구간을 피해 돌아간다.
const MOCK_NOTICES = [
  {
    id: 'n-20261125-01', title: '본관 앞 보행로 보수 공사',
    body: '보도블록 교체 공사로 본관 앞 광장에서 남쪽으로 내려가는 보행로를 12월 12일(금)까지 지날 수 없습니다.\n길안내는 공사 구간을 피해 돌아가는 길로 안내합니다.',
    startsAt: '2026-11-25T09:00:00+09:00', endsAt: '2026-12-12T18:00:00+09:00',
    relatedBuildingIds: ['7'], kioskIds: [], closedEdgeIds: ['E054'], updatedAt: '2026-11-25T08:30:00+09:00'
  },
  {
    id: 'n-20261110-01', title: '정보기술관 1층 정면 출입구 공사',
    body: '11월 10일(월)부터 21일(금)까지 정보기술관 1층 정면 출입구를 쓸 수 없습니다.\n공사 기간에는 건물 옆쪽 출입구를 이용해 주세요.',
    startsAt: '2026-11-10T09:00:00+09:00', endsAt: '2026-11-21T18:00:00+09:00',
    relatedBuildingIds: ['19'], kioskIds: [], updatedAt: '2026-11-10T08:30:00+09:00'
  },
  {
    id: 'n-20261109-01', title: '21세기관 뒤편 보행로 일부 통제',
    body: '축제 무대 철거 작업으로 21세기관 뒤편 보행로가 12월 5일(금)까지 통제됩니다.\n다른 길로 돌아가 주세요.',
    startsAt: '2026-11-09T09:00:00+09:00', endsAt: '2026-12-05T18:00:00+09:00',
    relatedBuildingIds: ['15'], kioskIds: [], closedEdgeIds: ['E166', 'E169'], updatedAt: '2026-11-09T08:30:00+09:00'
  },
  {
    id: 'n-20261105-01', title: '기말고사 기간 중앙도서관 24시간 개방',
    body: '12월 8일(월)부터 19일(금)까지 중앙도서관 열람실을 24시간 운영합니다.',
    startsAt: '2026-11-05T09:00:00+09:00', endsAt: '2026-12-19T23:59:00+09:00',
    relatedBuildingIds: ['21'], kioskIds: [], updatedAt: '2026-11-05T08:30:00+09:00'
  },
  {
    id: 'n-20261101-01', title: '캠퍼스 길안내 키오스크 이용 안내',
    body: '건물 이름이나 강의 이름으로 캠퍼스 안의 길을 찾을 수 있어요.\n90초 동안 쓰지 않으면 처음 화면으로 돌아가요.',
    startsAt: '2026-11-01T09:00:00+09:00', endsAt: null,
    relatedBuildingIds: [], kioskIds: [], updatedAt: '2026-11-01T08:30:00+09:00'
  }
];

/** 공지들의 통제 구간을 한 집합으로 (서버도 게시 중인 공지의 closedEdgeIds를 모두 합쳐 경로에서 뺀다) */
export const closedEdgesOf = (notices) => new Set((notices ?? []).flatMap((n) => n.closedEdgeIds ?? []));

const ref = (b) => ({ id: b.id, name: b.short, routable: true });
const compact = (s) => s.replace(/\s+/g, '');
const MOCK_KIOSK_NODES = { 'kiosk-01': 38, 'kiosk-02': 111, 'kiosk-03': 173 };

const MockApi = {
  async kiosk(id) {
    const nodeId = MOCK_KIOSK_NODES[id];
    const [longitude, latitude] = nodePosition(nodeId);
    return { id, name: `키오스크 ${id.slice(-2)}`, nodeId, location: { latitude, longitude } };
  },
  async meta() {
    return { currentTerm: { year: '2026', term: '20' }, mapVersion: CAMPUS.mapVersion };
  },
  async notices() {
    return { items: MOCK_NOTICES };
  },
  async health() {
    return { status: 'mock' };
  },

  /** GET /search?type=building — 건물 이름, 옛 이름, 번호, 첫소리 */
  async searchBuildings(q) {
    const query = q.trim();
    const items = [];
    if (/^\d+$/.test(query)) {
      for (const b of BUILDINGS) {
        if (b.id.startsWith(query)) items.push({ type: 'building', building: ref(b), matchedAlias: null, matchType: 'building_number', rank: b.id === query ? 0 : 1 });
      }
      items.sort((a, b) => a.rank - b.rank || Number(a.building.id) - Number(b.building.id));
      return { type: 'building', query, items };
    }
    for (const b of BUILDINGS) {
      const r = matchRange(b.short, query);
      if (r) { items.push({ type: 'building', building: ref(b), matchedAlias: null, matchType: r[0] === 0 ? 'name_prefix' : 'name_contains', rank: r[0] }); continue; }
      if (b.oldName && matchRange(b.oldName, query)) {
        items.push({ type: 'building', building: ref(b), matchedAlias: b.oldName, matchType: 'alias_prefix', rank: 5 });
      }
    }
    items.sort((a, b) => a.rank - b.rank || a.building.name.localeCompare(b.building.name, 'ko'));
    return { type: 'building', query, items };
  },

  /** GET /search?type=course — 정식 이름, 줄임말, 첫소리 */
  async searchCourses(q) {
    const query = compact(q);
    const items = [];
    for (const c of MOCK_COURSES) {
      const name = compact(c.name);
      let matchType = null, rank = 9;
      const r = matchRange(name, query);
      if (name === query) { matchType = 'exact'; rank = 0; }
      else if (c.aliases.includes(query)) { matchType = 'alias_exact'; rank = 1; }
      else if (r && r[0] === 0) { matchType = 'name_prefix'; rank = 2; }
      else if (r) { matchType = 'name_contains'; rank = 3; }
      else if (c.aliases.some((a) => matchRange(a, query))) { matchType = 'alias_prefix'; rank = 4; }
      else if (chosung(name).includes(query)) { matchType = 'subsequence'; rank = 5; }
      if (!matchType) continue;
      items.push({
        type: 'course', name: c.name, aliases: c.aliases, departments: c.departments,
        sectionCount: c.sections.length, matchType,
        // 명세에 없는 목업 전용 값: 오늘 수업이 있는 분반 수 (서버가 주면 같은 이름으로 받는다)
        xTodayCount: c.sections.filter((s) => sectionStatus(s).kind !== 'none').length,
        rank
      });
    }
    items.sort((a, b) => a.rank - b.rank || a.name.localeCompare(b.name, 'ko'));
    return { type: 'course', query, items: items.slice(0, 20) };
  },

  /** GET /courses/sections?name= */
  async courseSections(name) {
    const c = MOCK_COURSES.find((x) => x.name === name || x.aliases.includes(name));
    return {
      year: '2026', term: '20', resolvedNames: c ? [c.name] : [],
      cachedAt: '2026-11-11T09:00:00+09:00', sections: c ? c.sections : []
    };
  },

  /** POST /routes — 키오스크 → 건물. 목업은 키오스크 nodeId에서 로컬 그래프로 계산 (공지의 통제 구간 제외) */
  async route(kiosk, buildingId, avoidStairs = false) {
    return mockRoute(kiosk?.nodeId ?? MOCK_KIOSK_NODES[CONFIG.kioskId], buildingId, closedEdgesOf(MOCK_NOTICES), avoidStairs);
  }
};

async function request(path, body, signal) {
  const init = { headers: { Accept: 'application/json' }, signal };
  if (body !== undefined) {
    init.method = 'POST';
    init.headers['Content-Type'] = 'application/json';
    init.body = JSON.stringify(body);
  }
  const res = await fetch(CONFIG.apiBase + path, init);
  if (!res.ok) {
    // 명세: 오류는 problem+json 이고 detail은 화면에 그대로 보여 줘도 되는 문장
    let p = {};
    try { p = await res.json(); } catch { /* 본문 없음 */ }
    const err = new Error(p.detail || `HTTP ${res.status}`);
    err.status = res.status;
    err.code = p.code;
    err.extra = p.extra;
    throw err;
  }
  return res.json();
}
const get = (path) => request(path);

// 강의 검색·분반 조회: 백엔드에 저장된 데이터(source=cache)를 먼저 쓴다.
// 저장 캐시가 아직 없을 때만(503 CACHE_UNAVAILABLE) 학교 API에서 새로 받아(source=live) 한 번 더 묻는다.
// 결과가 0건인 것은 오류가 아니므로 그대로 돌려준다.
async function cacheFirst(path) {
  try {
    return await get(`${path}&source=cache`);
  } catch (err) {
    if (err.code !== 'CACHE_UNAVAILABLE') throw err;
    return get(`${path}&source=live`);
  }
}

// 경로 요청에 보낼 지도 버전. 409(MAP_VERSION_MISMATCH)를 받으면 서버가 알려 준 버전으로 바꿔 한 번 더 요청한다.
// includeGeometry=true 로 선 좌표를 함께 받으므로 그래프를 따로 캐시하지 않아도 된다.
let mapVersion = CAMPUS.mapVersion;

async function postRoute(kiosk, buildingId, avoidStairs, retried = false) {
  try {
    return await request('/routes?includeGeometry=true', {
      mapVersion,
      origin: { kind: 'kiosk', kioskId: kiosk?.id ?? CONFIG.kioskId },
      destination: { kind: 'building', buildingId },
      preferences: { avoidStairs }
    });
  } catch (err) {
    const next = err.extra?.currentMapVersion;
    if (!retried && err.code === 'MAP_VERSION_MISMATCH' && next) {
      mapVersion = next;
      return postRoute(kiosk, buildingId, avoidStairs, true);
    }
    throw err;
  }
}

const q = encodeURIComponent;

const ServerApi = {
  kiosk: (id) => get('/kiosks/' + q(id)),
  meta: () => get('/meta'),
  notices: (signal) => request('/notices?kioskId=' + q(CONFIG.kioskId), undefined, signal),
  health: () => get('/health'),
  searchBuildings: (text) => get(`/search?type=building&limit=24&q=${q(text.trim())}`),
  searchCourses: (text) => cacheFirst(`/search?type=course&limit=20&q=${q(text.trim())}`),
  courseSections: (name) => cacheFirst(`/courses/sections?name=${q(name)}`),
  route: (kiosk, buildingId, avoidStairs = false) => postRoute(kiosk, buildingId, avoidStairs)
};

export const api = CONFIG.useMock ? MockApi : ServerApi;

/** 학기 표기: { year:'2026', term:'20' } → '2026학년도 2학기 기준' */
export function termLabel(meta) {
  const t = meta?.currentTerm;
  if (!t) return '';
  return `${t.year}학년도 ${t.term === '10' ? '1' : t.term === '20' ? '2' : t.term}학기 기준`;
}
