<script>
  // 캠퍼스 안내도: Leaflet으로 건물·보행로를 그리고 현위치와 선택한 건물을 표시한다.
  // 부모는 bind:this 로 받아 fitCampus / flyToHere / flyToBuilding 을 부를 수 있다.
  import { onMount } from 'svelte';
  import L from 'leaflet';
  import { CAMPUS } from '../lib/campus-data.js';
  import { labelPoint } from '../lib/label-point.js';
  import { BUILDINGS } from '../lib/buildings.js';
  import { ui, selectBuilding } from '../lib/ui.svelte.js';

  /**
   * closedEdgeIds: 공지로 통제 중인 보행 구간 (지도에 빨간 선으로 표시)
   * @type {{ kiosk: {location:{latitude:number,longitude:number}} | null, closedEdgeIds?: Set<string> }}
   */
  let { kiosk = null, closedEdgeIds = new Set() } = $props();

  const EDGE_BY_ID = new Map(CAMPUS.edges.map((e) => [e[0], e]));
  // 이름이 붙은 보행 지점 (건물 출입구 등): [nodeId, 경도, 위도, 이름]
  const PLACES = CAMPUS.nodes.filter((n) => n[3]);

  const ll = ([lng, lat]) => [lat, lng]; // GeoJSON [경도, 위도] → Leaflet [위도, 경도]
  const [W, S, E, N] = CAMPUS.bbox;
  const campusBounds = L.latLngBounds([S, W], [N, E]);
  const outlineLL = CAMPUS.outline.map(ll);
  const outlineBounds = L.latLngBounds(outlineLL);

  // 고리 넓이 (정렬용 상대값)
  const areaOf = (ring) => Math.abs(ring.reduce((a, [x1, y1], i) => {
    const [x2, y2] = ring[(i + 1) % ring.length];
    return a + x1 * y2 - x2 * y1;
  }, 0));

  let el;
  let map = $state.raw(null);
  let zoomFar = $state(false);
  let zoomNear = $state(false); // 많이 확대하면 출입구 이름까지
  const polys = new Map(); // 건물 번호 → Leaflet 폴리곤
  const labels = [];       // { id, tip, rank } — rank가 작을수록 먼저 자리를 차지

  export function fitCampus(animate = false) {
    map?.fitBounds(outlineBounds, { paddingTopLeft: [24, 24], paddingBottomRight: [80, 24], animate });
  }
  export function flyToHere() {
    if (map && kiosk?.location) map.flyTo([kiosk.location.latitude, kiosk.location.longitude], 18.25, { duration: 0.6 });
  }
  export function flyToBuilding(id) {
    const p = polys.get(id);
    if (map && p) map.flyTo(p.getBounds().getCenter(), Math.max(map.getZoom(), 18), { duration: 0.6 });
  }

  onMount(() => {
    const m = L.map(el, {
      zoomControl: false,
      attributionControl: false,
      zoomSnap: 0.25,
      zoomDelta: 0.5,
      minZoom: 15.5,
      maxZoom: 20,
      maxBounds: campusBounds.pad(0.35),
      maxBoundsViscosity: 0.9,
      renderer: L.svg({ padding: 0.6 })
    });

    // 캠퍼스 면: 흰 바탕 + 빨간 점선 경계 (보행로·건물에서 계산한 근사 경계)
    L.polygon(outlineLL, { className: 'campus-area', weight: 2, interactive: false }).addTo(m);

    // 보행로: 얇은 회색 선 (경로 안내 파란 선이 돋보이도록 배경 역할만)
    const walk = L.polyline(CAMPUS.edges.map((e) => e[3].map(ll)), {
      className: 'walk', weight: 2, lineCap: 'round', lineJoin: 'round', interactive: false
    }).addTo(m);

    // 이름표는 건물 무게중심이 아니라 건물 안에서 가장 깊숙한 점에 단다 (ㄱ자 건물에서 가장자리에 걸리지 않게)
    const tip = (ring, html) => L.tooltip({ permanent: true, direction: 'center', className: 'lbl', interactive: false })
      .setLatLng(ll(labelPoint(ring))).setContent(html).addTo(m);

    // 번호 없는 건물 (베이지). 이름이 있으면 작은 회색 글씨
    for (const [id, name, ring] of CAMPUS.buildings) {
      if (id) continue;
      const poly = L.polygon(ring.map(ll), { className: 'b-etc', weight: 1, interactive: false }).addTo(m);
      if (name && name !== 'null') {
        const t = tip(ring, `<div class="pin"><span class="t etc">${name.replace(/^서울시립대학교\s*/, '')}</span></div>`);
        labels.push({ id: null, tip: t, rank: 3e6 - areaOf(ring) * 1e9 });
      }
    }
    // 번호 있는 건물 (분류색 + 이름, 확대하면 번호 배지)
    for (const b of BUILDINGS) {
      const poly = L.polygon(b.ring.map(ll), { className: 'b-' + b.cat.cls, weight: 1 }).addTo(m);
      const t = tip(b.ring, `<div class="pin"><span class="num ${b.cat.cls}">${b.id}</span><span class="t">${b.short}</span></div>`);
      poly.on('click', () => selectBuilding(b.id));
      polys.set(b.id, poly);
      labels.push({ id: b.id, tip: t, rank: (b.cat.cls === 'fac' ? 1e6 : 2e6) - areaOf(b.ring) * 1e9 });
    }

    // 안내 경로 위에 계단 점선을 남기고, 통제 표시는 그보다 위에 그린다.
    m.createPane('stairsPane').style.zIndex = '410';
    m.createPane('closurePane').style.zIndex = '420';
    L.polyline(CAMPUS.edges.filter((e) => e[4] === true).map((e) => e[3].map(ll)), {
      pane: 'stairsPane', className: 'stairs-line', weight: 4, dashArray: '3 5', interactive: false
    }).addTo(m);

    // 이름 붙은 보행 지점(출입구): 작은 점 + 이름. 많이 확대했을 때만 보이고, 건물 이름표보다 뒤로 밀린다
    for (const [id, lng, lat, name] of PLACES) {
      L.circleMarker([lat, lng], { className: 'door', radius: 3.5, weight: 1.5, interactive: false }).addTo(m);
      const t = L.tooltip({ permanent: true, direction: 'right', offset: [6, 0], className: 'lbl place-lbl', interactive: false })
        .setLatLng([lat, lng]).setContent(`<span class="pt">${name}</span>`).addTo(m);
      labels.push({ id: null, tip: t, rank: 4e6 + id });
    }

    const onZoom = () => {
      const z = m.getZoom();
      zoomFar = z < 17.75; // 전체 보기에서는 번호만, 확대하면 이름까지
      zoomNear = z >= 18.75;
      walk.setStyle({ weight: Math.max(2, Math.min(6, (z - 15.5) * 1.8)) });
      requestAnimationFrame(declutter);
    };
    m.on('zoomend', onZoom);

    map = m;
    fitCampus(false);
    onZoom();

    const ro = new ResizeObserver(() => m.invalidateSize());
    ro.observe(el);
    return () => { ro.disconnect(); m.remove(); map = null; };
  });

  // 이름표 겹침 정리: 선택한 건물 > 주요 시설 > 큰 건물 순으로 자리를 주고, 겹치는 것은 숨긴다
  function declutter() {
    if (!map) return;
    const kept = [];
    const order = [...labels].sort((a, b) =>
      (a.id && a.id === ui.selectedId ? -1e9 : a.rank) - (b.id && b.id === ui.selectedId ? -1e9 : b.rank));
    for (const l of order) {
      const el = l.tip.getElement();
      if (!el) continue;
      el.classList.remove('lbl-hide');
      el.classList.toggle('lbl-sel', !!l.id && l.id === ui.selectedId);
      // 이름이 보이고 숨는 데 따라 폭이 바뀌므로, 가운데 정렬 위치를 지금 폭으로 다시 잡는다
      l.tip.update();
      const r = el.getBoundingClientRect();
      if (!r.width) continue; // 지금 확대 단계에서 숨겨진 이름표 (출입구 이름 등)
      const hit = kept.some((k) => r.left < k.right + 3 && r.right > k.left - 3 && r.top < k.bottom + 2 && r.bottom > k.top - 2);
      if (hit) el.classList.add('lbl-hide');
      else kept.push(r);
    }
  }

  // 현위치 핀
  $effect(() => {
    if (!map || !kiosk?.location) return;
    const icon = L.divIcon({
      className: '',
      iconSize: [0, 0],
      html:
        '<div class="here"><span class="pulse"></span>' +
        '<svg class="pinhead" viewBox="0 0 44 54" aria-hidden="true"><path d="M22 53C22 53 4 33 4 20a18 18 0 0 1 36 0c0 13-18 33-18 33z" fill="#d7373d" stroke="#fff" stroke-width="3"/><circle cx="22" cy="20" r="7" fill="#fff"/></svg>' +
        '<span class="flag">현위치</span></div>'
    });
    const marker = L.marker([kiosk.location.latitude, kiosk.location.longitude], {
      icon, keyboard: false, interactive: false, zIndexOffset: 1000
    }).addTo(map);
    return () => marker.remove();
  });

  // 통제 구간: 흰 테두리 + 빨간 선, 통행 금지 표시. 길안내와 상관없이 기본 화면에서 늘 보인다.
  // 끝점을 공유하는 구간끼리는 유니온 파인드로 한 묶음으로 만든다.
  // - 묶음마다 테두리 전체를 먼저, 빨간 선 전체를 나중에 그려 이음매에 흰 테두리가 비치지 않게 한다.
  // - 통행 금지 표시는 묶음마다 하나만, 묶음의 가운데에 단다.
  $effect(() => {
    if (!map || !closedEdgeIds.size) return;
    const opts = { pane: 'closurePane', lineCap: 'round', lineJoin: 'round', interactive: false };
    const casings = [], lines = [], marks = [];
    for (const group of groupConnected(closedEdgeIds)) {
      const segs = group.map((e) => e[3].map(ll));
      casings.push(L.polyline(segs, { ...opts, className: 'closed-casing', weight: 10 }));
      lines.push(L.polyline(segs, { ...opts, className: 'closed-line', weight: 5 }));
      marks.push(L.marker(groupCenter(group), {
        icon: L.divIcon({ className: '', iconSize: [0, 0], html: '<span class="no-entry" aria-hidden="true"></span>' }),
        keyboard: false, interactive: false
      }));
    }
    // 모든 묶음의 테두리 → 빨간 선 → 표시 순서. 묶음끼리 겹쳐도 테두리가 빨간 선 위로 올라오지 않는다
    const layer = L.layerGroup([...casings, ...lines, ...marks]).addTo(map);
    return () => layer.remove();
  });

  // 통제 구간을 끝점(지점 번호)이 이어지는 것끼리 묶는다 → [[edge, ...], ...]
  function groupConnected(ids) {
    const edges = [...ids].map((id) => EDGE_BY_ID.get(id)).filter(Boolean); // 다른 지도 버전의 번호는 건너뛴다
    const parent = new Map();
    const find = (x) => {
      if (!parent.has(x)) parent.set(x, x);
      while (parent.get(x) !== x) { parent.set(x, parent.get(parent.get(x))); x = parent.get(x); }
      return x;
    };
    const union = (a, b) => { const ra = find(a), rb = find(b); if (ra !== rb) parent.set(ra, rb); };
    for (const [, from, to] of edges) union(from, to);
    const groups = new Map();
    for (const e of edges) {
      const r = find(e[1]);
      if (!groups.has(r)) groups.set(r, []);
      groups.get(r).push(e);
    }
    return [...groups.values()];
  }

  // 묶음의 가운데 점: 한 줄로 이어지면 전체 길이의 절반 지점, 갈래가 있으면 가장 긴 구간의 가운데
  function groupCenter(group) {
    const chain = chainOf(group);
    if (chain) return midpoint(chain);
    const len = (line) => line.reduce((s, p, i) => (i ? s + Math.hypot(p[0] - line[i - 1][0], p[1] - line[i - 1][1]) : 0), 0);
    const longest = group.map((e) => e[3].map(ll)).sort((a, b) => len(b) - len(a))[0];
    return midpoint(longest);
  }

  // 갈래 없이 한 줄로 이어지는 묶음이면 이동 순서대로 이은 좌표, 아니면 null
  function chainOf(group) {
    const deg = new Map();
    for (const [, a, b] of group) { deg.set(a, (deg.get(a) ?? 0) + 1); deg.set(b, (deg.get(b) ?? 0) + 1); }
    if ([...deg.values()].some((d) => d > 2)) return null;
    let node = [...deg].find(([, d]) => d === 1)?.[0] ?? group[0][1]; // 끝점에서 출발 (고리면 아무 데서나)
    const left = new Set(group);
    const out = [];
    while (left.size) {
      const e = [...left].find((x) => x[1] === node || x[2] === node);
      if (!e) return null;
      left.delete(e);
      const pts = (e[1] === node ? e[3] : [...e[3]].reverse()).map(ll);
      out.push(...(out.length ? pts.slice(1) : pts));
      node = e[1] === node ? e[2] : e[1];
    }
    return out;
  }

  // 선의 길이 기준 가운데 점
  function midpoint(line) {
    const seg = [];
    let total = 0;
    for (let i = 1; i < line.length; i++) {
      const d = Math.hypot(line[i][0] - line[i - 1][0], line[i][1] - line[i - 1][1]);
      seg.push(d); total += d;
    }
    let half = total / 2;
    for (let i = 1; i < line.length; i++) {
      if (half <= seg[i - 1]) {
        const t = seg[i - 1] ? half / seg[i - 1] : 0;
        return [line[i - 1][0] + (line[i][0] - line[i - 1][0]) * t, line[i - 1][1] + (line[i][1] - line[i - 1][1]) * t];
      }
      half -= seg[i - 1];
    }
    return line[line.length - 1];
  }

  // 길안내 경로: 흰 테두리 + 파란 선, 출발·도착 점. 경로 전체가 보이게 지도를 맞춘다.
  $effect(() => {
    const r = ui.route;
    if (!map || !r || r.coords.length < 2) return;
    const opts = { lineCap: 'round', lineJoin: 'round', interactive: false };
    const layer = L.layerGroup([
      L.polyline(r.coords, { ...opts, className: 'route-casing', weight: 13 }),
      L.polyline(r.coords, { ...opts, className: 'route-line', weight: 7 }),
      L.circleMarker(r.coords[0], { className: 'route-end', radius: 7, weight: 3, interactive: false }),
      L.circleMarker(r.coords[r.coords.length - 1], { className: 'route-end', radius: 7, weight: 3, interactive: false })
    ]).addTo(map);
    map.flyToBounds(L.latLngBounds(r.coords), { padding: [90, 90], maxZoom: 18.5, duration: 0.6 });
    return () => layer.remove();
  });

  // 선택한 건물 노란색 표시
  $effect(() => {
    const id = ui.selectedId;
    if (!map || !id) return;
    const poly = polys.get(id);
    poly?.getElement()?.classList.add('b-sel');
    labels.find((l) => l.id === id)?.tip.bringToFront();
    poly?.bringToFront();
    requestAnimationFrame(declutter);
    return () => { poly?.getElement()?.classList.remove('b-sel'); requestAnimationFrame(declutter); };
  });
</script>

<div class="map" class:zoom-far={zoomFar} class:zoom-near={zoomNear} bind:this={el} role="application" aria-label="캠퍼스 안내도. 건물을 누르면 정보가 나옵니다."></div>

<div class="map-title">
  <div class="legend" aria-label="범례">
    <div><i class="sw here"></i>현위치</div>
    <div><i class="sw fac"></i>주요 시설</div>
    <div><i class="sw aca"></i>강의·연구동</div>
    <div><i class="sw etc"></i>기타 건물</div>
    <div><i class="sw edge"></i>캠퍼스 경계</div>
    <div class="path-key"><i class="sw stairs"></i>계단 구간</div>
    {#if closedEdgeIds.size}<div class="path-key"><i class="sw closed"></i>통행 제한 구간</div>{/if}
  </div>
</div>

<div class="tools" role="group" aria-label="지도 조작">
  <button type="button" aria-label="확대" onclick={() => map?.zoomIn(0.75)}>
    <svg viewBox="0 0 24 24"><path d="M12 5v14M5 12h14" /></svg>
  </button>
  <button type="button" aria-label="축소" onclick={() => map?.zoomOut(0.75)}>
    <svg viewBox="0 0 24 24"><path d="M5 12h14" /></svg>
  </button>
  <button type="button" class="here-btn" aria-label="현위치로 이동" onclick={flyToHere}>
    <svg viewBox="0 0 24 24"><circle cx="12" cy="12" r="3.5" /><path d="M12 2v3M12 19v3M2 12h3M19 12h3" /><circle cx="12" cy="12" r="7.5" /></svg>
  </button>
  <button type="button" aria-label="캠퍼스 전체 보기" onclick={() => fitCampus(true)}>
    <svg viewBox="0 0 24 24"><path d="M4 9V4h5M20 9V4h-5M4 15v5h5M20 15v5h-5" /></svg>
  </button>
</div>

<style>
  .map { position: absolute; inset: 0; }
  .map :global(.stairs-line) { stroke: #6d28a6; fill: none; }
  .map :global(.closed-casing) { stroke: #fff; fill: none; }
  .map :global(.closed-line) { stroke: var(--here); fill: none; }
  .map :global(.no-entry) {
    position: absolute; left: -9px; top: -9px; width: 18px; height: 18px; border-radius: 50%;
    background: var(--here); box-shadow: 0 0 0 2px #fff;
  }
  .map :global(.no-entry)::after {
    content: ""; position: absolute; left: 4px; right: 4px; top: 7.5px; height: 3px; border-radius: 1px; background: #fff;
  }
  .map :global(.door) { stroke: #fff; fill: #5b6473; fill-opacity: 1; }
  .map:not(.zoom-near) :global(.door) { display: none; }
  .map:not(.zoom-near) :global(.place-lbl) { display: none; }
  .map :global(.route-casing) { stroke: #fff; fill: none; }
  .map :global(.route-line) { stroke: var(--route, #2563eb); fill: none; }
  .map :global(.route-end) { stroke: #fff; fill: var(--route, #2563eb); fill-opacity: 1; }

  .map-title { position: absolute; left: 20px; top: 20px; z-index: 800; pointer-events: none; display: flex; flex-direction: column; gap: 12px; }

  .legend {
    display: flex; flex-direction: column; gap: 8px; width: max-content;
    background: var(--panel); border: 1px solid var(--line); border-radius: var(--r);
    padding: 14px 16px; font-size: .84em; font-weight: 600; color: #3f4552;
  }
  .legend div { display: flex; align-items: center; gap: 11px; }
  .sw { width: 20px; height: 15px; border-radius: 2px; flex-shrink: 0; }
  .sw.aca { background: var(--mb-aca); border: 1px solid var(--mb-aca-line); }
  .sw.fac { background: var(--mb-fac); border: 1px solid var(--mb-fac-line); }
  .sw.etc { background: var(--mb-etc); border: 1px solid var(--mb-etc-line); }
  .sw.closed { height: 5px; background: var(--here); box-shadow: 0 0 0 1.5px #fff, 0 0 0 2.5px var(--line-2); border-radius: 3px; }
  .sw.stairs { height: 0; border-top: 3px dashed #6d28a6; border-radius: 0; }
  .sw.edge { height: 0; border-top: 2px dashed var(--map-edge); border-radius: 0; }
  .sw.here { width: 14px; height: 14px; border-radius: 50%; background: var(--here); margin: 0 3px; }


  .tools {
    position: absolute; right: 20px; bottom: 20px; z-index: 800; display: flex; flex-direction: column;
    background: var(--panel); border: 1px solid var(--line); border-radius: var(--r); overflow: hidden;
  }
  .tools button { width: 3.6em; height: 3.4em; border: 0; background: var(--panel); display: grid; place-items: center; cursor: pointer; }
  .tools button + button { border-top: 1px solid var(--line); }
  .tools button:active { background: var(--soft); }
  .tools svg { width: 1.45em; height: 1.45em; stroke: var(--ink); fill: none; stroke-width: 2; stroke-linecap: round; stroke-linejoin: round; }
  .tools .here-btn svg { stroke: var(--here); }

  @media (max-width: 1100px) {
    .legend { padding: 8px 10px; }
    .legend div:not(.path-key) { display: none; }
  }
</style>
