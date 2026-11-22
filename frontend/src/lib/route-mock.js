// 목업 경로 계산: 서버의 POST /routes 를 흉내 낸다 (로컬 보행 그래프 + 다익스트라).
// 서버와 같은 Route 응답 형식을 돌려준다. 건물 도착 포인트는 출입구 데이터가 없으므로
// 건물 외곽선에서 가장 가까운 그래프 포인트로 정한다.
import { CAMPUS } from './campus-data.js';
import { BUILDING_BY_ID } from './buildings.js';

const WALK_MPS = 1.25; // 추정 보행 속도 (m/s)

// 두 좌표 [경도, 위도] 사이 거리(m)
function dist([lng1, lat1], [lng2, lat2]) {
  const R = 6371000, rad = Math.PI / 180;
  const dLat = (lat2 - lat1) * rad, dLng = (lng2 - lng1) * rad;
  const a = Math.sin(dLat / 2) ** 2 + Math.cos(lat1 * rad) * Math.cos(lat2 * rad) * Math.sin(dLng / 2) ** 2;
  return 2 * R * Math.asin(Math.sqrt(a));
}

// 그래프 만들기: 포인트 좌표와 인접 목록
const nodes = new Map(); // nodeId → [경도, 위도]
const adj = new Map();   // nodeId → [{ edge, to }]
for (const [id, from, to, coords] of CAMPUS.edges) {
  let len = 0;
  for (let i = 1; i < coords.length; i++) len += dist(coords[i - 1], coords[i]);
  const edge = { id, from, to, coords, len };
  nodes.set(from, coords[0]);
  nodes.set(to, coords[coords.length - 1]);
  if (!adj.has(from)) adj.set(from, []);
  if (!adj.has(to)) adj.set(to, []);
  adj.get(from).push({ edge, to });
  adj.get(to).push({ edge, to: from });
}

function nearestNode(ring) {
  let best = null, bestD = Infinity;
  for (const [id, p] of nodes) {
    for (const v of ring) {
      const d = dist(p, v);
      if (d < bestD) { bestD = d; best = id; }
    }
  }
  return best;
}

function dijkstra(start, goal) {
  const d = new Map([[start, 0]]);
  const prev = new Map(); // nodeId → { edge, from }
  const done = new Set();
  while (true) {
    let u = null, du = Infinity;
    for (const [n, v] of d) if (!done.has(n) && v < du) { u = n; du = v; }
    if (u === null) return null;
    if (u === goal) break;
    done.add(u);
    for (const { edge, to } of adj.get(u) ?? []) {
      const nd = du + edge.len;
      if (nd < (d.get(to) ?? Infinity)) { d.set(to, nd); prev.set(to, { edge, from: u }); }
    }
  }
  const steps = [];
  for (let n = goal; n !== start; n = prev.get(n).from) steps.unshift({ ...prev.get(n), to: n });
  return steps;
}

const problem = (status, code, detail) => Object.assign(new Error(detail), { status, code });

/** Route 응답 (includeGeometry=true 와 같은 모양) */
export function mockRoute(originNodeId, buildingId) {
  const b = BUILDING_BY_ID.get(buildingId);
  if (!b) throw problem(404, 'NOT_FOUND', '해당 건물을 찾을 수 없습니다.');
  const goal = nearestNode(b.ring);
  if (!nodes.has(originNodeId) || goal == null) throw problem(422, 'NO_ROUTING_NODE', '출발 또는 도착 지점이 지도에 등록되지 않았습니다.');
  const steps = originNodeId === goal ? [] : dijkstra(originNodeId, goal);
  if (!steps) throw problem(422, 'ROUTE_NOT_FOUND', '두 지점을 잇는 길을 찾지 못했습니다.');

  const edges = steps.map(({ edge, from, to }) => ({
    id: edge.id, from, to,
    distanceM: Math.round(edge.len * 10) / 10,
    timeSec: Math.round(edge.len / WALK_MPS),
    timeSource: 'estimated'
  }));
  // 엣지 저장 방향이 이동 방향과 반대면 좌표를 뒤집어 잇는다
  const coordinates = [nodes.get(originNodeId)];
  for (const { edge, from } of steps) {
    const c = edge.from === from ? edge.coords : [...edge.coords].reverse();
    coordinates.push(...c.slice(1));
  }
  return {
    mapVersion: CAMPUS.mapVersion,
    origin: { kind: 'kiosk', label: '현재 위치', nodeId: originNodeId },
    destination: { kind: 'building', label: b.short, nodeId: goal, buildingId, entranceId: null },
    nodeIds: [originNodeId, ...steps.map((s) => s.to)],
    edges,
    distanceM: Math.round(edges.reduce((s, e) => s + e.distanceM, 0) * 10) / 10,
    estimatedDurationSec: edges.reduce((s, e) => s + e.timeSec, 0),
    timeSourceSummary: 'estimated',
    destinationEntranceId: null,
    geometry: { type: 'LineString', coordinates },
    preferences: { avoidStairs: { requested: false, applied: false, reason: null } },
    warnings: ['BUILDING_ENTRANCE_UNKNOWN']
  };
}
