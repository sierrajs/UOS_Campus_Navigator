import base from './campus-base.json';
import graph from '../../../aaa/map_graph.json';

// Display coordinates use GeoJSON order: [longitude, latitude].
export const CAMPUS = {
  ...base,
  mapVersion: graph.mapVersion,
  edges: graph.edges.map(({ id, from, to, geometry }) => [id, from, to, geometry.coordinates])
};
