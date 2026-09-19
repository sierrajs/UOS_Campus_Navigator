"""Prepare the user-adjusted boundary and a conservative walking graph."""
import json
import math
import heapq
from pathlib import Path
from collections import Counter

ROOT = Path(__file__).resolve().parent
DATA = ROOT / 'data'

def inside(p, ring):
    x,y=p; result=False
    for a,b in zip(ring,ring[1:]):
        if (a[1]>y)!=(b[1]>y) and x < (b[0]-a[0])*(y-a[1])/(b[1]-a[1])+a[0]: result=not result
    return result

def distance(a,b):
    return math.hypot((a[0]-b[0])*111320*math.cos(math.radians((a[1]+b[1])/2)), (a[1]-b[1])*111320)

def prepare():
    original=DATA/'campus_map_osm_original.json'
    if not original.exists():
        original.write_bytes((DATA/'campus_map.json').read_bytes())
    data=json.loads(original.read_text(encoding='utf8'))
    ring=data['features'][0]['geometry']['coordinates'][0]
    # Remove only the southeast protrusion, joining its outer edge to the neck.
    a=ring.index([127.0642167,37.5847515]); b=ring.index([127.0628297,37.5824727])
    cut_lat=37.5824559
    start,end=ring[a],ring[a+1]
    t=(cut_lat-start[1])/(end[1]-start[1])
    intersection=[start[0]+t*(end[0]-start[0]),cut_lat]
    adjusted=ring[:a+1]+[intersection]+ring[b:]
    # Follow the east exterior of Science and Technology Hall, within the gap
    # to the neighbouring school. Preserve the original OSM boundary separately.
    north=adjusted.index([127.0576739,37.585944])
    south=adjusted.index([127.0578136,37.5853098])
    adjusted=adjusted[:north+1]+[
        [127.057772,37.58589],
        [127.057809,37.58533],
    ]+adjusted[south:]
    data['features'][0]['geometry']['coordinates']=[adjusted]
    data['bbox']=[min(p[0] for p in adjusted),min(p[1] for p in adjusted),max(p[0] for p in adjusted),max(p[1] for p in adjusted)]
    data['features'][0]['properties']['boundary_kind']='local_navigation_boundary'
    data['boundary_adjustment']={'reason':'User excluded southeast protrusion for campus navigation', 'cut_latitude':cut_lat, 'osm_original':'campus_map_osm_original.json'}
    data['boundary_adjustment']['building_clearance']={
        'osm_id':'way/627291866',
        'reason':'Move boundary outside the east wall near 37.5856699, 127.0576903',
        'review_reference':[127.0576903,37.5856699],
    }
    data['note']='Locally adjusted navigation boundary, not a legal property boundary. Nearby OSM context is preserved.'
    for name,features in [('campus_map.json',data['features']),('campus_boundary.json',[data['features'][0]])]:
        (DATA/name).write_text(json.dumps({**data,'features':features},ensure_ascii=False,indent=2),encoding='utf8')
    return data

class WalkingGraph:
    def __init__(self,data):
        self.nodes={}; self.edges={}; self.lines=[]
        ring=data['features'][0]['geometry']['coordinates'][0]
        allowed={'footway','path','pedestrian','steps','service','residential','living_street'}
        for f in data['features']:
            p=f['properties']; g=f['geometry']
            if g['type']!='LineString' or p.get('highway') not in allowed: continue
            if p.get('foot') in ('no','private') or (p.get('access') in ('no','private') and p.get('foot') not in ('yes','designated','permissive')): continue
            # Grade-separated ways must not join just because their coordinates coincide.
            level=p.get('layer','0')
            for a,b in zip(g['coordinates'],g['coordinates'][1:]):
                if not all(inside(q,ring) for q in [a,b,[(a[0]+b[0])/2,(a[1]+b[1])/2]]): continue
                ka=(*a,level); kb=(*b,level)
                self.nodes[ka]=a; self.nodes[kb]=b
                w=distance(a,b)
                self.edges.setdefault(ka,[]).append((kb,w))
                self.edges.setdefault(kb,[]).append((ka,w))
                self.lines.append([a,b])
        self.components=[]; seen=set()
        for start in self.nodes:
            if start in seen: continue
            group=[]; stack=[start]; seen.add(start)
            while stack:
                u=stack.pop(); group.append(u)
                for v,_ in self.edges[u]:
                    if v not in seen: seen.add(v); stack.append(v)
            self.components.append(group)
        self.components.sort(key=len,reverse=True)

    def route(self,start,end):
        if not self.nodes: raise ValueError('사용 가능한 보행로가 없습니다.')
        a=min(self.nodes,key=lambda k:distance(start,self.nodes[k]))
        b=min(self.nodes,key=lambda k:distance(end,self.nodes[k]))
        snaps=[distance(start,self.nodes[a]),distance(end,self.nodes[b])]
        if max(snaps)>70: raise ValueError('보행로에서 너무 멉니다. 파란 길 가까이를 선택해 주세요.')
        dist={a:0}; prev={}; queue=[(0,a)]
        while queue:
            cost,u=heapq.heappop(queue)
            if cost!=dist[u]: continue
            if u==b: break
            for v,w in self.edges[u]:
                if cost+w<dist.get(v,float('inf')):
                    dist[v]=cost+w; prev[v]=u; heapq.heappush(queue,(cost+w,v))
        if b not in dist: raise ValueError('두 지점의 보행로가 연결되어 있지 않습니다. 임의로 연결하지 않았습니다.')
        path=[b]
        while path[-1]!=a:path.append(prev[path[-1]])
        return {'coordinates':[self.nodes[k] for k in reversed(path)],'distance_m':round(dist[b],1),'snap_m':[round(v,1) for v in snaps]}

def verify(data):
    graph=WalkingGraph(data)
    group=graph.components[0]
    west=min(group,key=lambda k:k[0]); east=max(group,key=lambda k:k[0]); north=max(group,key=lambda k:k[1]); south=min(group,key=lambda k:k[1])
    results=[graph.route(graph.nodes[a],graph.nodes[b]) for a,b in [(west,east),(north,south),(west,north)]]
    ring=data['features'][0]['geometry']['coordinates'][0]
    assert not inside([127.0623,37.5803],ring)
    assert inside([127.059171,37.583069],ring)
    assert all(r['distance_m']>0 for r in results)
    report={'nodes':len(graph.nodes),'segments':len(graph.lines),'components':len(graph.components),'largest_component_nodes':len(group),'component_sizes':[len(c) for c in graph.components], 'test_distances_m':[r['distance_m'] for r in results], 'join_method':'Exact coordinate and layer; no inferred gap bridging', 'limitations':['No entrance validation','Endpoints snap to existing vertices within 70m','No indoor routing','Walking access tags filtered; real-world availability unverified']}
    (DATA/'routing_test_report.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf8')
    print(json.dumps(report,ensure_ascii=True))

if __name__=='__main__':verify(prepare())
