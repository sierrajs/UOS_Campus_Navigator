"""Loopback-only Leaflet demo. Serves an explicit file allowlist, never .env."""
import json
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlsplit,parse_qs
from campus_routing import ROOT,DATA,WalkingGraph

data=json.loads((DATA/'campus_map.json').read_text(encoding='utf8'))
graph=WalkingGraph(data)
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
                files={'/':(ROOT/'map_preview.html','text/html'),'/campus.json':(DATA/'campus_map.json','application/json'),'/entrances.json':(DATA/'campus_entrances.json','application/json')}
                if url.path not in files:self.send_error(404);return
                path,mime=files[url.path]; body=path.read_bytes()
            self.send_response(200)
        except (ValueError,KeyError) as exc:
            body=json.dumps({'error':str(exc)},ensure_ascii=False).encode();mime='application/json';self.send_response(400)
        self.send_header('Content-Type',mime+'; charset=utf-8');self.send_header('Content-Length',str(len(body)));self.end_headers();self.wfile.write(body)

if __name__=='__main__':
    print('http://127.0.0.1:8765',flush=True)
    ThreadingHTTPServer(('127.0.0.1',8765),Handler).serve_forever()
