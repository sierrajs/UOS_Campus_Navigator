// 검색 화면 오른쪽의 작은 위치 지도용 SVG 도형.
// Leaflet 지도를 하나 더 띄우지 않고, 캠퍼스 데이터를 평면 좌표로 한 번만 바꿔 둔다.
import { CAMPUS } from './campus-data.js';

const [W, , , N] = CAMPUS.bbox;
const K = 100000; // 경위도 → 화면 단위 배율
const COS = Math.cos((37.584 * Math.PI) / 180);

export const project = (lng, lat) => [(lng - W) * COS * K, (N - lat) * K];

const path = (ring, close) =>
  ring.map(([lng, lat], i) => {
    const [x, y] = project(lng, lat);
    return `${i ? 'L' : 'M'}${x.toFixed(1)} ${y.toFixed(1)}`;
  }).join('') + (close ? 'Z' : '');

function centroid(ring) {
  let x = 0, y = 0;
  for (const [lng, lat] of ring) { const p = project(lng, lat); x += p[0]; y += p[1]; }
  return [x / ring.length, y / ring.length];
}

/** 번호 있는 건물: { id, d, cx, cy } */
export const MINI_BUILDINGS = CAMPUS.buildings
  .filter(([id]) => id)
  .map(([id, , ring]) => { const [cx, cy] = centroid(ring); return { id, d: path(ring, true), cx, cy }; });

export const MINI_BY_ID = new Map(MINI_BUILDINGS.map((b) => [b.id, b]));

/** 번호 없는 건물은 회색 한 덩어리 */
export const MINI_OTHERS = CAMPUS.buildings.filter(([id]) => !id).map(([, , ring]) => path(ring, true)).join('');

/** 보행로는 흰 선 한 덩어리 */
export const MINI_WALKS = CAMPUS.edges.map((e) => path(e[3], false)).join('');

// 보기 범위: 번호 있는 건물 전체 + 여백
const xs = [], ys = [];
for (const [id, , ring] of CAMPUS.buildings) {
  if (!id) continue;
  for (const [lng, lat] of ring) { const [x, y] = project(lng, lat); xs.push(x); ys.push(y); }
}
const pad = 30;
const minX = Math.min(...xs) - pad, minY = Math.min(...ys) - pad;
export const MINI_VIEWBOX = `${minX.toFixed(0)} ${minY.toFixed(0)} ${(Math.max(...xs) - minX + pad).toFixed(0)} ${(Math.max(...ys) - minY + pad).toFixed(0)}`;
