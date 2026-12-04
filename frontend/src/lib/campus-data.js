/* UOS 캠퍼스 지도 데이터
 * 출처: aaa/map_graph.json (보행 그래프), frontend/src/lib/campus-base.json (건물 외곽선·안내 경계)
 * 파이썬 지도(project/map_display.py)도 같은 파일을 쓴다. 지도가 바뀌면 원본 두 파일만 고친다.
 * 좌표는 GeoJSON과 같이 [경도, 위도] 순서. Leaflet에 넣을 때 뒤집어야 함.
 * outline:   안내용 캠퍼스 경계 [[경도, 위도], ...]
 * buildings: [buildingId|null, displayName|null, ring]
 * nodes:     [nodeId, 경도, 위도, name|null]  (name: 출입구 등 사람이 붙인 지점 이름)
 * edges:     [edgeId, from, to, coordinates, hasStairs]
 */
import base from './campus-base.json';
import graph from '../../../aaa/map_graph.json';

export const CAMPUS = {
  ...base,
  mapVersion: graph.mapVersion,
  nodes: graph.nodes.map(({ id, longitude, latitude, name }) => [id, longitude, latitude, name ?? null]),
  edges: graph.edges.map(({ id, from, to, geometry, hasStairs }) => [id, from, to, geometry.coordinates, hasStairs])
};
