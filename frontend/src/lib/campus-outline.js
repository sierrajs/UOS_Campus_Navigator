// 캠퍼스 경계선: 지도 데이터에 경계 도형이 없어서 보행로·건물에서 만들어 낸다.
// 1) 보행로와 건물 주변을 4m 격자에 칠하고  2) 틈을 메운 뒤(닫힘 연산·구멍 채우기)
// 3) 가장 큰 덩어리의 바깥 윤곽을 따라가  4) 단순화·부드럽게 다듬는다.
// 결과는 안내용 근사치이며 실제 학교 경계와 다를 수 있다. 모듈을 불러올 때 한 번만 계산한다.
import { CAMPUS } from './campus-data.js';

const CELL = 4;      // 격자 한 칸 (m)
const REACH = 20;    // 보행로·건물에서 이 거리까지를 캠퍼스로 본다 (m)
const CLOSE = 18;    // 이 폭보다 좁은 빈틈은 메운다 (m)

const [W, S, E, N] = CAMPUS.bbox;
const LAT0 = (S + N) / 2;
const MX = 111320 * Math.cos((LAT0 * Math.PI) / 180); // 경도 1도 = m
const MY = 110540;                                     // 위도 1도 = m
const MARGIN = REACH + CLOSE + 2 * CELL;

const cols = Math.ceil(((E - W) * MX + 2 * MARGIN) / CELL);
const rows = Math.ceil(((N - S) * MY + 2 * MARGIN) / CELL);
const toCell = ([lng, lat]) => [((lng - W) * MX + MARGIN) / CELL, ((N - lat) * MY + MARGIN) / CELL];
const toLngLat = (cx, cy) => [W + (cx * CELL - MARGIN) / MX, N - (cy * CELL - MARGIN) / MY];

let grid = new Uint8Array(cols * rows);

function stamp(g, x, y, r) {
  const r2 = r * r;
  for (let j = Math.max(0, Math.floor(y - r)); j <= Math.min(rows - 1, Math.ceil(y + r)); j++) {
    for (let i = Math.max(0, Math.floor(x - r)); i <= Math.min(cols - 1, Math.ceil(x + r)); i++) {
      if ((i - x) ** 2 + (j - y) ** 2 <= r2) g[j * cols + i] = 1;
    }
  }
}

// 선을 따라 촘촘히 찍는다
function stampLine(coords, r) {
  for (let k = 1; k < coords.length; k++) {
    const [x0, y0] = toCell(coords[k - 1]), [x1, y1] = toCell(coords[k]);
    const n = Math.max(1, Math.ceil(Math.hypot(x1 - x0, y1 - y0)));
    for (let t = 0; t <= n; t++) stamp(grid, x0 + ((x1 - x0) * t) / n, y0 + ((y1 - y0) * t) / n, r);
  }
}

for (const e of CAMPUS.edges) stampLine(e[3], REACH / CELL);
for (const b of CAMPUS.buildings) stampLine(b[2], REACH / CELL);

// 닫힘 연산: 넓혔다가 다시 줄여서 길 사이 좁은 틈을 메운다
function morph(src, r, grow) {
  const out = new Uint8Array(src.length).fill(grow ? 0 : 1);
  const offs = [];
  for (let dy = -r; dy <= r; dy++) for (let dx = -r; dx <= r; dx++) if (dx * dx + dy * dy <= r * r) offs.push([dx, dy]);
  for (let y = 0; y < rows; y++) {
    for (let x = 0; x < cols; x++) {
      for (const [dx, dy] of offs) {
        const i = x + dx, j = y + dy;
        const v = i < 0 || j < 0 || i >= cols || j >= rows ? 0 : src[j * cols + i];
        if (grow && v) { out[y * cols + x] = 1; break; }
        if (!grow && !v) { out[y * cols + x] = 0; break; }
      }
    }
  }
  return out;
}
const rClose = Math.round(CLOSE / 2 / CELL);
grid = morph(morph(grid, rClose, true), rClose, false);

// 바깥과 이어지지 않은 빈칸(안쪽 구멍)은 채운다
{
  const outside = new Uint8Array(cols * rows);
  const stack = [];
  for (let i = 0; i < cols; i++) stack.push(i, (rows - 1) * cols + i);
  for (let j = 0; j < rows; j++) stack.push(j * cols, j * cols + cols - 1);
  while (stack.length) {
    const p = stack.pop();
    if (outside[p] || grid[p]) continue;
    outside[p] = 1;
    const x = p % cols, y = (p - x) / cols;
    if (x > 0) stack.push(p - 1);
    if (x < cols - 1) stack.push(p + 1);
    if (y > 0) stack.push(p - cols);
    if (y < rows - 1) stack.push(p + cols);
  }
  for (let p = 0; p < grid.length; p++) grid[p] = outside[p] ? 0 : 1;
}

// 가장 큰 덩어리만 남긴다
{
  const label = new Int32Array(cols * rows);
  let best = 0, bestSize = 0, n = 0;
  for (let p = 0; p < grid.length; p++) {
    if (!grid[p] || label[p]) continue;
    n += 1;
    let size = 0;
    const stack = [p];
    while (stack.length) {
      const q = stack.pop();
      if (!grid[q] || label[q]) continue;
      label[q] = n; size += 1;
      const x = q % cols;
      if (x > 0) stack.push(q - 1);
      if (x < cols - 1) stack.push(q + 1);
      if (q >= cols) stack.push(q - cols);
      if (q < grid.length - cols) stack.push(q + cols);
    }
    if (size > bestSize) { bestSize = size; best = n; }
  }
  for (let p = 0; p < grid.length; p++) grid[p] = label[p] === best ? 1 : 0;
}

// 무어 이웃 추적으로 바깥 윤곽 칸들을 차례로 모은다 (y는 아래로 증가, 시계 방향)
const DIRS = [[1, 0], [1, 1], [0, 1], [-1, 1], [-1, 0], [-1, -1], [0, -1], [1, -1]];
const filled = (x, y) => x >= 0 && y >= 0 && x < cols && y < rows && grid[y * cols + x] === 1;

function trace() {
  let start = -1;
  for (let p = 0; p < grid.length && start < 0; p++) if (grid[p]) start = p;
  if (start < 0) return [];
  const sx = start % cols, sy = (start - sx) / cols;
  const pts = [[sx, sy]];
  let x = sx, y = sy, back = 4; // 시작 칸의 왼쪽은 비어 있다
  let firstDir = -1;
  for (let guard = 0; guard < grid.length * 2; guard++) {
    let moved = -1;
    for (let k = 1; k <= 8; k++) {
      const d = (back + k) % 8;
      if (filled(x + DIRS[d][0], y + DIRS[d][1])) { moved = d; break; }
    }
    if (moved < 0) break; // 한 칸짜리
    if (x === sx && y === sy && firstDir === moved && pts.length > 1) break;
    if (firstDir < 0) firstDir = moved;
    x += DIRS[moved][0]; y += DIRS[moved][1];
    back = moved % 2 === 0 ? (moved + 6) % 8 : (moved + 5) % 8;
    pts.push([x, y]);
  }
  pts.pop(); // 마지막은 시작 칸으로 돌아온 것
  return pts;
}

// 더글러스-포커 단순화 (닫힌 고리를 반으로 나눠 처리)
function simplify(pts, tol) {
  if (pts.length < 4) return pts;
  const keep = new Uint8Array(pts.length);
  const rec = (a, b) => {
    const [ax, ay] = pts[a], [bx, by] = pts[b];
    const len = Math.hypot(bx - ax, by - ay) || 1;
    let far = -1, fd = tol;
    for (let i = a + 1; i < b; i++) {
      const d = Math.abs((bx - ax) * (ay - pts[i][1]) - (ax - pts[i][0]) * (by - ay)) / len;
      if (d > fd) { fd = d; far = i; }
    }
    if (far >= 0) { keep[far] = 1; rec(a, far); rec(far, b); }
  };
  const mid = Math.floor(pts.length / 2);
  keep[0] = keep[mid] = keep[pts.length - 1] = 1;
  rec(0, mid); rec(mid, pts.length - 1);
  return pts.filter((_, i) => keep[i]);
}

// 차이킨 다듬기: 모서리를 부드럽게
function smooth(pts, times) {
  for (let t = 0; t < times; t++) {
    const out = [];
    for (let i = 0; i < pts.length; i++) {
      const [x0, y0] = pts[i], [x1, y1] = pts[(i + 1) % pts.length];
      out.push([0.75 * x0 + 0.25 * x1, 0.75 * y0 + 0.25 * y1], [0.25 * x0 + 0.75 * x1, 0.25 * y0 + 0.75 * y1]);
    }
    pts = out;
  }
  return pts;
}

/** 캠퍼스 경계 고리: [[경도, 위도], ...] (닫는 점 없음) */
export const CAMPUS_OUTLINE = smooth(simplify(trace(), 1.2), 2).map(([cx, cy]) => toLngLat(cx + 0.5, cy + 0.5));
