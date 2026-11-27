"""Offline Tkinter viewer for the frontend campus basemap."""
import json
import math
import tkinter as tk
from collections import defaultdict
from pathlib import Path
from tkinter import ttk

if __package__:
    from .map_display import PROJECT_ROOT, load_display_map
else:
    from map_display import PROJECT_ROOT, load_display_map

class CampusMap(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title('서울시립대학교 · 캠퍼스 안내 지도')
        self.geometry('1200x850')
        data_dir = Path(__file__).with_name('data')
        graph = json.loads((PROJECT_ROOT / 'aaa/map_graph.json').read_text(encoding='utf-8'))
        config = json.loads((data_dir / 'backend_config.json').read_text(encoding='utf-8'))
        self.data = load_display_map(graph, config['buildings'])
        self.entrances = json.loads((data_dir / 'campus_entrances.json').read_text(encoding='utf-8'))['entrances']
        entrance_data = json.loads((data_dir / 'building_entrances.json').read_text(encoding='utf-8'))
        points = list(entrance_data['points'])
        for building in entrance_data.get('additional_buildings', []):
            points.extend(building['points'])
        self.building_entrances = defaultdict(list)
        for point in points:
            self.building_entrances[tuple(point['coordinates'])].append(point)
        self.scale = 1
        self.ox = self.oy = 0
        bar = ttk.Frame(self, padding=10)
        bar.pack(fill='x')
        ttk.Label(bar, text='서울시립대학교 | 빨강: 학교 경계 · 회색: 건물 · 파랑: 보행로', font=('맑은 고딕', 12, 'bold')).pack(side='left')
        ttk.Button(bar, text='전체 보기', command=self.fit).pack(side='right')
        self.labels = tk.BooleanVar(value=True)
        ttk.Checkbutton(bar, text='건물명·출입구명', variable=self.labels, command=self.draw).pack(side='right')
        self.status = tk.StringVar(value='휠: 확대/축소 · 왼쪽 드래그: 이동 · 클릭: 좌표 복사 / 건물명 확인')
        ttk.Label(self, textvariable=self.status, padding=8).pack(side='bottom', fill='x')
        ttk.Label(self, text=self.data['attribution']+' | 안내용 경계', padding=5).pack(side='bottom')
        self.canvas = tk.Canvas(self, background='#f4f6f8', highlightthickness=0)
        self.canvas.pack(fill='both', expand=True)
        self.canvas.bind('<Configure>', self.resize)
        self.canvas.bind('<MouseWheel>', self.zoom)
        self.canvas.bind('<ButtonPress-1>', self.press)
        self.canvas.bind('<B1-Motion>', self.drag)
        self.canvas.bind('<ButtonRelease-1>', self.click)
        self.canvas.bind('<Motion>', self.hover)
        self.item_names = {}
        self.fitted = False

    def project(self, p):
        return ((p[0]-127.059171)*111320*math.cos(math.radians(37.583069)), -(p[1]-37.583069)*111320)

    def screen(self, p):
        x,y = self.project(p)
        return x*self.scale+self.ox, y*self.scale+self.oy

    def resize(self, event):
        if not self.fitted:
            self.fit()
        else:
            self.draw()

    def fit(self):
        w,s,e,n = self.data['bbox']
        x1,y1 = self.project([w,n]); x2,y2 = self.project([e,s])
        width,height = max(self.canvas.winfo_width(),100), max(self.canvas.winfo_height(),100)
        self.scale = min((width-70)/(x2-x1), (height-70)/(y2-y1))
        self.ox = width/2-(x1+x2)/2*self.scale
        self.oy = height/2-(y1+y2)/2*self.scale
        self.fitted = True
        self.draw()

    def draw(self):
        c=self.canvas; c.delete('all'); self.item_names={}
        features=self.data['features']
        boundary=features[0]
        for f in sorted(features, key=lambda f: {'boundary':0,'water':1,'path':2,'building':3}[f['properties']['layer']]):
            props=f['properties']; geom=f['geometry']; kind=props['layer']
            points=geom['coordinates'][0] if geom['type']=='Polygon' else geom['coordinates']
            flat=[v for p in points for v in self.screen(p)]
            if kind=='boundary':
                c.create_polygon(flat, fill='#e9f2e5', outline='')
                continue
            if geom['type']=='Polygon':
                item=c.create_polygon(flat, fill='#b9d9eb' if kind=='water' else '#cbd2dc', outline='#95a3b5', width=1)
            else:
                foot=props.get('highway') in ('footway','path','pedestrian','steps')
                item=c.create_line(flat, fill='#4e9bc5' if foot else '#a5abb2', width=2 if foot else 4)
            name=props.get('name') or ('보행로' if kind == 'path' else '이름 없는 건물')
            self.item_names[item]=name+' · '+props['osm_id']
            if kind=='building' and props.get('name') and self.labels.get():
                xs=flat[::2]; ys=flat[1::2]
                label=c.create_text((min(xs)+max(xs))/2,(min(ys)+max(ys))/2,text=props['name'],font=('맑은 고딕',9),fill='#25344b')
                self.item_names[label]=name+' · '+props['osm_id']
        flat=[v for p in boundary['geometry']['coordinates'][0] for v in self.screen(p)]
        c.create_line(flat, fill='#e5484d', width=3)
        for entrance in self.entrances:
            x,y=self.screen(entrance['coordinates'])
            symbol=c.create_oval(x-13,y-13,x+13,y+13,fill='#0f766e',outline='white',width=2,tags=('entrance',))
            # Doorway icon; drawn as geometry to avoid missing-font symbols.
            c.create_line(x-5,y+7,x-5,y-7,x+5,y-7,x+5,y+7,fill='white',width=2)
            c.create_line(x-8,y+7,x+8,y+7,fill='white',width=2)
            self.item_names[symbol]=entrance['name']
            if not self.labels.get():
                continue
            label=c.create_text(x+19,y,text=entrance['name'],anchor='w',font=('맑은 고딕',10,'bold'),fill='#115e59',tags=('entrance_label',))
            box=c.bbox(label)
            background=c.create_rectangle(box[0]-4,box[1]-3,box[2]+4,box[3]+3,fill='white',outline='#99d5ce')
            c.tag_raise(label)
            for item in (symbol,label,background):self.item_names[item]=entrance['name']
        for coordinates, points in self.building_entrances.items():
            x,y=self.screen(coordinates)
            name=' / '.join(point['name'] for point in points)
            symbol=c.create_oval(x-11,y-11,x+11,y+11,fill='#f97316',outline='white',width=2,tags=('building_entrance',))
            c.create_text(x,y,text='E',font=('Arial',8,'bold'),fill='white')
            note='사용자 현장 좌표 반영, 측량값 아님' if any(point['confidence']=='user_corrected' for point in points) else '대피도 기반 추정, 현장 미검증'
            self.item_names[symbol]=name+' · '+note
            if not self.labels.get():
                continue
            label=c.create_text(x+16,y,text=name,anchor='w',font=('맑은 고딕',9,'bold'),fill='#9a3412',tags=('building_entrance_label',))
            box=c.bbox(label)
            background=c.create_rectangle(box[0]-3,box[1]-2,box[2]+3,box[3]+2,fill='white',outline='#fdba74')
            c.tag_raise(label)
            for item in (symbol,label,background):self.item_names[item]=name+' · '+note
        c.create_text(25,25,text='N ↑',font=('Arial',14,'bold'),anchor='nw')

    def zoom(self,event):
        factor=1.2 if event.delta>0 else 1/1.2
        if not .08 < self.scale*factor < 40: return
        self.ox=event.x+(self.ox-event.x)*factor
        self.oy=event.y+(self.oy-event.y)*factor
        self.scale*=factor
        self.draw()

    def press(self,event):
        self.start=(event.x,event.y); self.previous=self.start

    def drag(self,event):
        self.ox+=event.x-self.previous[0]; self.oy+=event.y-self.previous[1]
        self.previous=(event.x,event.y); self.draw()

    def coordinate_text(self,event):
        lon=127.059171+(event.x-self.ox)/self.scale/(111320*math.cos(math.radians(37.583069)))
        lat=37.583069-(event.y-self.oy)/self.scale/111320
        return f'{lat:.7f}, {lon:.7f}'

    def hover(self,event):
        names=[self.item_names[i] for i in self.canvas.find_overlapping(event.x-2,event.y-2,event.x+2,event.y+2) if i in self.item_names]
        self.status.set(self.coordinate_text(event)+(' | '+names[-1] if names else ' | 클릭하면 좌표 복사'))

    def click(self,event):
        if abs(event.x-self.start[0])+abs(event.y-self.start[1])<5:
            text=self.coordinate_text(event)
            self.clipboard_clear(); self.clipboard_append(text)
            self.status.set('좌표 복사됨: '+text)

if __name__=='__main__':
    CampusMap().mainloop()
