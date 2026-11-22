// 이름표 자리: 건물 외곽선 안에서 가장자리와 가장 먼 점 (pole of inaccessibility).
// 무게중심은 ㄱ자·ㄷ자 건물에서 건물 밖이나 가장자리에 걸리기 때문에 이것을 쓴다.
// 격자로 훑은 뒤 가장 좋은 점 주변을 두 번 더 촘촘하게 찾는 단순한 방식.

/** ring: [[경도, 위도], ...] → [경도, 위도] */
export function labelPoint(ring) {
  const lat0 = ring[0][1];
  const kx = Math.cos((lat0 * Math.PI) / 180); // 경도 간격을 위도 간격과 같은 비율로
  const pts = ring.map(([x, y]) => [x * kx, y]);

  const inside = (x, y) => {
    let c = false;
    for (let i = 0, j = pts.length - 1; i < pts.length; j = i++) {
      const [xi, yi] = pts[i], [xj, yj] = pts[j];
      if ((yi > y) !== (yj > y) && x < ((xj - xi) * (y - yi)) / (yj - yi) + xi) c = !c;
    }
    return c;
  };
  const edgeDist = (x, y) => {
    let best = Infinity;
    for (let i = 0, j = pts.length - 1; i < pts.length; j = i++) {
      const [ax, ay] = pts[j], [bx, by] = pts[i];
      const dx = bx - ax, dy = by - ay;
      const t = Math.max(0, Math.min(1, ((x - ax) * dx + (y - ay) * dy) / (dx * dx + dy * dy || 1)));
      best = Math.min(best, Math.hypot(x - ax - t * dx, y - ay - t * dy));
    }
    return best;
  };

  let minX = Infinity, minY = Infinity, maxX = -Infinity, maxY = -Infinity;
  for (const [x, y] of pts) { minX = Math.min(minX, x); maxX = Math.max(maxX, x); minY = Math.min(minY, y); maxY = Math.max(maxY, y); }

  let bx = (minX + maxX) / 2, by = (minY + maxY) / 2, bd = -1;
  let w = maxX - minX, h = maxY - minY;
  for (let pass = 0; pass < 3; pass++) {
    const N = 24;
    const x0 = bx - w / 2, y0 = by - h / 2;
    for (let i = 0; i <= N; i++) {
      for (let j = 0; j <= N; j++) {
        const x = x0 + (w * i) / N, y = y0 + (h * j) / N;
        if (!inside(x, y)) continue;
        const d = edgeDist(x, y);
        if (d > bd) { bd = d; bx = x; by = y; }
      }
    }
    w /= 6; h /= 6;
  }
  return [bx / kx, by];
}
