"""Loopback-only Leaflet demo. Serves an explicit file allowlist, never .env."""
import json
import math
import os
import sys
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

if not __package__:
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from project.backend.data import CampusData
from project.backend.errors import ApiError
from project.backend.routing import Router, route_coordinates
from project.campus_routing import ROOT, DATA, distance
from project.map_display import load_display_map

campus = CampusData(ROOT.parent)
router = Router(campus)
display_map = load_display_map(campus.graph, campus.mapping["buildings"])
display_paths = {"type": "MultiLineString",
                 "coordinates": [edge["geometry"]["coordinates"] for edge in campus.graph["edges"]]}
destinations = {building["osmId"]: bid for bid, building in campus.buildings.items()
                if building["routingNodeIds"]}
DEFAULT_PORT = 8766


def route_between_points(start, end):
    closed_edge_ids = campus.closed_edge_ids()
    node_ids = {nid for edge in campus.graph["edges"]
                if edge["id"] not in closed_edge_ids and edge.get("accessStatus") != "closed"
                for nid in (edge["from"], edge["to"])}
    if not node_ids:
        raise ValueError("사용 가능한 보행로가 없습니다.")
    coordinates = {nid: [campus.nodes[nid]["longitude"], campus.nodes[nid]["latitude"]] for nid in sorted(node_ids)}
    a = min(coordinates, key=lambda nid: distance(start, coordinates[nid]))
    b = min(coordinates, key=lambda nid: distance(end, coordinates[nid]))
    snaps = [distance(start, coordinates[a]), distance(end, coordinates[b])]
    if max(snaps) > 70:
        raise ValueError("보행로에서 너무 멉니다. 지도에 표시된 길 가까이를 선택해 주세요.")
    result = router.shortest([(a, a)], [(b, b)], lambda _: True, closed_edge_ids=closed_edge_ids)
    if result is None:
        raise ValueError("두 지점의 보행로가 연결되어 있지 않습니다.")
    _, _, steps = result
    return {"coordinates": route_coordinates(steps) or [coordinates[a], coordinates[b]],
            "distance_m": round(sum(edge["distanceM"] for _, _, edge in steps), 1),
            "snap_m": [round(value, 1) for value in snaps]}


def route_to_building(start, osm_id):
    bid = destinations.get(osm_id)
    if bid is None:
        raise ValueError("출입구가 보행로에 연결된 건물을 선택해 주세요.")
    goals = router.resolve({"kind": "building", "buildingId": bid})
    closed_edge_ids = campus.closed_edge_ids()
    scale = math.cos(math.radians(start[1]))
    best = None
    for edge in campus.graph["edges"]:
        if edge["id"] in closed_edge_ids or edge.get("accessStatus") == "closed":
            continue
        line = edge["geometry"]["coordinates"]
        lengths = [distance(a, b) for a, b in zip(line, line[1:])]
        total_length = sum(lengths)
        walked = 0
        for index, (a, b, length) in enumerate(zip(line, line[1:], lengths)):
            if length == 0:
                continue
            dx, dy = (b[0] - a[0]) * scale, b[1] - a[1]
            t = ((start[0] - a[0]) * scale * dx + (start[1] - a[1]) * dy) / (dx * dx + dy * dy)
            t = max(0, min(1, t))
            projected = [a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t]
            offset = distance(start, projected)
            if best is None or offset < best[0]:
                fraction = (walked + t * length) / total_length
                best = offset, edge, index, projected, fraction
            walked += length
    if best is None or best[0] > 70:
        raise ValueError("보행로에서 너무 멉니다. 길 가까이를 선택해 주세요.")
    offset, edge, index, projected, fraction = best
    a, b = edge["from"], edge["to"]
    starts = [(nid, nid) for nid in (a, b)]
    costs = {a: edge["distanceM"] * fraction, b: edge["distanceM"] * (1 - fraction)}
    route = router.shortest(starts, goals, lambda _: True, initial_costs=costs, closed_edge_ids=closed_edge_ids)
    if route is None:
        raise ValueError("선택한 출발점에서 접근할 수 있는 출입구가 없습니다.")
    origin, destination, steps = route
    line = edge["geometry"]["coordinates"]
    approach = line[index::-1] if origin == a else line[index + 1:]
    coordinates = [projected, *approach, *route_coordinates(steps)[1:]]
    entrance = next((e for e in campus.entrances if e["id"] == destination["entranceId"]), None)
    return {
        "coordinates": coordinates,
        "distance_m": round(costs[origin] + sum(e["distanceM"] for _, _, e in steps), 1),
        "snap_m": [round(offset, 1)],
        "destination_name": entrance["name"] if entrance else destination["label"],
        "entrance_id": destination["entranceId"],
        "entrance_position_unverified": entrance is not None and entrance["verificationStatus"] != "field_verified",
    }


class LoopbackServer(ThreadingHTTPServer):
    # On Windows, SO_REUSEADDR can let two Python servers bind the same port.
    # Disable it so a real port collision is detected and the next port is used.
    allow_reuse_address = False


def bind_available_server(preferred_port=DEFAULT_PORT, attempts=20):
    """Bind to the first available loopback port without exposing the server."""
    last_error = None
    for port in range(preferred_port, preferred_port + attempts):
        try:
            return LoopbackServer(('127.0.0.1', port), Handler), port
        except OSError as exc:
            last_error = exc
    raise OSError(f'{preferred_port}~{preferred_port + attempts - 1} 포트가 모두 사용 중입니다.') from last_error


class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        url=urlsplit(self.path)
        try:
            if url.path=='/api/route':
                q=parse_qs(url.query)
                start = [float(v) for v in q['start'][0].split(',')]
                if len(start) != 2 or not all(map(math.isfinite, start)):
                    raise ValueError('좌표 형식을 확인해 주세요.')
                if 'building' in q:
                    result = route_to_building(start, q['building'][0])
                else:
                    end = [float(v) for v in q['end'][0].split(',')]
                    if len(end) != 2 or not all(map(math.isfinite, end)):
                        raise ValueError('좌표 형식을 확인해 주세요.')
                    result = route_between_points(start, end)
                body=json.dumps(result,ensure_ascii=False).encode(); mime='application/json'
            elif url.path == '/api/building-destinations':
                names = {osm_id: campus.buildings[bid]["name"] for osm_id, bid in destinations.items()}
                body = json.dumps(names, ensure_ascii=False).encode()
                mime = 'application/json'
            elif url.path == '/campus.json':
                body = json.dumps(display_map, ensure_ascii=False).encode()
                mime = 'application/json'
            elif url.path == '/api/paths':
                body = json.dumps(display_paths).encode()
                mime = 'application/json'
            else:
                files={
                    '/': (ROOT/'map_preview.html', 'text/html'),
                    '/entrances.json': (DATA/'campus_entrances.json', 'application/json'),
                    '/building-entrances.json': (DATA/'building_entrances.json', 'application/json'),
                }
                if url.path not in files:self.send_error(404);return
                path,mime=files[url.path]; body=path.read_bytes()
            self.send_response(200)
        except ApiError as exc:
            body = json.dumps({'error': exc.detail}, ensure_ascii=False).encode()
            mime = 'application/json'
            self.send_response(exc.status)
        except (ValueError,KeyError) as exc:
            body=json.dumps({'error':str(exc)},ensure_ascii=False).encode();mime='application/json';self.send_response(400)
        self.send_header('Content-Type',mime+'; charset=utf-8');self.send_header('Content-Length',str(len(body)));self.end_headers();self.wfile.write(body)

if __name__=='__main__':
    preferred_port = int(os.environ.get('MAP_PORT', str(DEFAULT_PORT)))
    server, port = bind_available_server(preferred_port)
    url = f'http://127.0.0.1:{port}'
    if port != preferred_port:
        print(f'{preferred_port} 포트가 사용 중이어서 {port} 포트를 사용합니다.', flush=True)
    print(url, flush=True)
    if os.environ.get('MAP_OPEN_BROWSER', '1') != '0':
        webbrowser.open(url)
    server.serve_forever()
