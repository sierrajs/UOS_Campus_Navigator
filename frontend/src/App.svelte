<script>
  import { onMount, untrack } from 'svelte';
  import { CONFIG } from './lib/config.js';
  import { CAMPUS } from './lib/campus-data.js';
  import { api, closedEdgesOf } from './lib/api.js';
  import { nodePosition } from './lib/route-mock.js';
  import { ui, selectBuilding, clearSelection, setAvoidStairs, openScreen, goHome, showOnMap, showRoute, refreshRoute } from './lib/ui.svelte.js';

  import TopBar from './components/TopBar.svelte';
  import CampusMap from './components/CampusMap.svelte';
  import Rail from './components/Rail.svelte';
  import Stage from './components/Stage.svelte';
  import BuildingSearch from './screens/BuildingSearch.svelte';
  import CourseSearch from './screens/CourseSearch.svelte';
  import Notices from './screens/Notices.svelte';

  let mapRef;
  let kiosk = $state(null);
  let notices = $state.raw([]);
  let closedEdgeIds = $state.raw(new Set());

  // 키오스크 응답에 location이 없으면 출발 지점(nodeId)의 좌표로 현위치 핀을 찍는다
  function withLocation(k) {
    if (!k || k.location) return k;
    const p = nodePosition(k.nodeId);
    return p ? { ...k, location: { latitude: p[1], longitude: p[0] } } : k;
  }

  onMount(() => {
    const controller = new AbortController();
    const { signal } = controller;
    let timer;
    let lastItems;

    api.kiosk(CONFIG.kioskId).then((result) => {
      if (!signal.aborted) kiosk = withLocation(result);
    }).catch(() => { /* 키오스크 위치를 사용할 수 없어도 지도와 공지를 표시한다. */ });

    async function updateNotices() {
      try {
        const result = await api.notices(signal);
        if (signal.aborted) return;
        const items = result.items ?? [];
        const serialized = JSON.stringify(items);
        if (serialized !== lastItems) {
          lastItems = serialized;
          notices = items;
        }

        const nextEdges = result.closedEdgeIds ? new Set(result.closedEdgeIds) : closedEdgesOf(items);
        if (nextEdges.size !== closedEdgeIds.size || [...nextEdges].some((id) => !closedEdgeIds.has(id))) {
          closedEdgeIds = nextEdges;
          void refreshRoute();
        }
      } catch {
        // 일시적인 연결 오류가 나도 마지막으로 받은 공지와 통제를 표시한다.
      } finally {
        if (!signal.aborted) timer = setTimeout(updateNotices, CONFIG.noticePollMs);
      }
    }

    void updateNotices();
    return () => {
      controller.abort();
      clearTimeout(timer);
    };
  });

  // 일정 시간 입력이 없으면 홈 화면으로 되돌린다 (다음 사람을 위해 검색어·선택 정리)
  onMount(() => {
    let timer;
    const reset = () => {
      goHome();
      clearSelection();
      setAvoidStairs(false);
      mapRef?.fitCampus(true);
    };
    const bump = () => {
      clearTimeout(timer);
      timer = setTimeout(reset, CONFIG.idleResetMs);
    };
    const events = ['pointerdown', 'keydown', 'wheel'];
    events.forEach((e) => document.addEventListener(e, bump, { passive: true }));
    bump();
    return () => {
      clearTimeout(timer);
      events.forEach((e) => document.removeEventListener(e, bump));
    };
  });

  // 다른 화면에서 건물을 고르고 돌아오면 지도를 그 건물로 옮긴다
  $effect(() => {
    if (!ui.focusRequest) return;
    untrack(() => { if (ui.selectedId) mapRef?.flyToBuilding(ui.selectedId); });
  });

  function pickFromList(id) {
    selectBuilding(id);
    mapRef?.flyToBuilding(id);
  }

  // 길안내: 홈 지도로 돌아가 키오스크 → 건물 경로를 바로 그린다 (POST /routes)
  const toRoute = (source) => (id) => showRoute(id, () => api.route(kiosk, id, ui.avoidStairs), source);
</script>

<div class="app" inert={ui.screen !== 'home'}>
  <TopBar {notices} onopen={() => openScreen('notices')} />

  <main class="map-wrap" aria-label="캠퍼스 안내도">
    <CampusMap bind:this={mapRef} {kiosk} {closedEdgeIds} />

    {#if ui.toast}
      <div class="toast" role="status">{ui.toast}</div>
    {/if}
  </main>

  <Rail
    noticeCount={notices.length}
    active={ui.mapSource}
    route={ui.route}
    onclose={clearSelection}
    ongo={(id) => toRoute(ui.mapSource)(id)}
    onbuilding={() => openScreen('building')}
    oncourse={() => openScreen('course')}
    onnotices={() => openScreen('notices')}
    onpick={pickFromList}
  />

  <!-- 오른쪽 패널 아래 여백: OpenStreetMap 라이선스(ODbL)상 지도와 함께 표시해야 하는 출처 -->
  <p class="attr">{CAMPUS.attribution}</p>

</div>

{#if ui.screen !== 'home'}
  {#key ui.screenKey}
    {#if ui.screen === 'building'}
      <Stage label="건물로 찾기">
        <BuildingSearch {kiosk} onhome={goHome} onroute={toRoute('building')} />
      </Stage>
    {:else if ui.screen === 'course'}
      <Stage label="강의로 찾기">
        <CourseSearch {kiosk} onhome={goHome} onroute={toRoute('course')} />
      </Stage>
    {:else if ui.screen === 'notices'}
      <Stage label="공지사항">
        <Notices {notices} initialId={ui.noticeId} onhome={goHome} onmap={(id) => showOnMap(id)} />
      </Stage>
    {/if}
  {/key}
{/if}

<style>
  .app {
    height: 100%; display: grid; gap: var(--gap);
    grid-template-columns: minmax(0, 1fr) clamp(17rem, 24vw, 27rem);
    /* 지도는 아래 끝까지, 오른쪽 패널은 원래 높이 그대로 두고 그 아래 줄에 출처를 둔다 */
    grid-template-rows: auto minmax(0, 1fr) auto;
    grid-template-areas: "top top" "map rail" "map attr";
  }
  .map-wrap {
    grid-area: map; position: relative; min-height: 0; overflow: hidden;
    background: var(--map-out); border: 1px solid var(--line); border-radius: var(--r);
  }
  .attr {
    grid-area: attr; margin: 0; padding: 0 6px; text-align: right;
    font-size: .78em; line-height: 1.5; color: var(--ink-3);
  }
  .toast {
    position: absolute; left: 50%; top: 20px; transform: translateX(-50%); z-index: 950;
    background: var(--ink); color: #fff; border-radius: var(--r); padding: .65em 1.3em;
    font-size: .92em; font-weight: 500; max-width: calc(100% - 32px); text-align: center;
  }

  @media (max-width: 1100px) {
    .app { grid-template-columns: minmax(0, 1fr) clamp(12.5rem, 30vw, 17rem); }
  }
  @media (max-width: 560px) {
    :global(html), :global(body) { height: auto; }
    :global(body) { overflow: auto; }
    .app {
      height: auto; grid-template-columns: minmax(0, 1fr);
      grid-template-rows: auto 64vh auto auto; grid-template-areas: "top" "map" "rail" "attr";
    }
    .map-wrap { min-height: 340px; }
  }
</style>
