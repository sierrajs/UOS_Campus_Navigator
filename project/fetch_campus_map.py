"""Download a small OSM extract and export a reviewable campus map."""
import json
import xml.etree.ElementTree as ET
from datetime import datetime, timezone
from pathlib import Path
from urllib.request import Request, urlopen

ROOT = Path(__file__).resolve().parent
URL = 'https://api.openstreetmap.org/api/0.6/map?bbox=127.050,37.579,127.065,37.588'

def main():
    request = Request(URL, headers={'User-Agent': 'UOS-Campus-Boundary-Review/1.0'})
    with urlopen(request, timeout=60) as response:
        doc = ET.fromstring(response.read())
    nodes = {n.attrib['id']: [float(n.attrib['lon']), float(n.attrib['lat'])] for n in doc.findall('node')}
    boundary = None
    features = []
    for way in doc.findall('way'):
        tags = {t.attrib['k']: t.attrib['v'] for t in way.findall('tag')}
        refs = [n.attrib['ref'] for n in way.findall('nd')]
        if any(ref not in nodes for ref in refs):
            continue
        coords = [nodes[ref] for ref in refs]
        if len(coords) < 2:
            continue
        is_boundary = way.attrib['id'] == '1012785889'
        if not (is_boundary or 'building' in tags or 'highway' in tags or tags.get('natural') == 'water'):
            continue
        polygon = is_boundary or ('building' in tags or tags.get('natural') == 'water') and coords[0] == coords[-1]
        kind = 'boundary' if is_boundary else 'building' if 'building' in tags else 'water' if tags.get('natural') == 'water' else 'path'
        feature = {'type': 'Feature', 'properties': {**tags, 'osm_id': 'way/' + way.attrib['id'], 'layer': kind},
                   'geometry': {'type': 'Polygon' if polygon else 'LineString', 'coordinates': [coords] if polygon else coords}}
        if is_boundary:
            boundary = feature
        else:
            features.append(feature)
    if boundary is None:
        raise RuntimeError('Expected campus boundary was not present; no files written.')
    ring = boundary['geometry']['coordinates'][0]
    assert len(ring) > 3 and ring[0] == ring[-1]
    west, east = min(p[0] for p in ring), max(p[0] for p in ring)
    south, north = min(p[1] for p in ring), max(p[1] for p in ring)
    # Preserve nearby context and complete ways; these are deliberately not clipped.
    features = [f for f in features if any(west-.0005 <= p[0] <= east+.0005 and south-.0005 <= p[1] <= north+.0005
                for p in (f['geometry']['coordinates'][0] if f['geometry']['type'] == 'Polygon' else f['geometry']['coordinates']))]
    metadata = {'source': URL, 'downloaded_at': datetime.now(timezone.utc).isoformat(),
                'attribution': '© OpenStreetMap contributors', 'license': 'https://www.openstreetmap.org/copyright',
                'note': 'OSM campus boundary, not a surveyed legal boundary. Context ways are untrimmed. Building relation multipolygons are not included in this preview.',
                'bbox': [west, south, east, north], 'reference_point': [127.059171, 37.583069]}
    out = ROOT / 'data'
    out.mkdir(exist_ok=True)
    for name, items in [('campus_boundary.json', [boundary]), ('campus_map.json', [boundary] + features)]:
        (out / name).write_text(json.dumps({'type': 'FeatureCollection', **metadata, 'features': items}, ensure_ascii=False, indent=2), encoding='utf-8')
    print(json.dumps({'boundary_vertices': len(ring), 'bbox': metadata['bbox'], 'features': len(features)}, ensure_ascii=True))
    # Retain the requested navigation adjustment after refreshing OSM data.
    (out / 'campus_map_osm_original.json').write_bytes((out / 'campus_map.json').read_bytes())
    from campus_routing import prepare, verify
    verify(prepare())

if __name__ == '__main__':
    main()
