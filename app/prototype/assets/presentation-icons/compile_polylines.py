"""Build-time Lucide SVG -> native vector polyline data (not a runtime dependency).

Requires fontTools. Curves use 12 segments per cubic/quadratic; SVG arcs are
converted by fontTools to cubic curves. Coordinates remain in 24x24 viewBox.
Original SVGs and the ISC license stay alongside this generated JSON.
"""
from pathlib import Path
import json
import math
import re
import xml.etree.ElementTree as ET
from fontTools.pens.basePen import BasePen
from fontTools.svgLib.path.parser import parse_path

ROOT=Path(__file__).parent

class FlattenPen(BasePen):
    def __init__(self):
        super().__init__(None)
        self.lines=[]
        self.current=[]
    def _flush(self):
        if len(self.current)>1:self.lines.append(self.current)
        self.current=[]
    def _moveTo(self,p):
        self._flush();self.current=[list(p)]
    def _lineTo(self,p):self.current.append(list(p))
    def _curveToOne(self,p1,p2,p3):
        p0=self._getCurrentPoint()
        for i in range(1,13):
            t=i/12;u=1-t
            self.current.append([u*u*u*p0[j]+3*u*u*t*p1[j]+3*u*t*t*p2[j]+t*t*t*p3[j] for j in (0,1)])
    def _qCurveToOne(self,p1,p2):
        p0=self._getCurrentPoint()
        for i in range(1,13):
            t=i/12;u=1-t
            self.current.append([u*u*p0[j]+2*u*t*p1[j]+t*t*p2[j] for j in (0,1)])
    def _closePath(self):
        if self.current and self.current[-1]!=self.current[0]:self.current.append(self.current[0][:])
        self._flush()
    def _endPath(self):self._flush()

def geometry(el):
    tag=el.tag.split('}')[-1]
    def n(key,default=0):return float(el.attrib.get(key,default))
    if tag=='path':return el.attrib['d']
    if tag=='line':return f'M{n("x1")} {n("y1")} L{n("x2")} {n("y2")}'
    if tag in ('polyline','polygon'):
        coords=[float(v) for v in re.findall(r'[-+]?(?:\d*\.\d+|\d+)',el.attrib['points'])]
        points=list(zip(coords[::2],coords[1::2]))
        return 'M'+' L'.join(f'{x} {y}' for x,y in points)+(' Z' if tag=='polygon' else '')
    if tag in ('circle','ellipse'):
        cx,cy=n('cx'),n('cy');rx=n('r') if tag=='circle' else n('rx');ry=n('r') if tag=='circle' else n('ry')
        # Two half-circle arcs yield four cubic quarters, each with <=12 segments.
        return f'M{cx-rx} {cy} A{rx} {ry} 0 1 0 {cx+rx} {cy} A{rx} {ry} 0 1 0 {cx-rx} {cy} Z'
    if tag=='rect':
        x,y,w,h=n('x'),n('y'),n('width'),n('height')
        rx=min(n('rx',n('ry')),w/2);ry=min(n('ry',rx),h/2)
        if not rx or not ry:return f'M{x} {y} H{x+w} V{y+h} H{x} Z'
        return (f'M{x+rx} {y} H{x+w-rx} A{rx} {ry} 0 0 1 {x+w} {y+ry} '
                f'V{y+h-ry} A{rx} {ry} 0 0 1 {x+w-rx} {y+h} H{x+rx} '
                f'A{rx} {ry} 0 0 1 {x} {y+h-ry} V{y+ry} A{rx} {ry} 0 0 1 {x+rx} {y} Z')
    if tag in ('svg','g','title','desc','defs'):return None
    raise ValueError(f'Unsupported SVG element: {tag}')

result={}
for path in sorted(ROOT.glob('*.svg')):
    lines=[]
    for element in ET.parse(path).getroot().iter():
        if 'transform' in element.attrib:raise ValueError('Transform support would be required')
        data=geometry(element)
        if data:
            pen=FlattenPen();parse_path(data,pen);pen._flush();lines.extend(pen.lines)
    rounded=[[[round(x,4),round(y,4)] for x,y in points] for points in lines]
    assert rounded and all(len(points)>1 for points in rounded)
    assert all(-.01<=v<=24.01 for points in rounded for point in points for v in point)
    result[path.stem]=rounded
(ROOT/'polylines.json').write_text(json.dumps(result,separators=(',',':'))+'\n')
print(f'Compiled {len(result)} icons; {sum(len(v) for v in result.values())} native vector contours.')
