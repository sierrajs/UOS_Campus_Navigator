"""Loopback-only Leaflet demo. Serves an explicit file allowlist, never .env."""
import json
import os
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlsplit,parse_qs
from campus_routing import ROOT,DATA,WalkingGraph

data=json.loads((DATA/'campus_map.json').read_text(encoding='utf8'))
graph=WalkingGraph(data)
DEFAULT_PORT = 8766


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
                start=[float(v) for v in q['start'][0].split(',')]; end=[float(v) for v in q['end'][0].split(',')]
                if len(start)!=2 or len(end)!=2: raise ValueError('좌표 형식을 확인해 주세요.')
                body=json.dumps(graph.route(start,end),ensure_ascii=False).encode(); mime='application/json'
            elif url.path=='/api/paths':
                body=json.dumps({'type':'MultiLineString','coordinates':graph.lines}).encode(); mime='application/json'
            else:
                files={
                    '/': (ROOT/'map_preview.html', 'text/html'),
                    '/campus.json': (DATA/'campus_map.json', 'application/json'),
                    '/entrances.json': (DATA/'campus_entrances.json', 'application/json'),
                    '/building-entrances.json': (DATA/'building_entrances.json', 'application/json'),
                }
                if url.path not in files:self.send_error(404);return
                path,mime=files[url.path]; body=path.read_bytes()
            self.send_response(200)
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
