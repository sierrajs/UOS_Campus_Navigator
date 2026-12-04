// 목업 경로 계산: 서버의 POST /routes 를 흉내 낸다 (로컬 보행 그래프 + 다익스트라).
// 서버와 같은 Route 응답 형식을 돌려준다.
// - 도착 후보: 건물 외곽선 가까이(DOOR_M 이내)에 있는 그래프 지점들. 이름이 붙은 출입구 지점이 우선 들어온다.
//   후보가 없으면 외곽선에서 가장 가까운 지점 하나. 후보 중 걸어서 가장 가까운 곳으로 안내한다 (서버와 같은 방식).
// - closedEdgeIds(공지의 통제 구간)에 든 길은 양방향 모두 지나가지 않는다. 우회로가 없으면 ROUTE_NOT_FOUND.
import { CAMPUS } from './campus-data.js';
import { BUILDING_BY_ID } from './buildings.js';

const WALK_MPS = 1.25; // 추정 보행 속도 (m/s)
const DOOR_M = 12;     // 건물 외곽선에서 이 거리 안의 지점을 도착 후보로 본다 (m)

// 두 좌표 [경도, 위도] 사이 거리(m)
function dist([lng1, lat1], [lng2, lat2]) {
  const R = 6371000, rad = Math.PI / 180;
  const dLat = (lat2 - lat1) * rad, dLng = (lng2 - lng1) * rad;
  const a = Math.sin(dLat / 2) ** 2 + Math.cos(lat1 * rad) * Math.cos(lat2 * rad) * Math.sin(dLng / 2) ** 2;
  return 2 * R * Math.asin(Math.sqrt(a));
}

// 그래프 만들기: 포인트 좌표·이름과 인접 목록
const nodes = new Map(); // nodeId → [경도, 위도]
const names = new Map(); // nodeId → 지점 이름 (출입구 등)
for (const [id, lng, lat, name] of CAMPUS.nodes) {
  nodes.set(id, [lng, lat]);
  if (name) names.set(id, name);
}
const adj = new Map(); // nodeId → [{ edge, to }]
for (const [id, from, to, coords, hasStairs] of CAMPUS.edges) {
  let len = 0;
  for (let i = 1; i < coords.length; i++) len += dist(coords[i - 1], coords[i]);
  const edge = { id, from, to, coords, len, hasStairs };
  if (!nodes.has(from)) nodes.set(from, coords[0]);
  if (!nodes.has(to)) nodes.set(to, coords[coords.length - 1]);
  if (!adj.has(from)) adj.set(from, []);
  if (!adj.has(to)) adj.set(to, []);
  adj.get(from).push({ edge, to });
  adj.get(to).push({ edge, to: from });
}

/** 지점 번호 → [경도, 위도] (키오스크 위치가 없을 때 출발 지점 좌표로 쓴다) */
export const nodePosition = (id) => nodes.get(id) ?? null;

function doorCandidates(ring) {
  const near = [];
  let best = null, bestD = Infinity;
  for (const [id, p] of nodes) {
    if (!adj.has(id)) continue;
    let d = Infinity;
    for (const v of ring) d = Math.min(d, dist(p, v));
    if (d <= DOOR_M) near.push(id);
    if (d < bestD) { bestD = d; best = id; }
  }
  return near.length ? near : best == null ? [] : [best];
}

// 여러 도착 후보 중 처음 닿는 곳까지 (= 가장 가까운 곳)
function dijkstra(start, goals, closed, allowEdge = () => true) {
  const d = new Map([[start, 0]]);
  const prev = new Map(); // nodeId → { edge, from }
  const done = new Set();
  let goal = null;
  while (true) {
    let u = null, du = Infinity;
    for (const [n, v] of d) if (!done.has(n) && v < du) { u = n; du = v; }
    if (u === null) return null;
    if (goals.has(u)) { goal = u; break; }
    done.add(u);
    for (const { edge, to } of adj.get(u) ?? []) {
      if (closed.has(edge.id) || !allowEdge(edge)) continue;
      const nd = du + edge.len;
      if (nd < (d.get(to) ?? Infinity)) { d.set(to, nd); prev.set(to, { edge, from: u }); }
    }
  }
  const steps = [];
  for (let n = goal; n !== start; n = prev.get(n).from) steps.unshift({ ...prev.get(n), to: n });
  return { goal, steps };
}

const problem = (status, code, detail) => Object.assign(new Error(detail), { status, code });

/** Route 응답 (includeGeometry=true 와 같은 모양). closed: 통제 구간 edgeId 집합 */
export function mockRoute(originNodeId, buildingId, closed = new Set(), avoidStairs = false) {
  const b = BUILDING_BY_ID.get(buildingId);
  if (!b) throw problem(404, 'NOT_FOUND', '해당 건물을 찾을 수 없습니다.');
  const goals = new Set(doorCandidates(b.ring));
  if (!nodes.has(originNodeId) || !goals.size) throw problem(422, 'NO_ROUTING_NODE', '출발 또는 도착 지점이 지도에 등록되지 않았습니다.');
  const verified = avoidStairs ? dijkstra(originNodeId, goals, closed, (edge) => edge.hasStairs === false) : null;
  const avoidsKnown = avoidStairs && !verified
    ? dijkstra(originNodeId, goals, closed, (edge) => edge.hasStairs !== true)
    : null;
  const found = verified ?? avoidsKnown ?? dijkstra(originNodeId, goals, closed);
  if (!found) throw problem(422, 'ROUTE_NOT_FOUND', '두 지점을 잇는 길을 찾지 못했습니다.');
  const { goal, steps } = found;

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
  if (coordinates.length < 2) coordinates.push(coordinates[0]);
  return {
    mapVersion: CAMPUS.mapVersion,
    origin: { kind: 'kiosk', label: '현재 위치', nodeId: originNodeId },
    destination: { kind: 'building', label: names.get(goal) ?? b.short, nodeId: goal, buildingId, entranceId: null },
    nodeIds: [originNodeId, ...steps.map((s) => s.to)],
    edges,
    distanceM: Math.round(edges.reduce((s, e) => s + e.distanceM, 0) * 10) / 10,
    estimatedDurationSec: edges.reduce((s, e) => s + e.timeSec, 0),
    timeSourceSummary: 'estimated',
    destinationEntranceId: null,
    geometry: { type: 'LineString', coordinates },
    preferences: { avoidStairs: {
      requested: avoidStairs,
      applied: !!verified,
      reason: !avoidStairs || verified ? null : avoidsKnown ? 'STAIRS_DATA_INCOMPLETE' : 'NO_STAIR_FREE_ROUTE'
    } },
    warnings: names.has(goal) ? [] : ['BUILDING_ENTRANCE_UNKNOWN']
  };
}
