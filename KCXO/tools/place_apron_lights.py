"""Place apron floodlight poles around the KCXO apron edges.

Reads the aprons, runways, taxi paths and parking spots from the scene XML,
walks each apron outline and puts a pole every SPACING metres, OFFSET metres
outside the edge, facing into the apron. Spots too close to a runway, a taxi
path centre line or a hangar are skipped.

Usage: python place_apron_lights.py KCXO.xml out.json [preview.png]
"""
import json
import math
import sys
import xml.etree.ElementTree as ET

LAT0, LON0 = 30.3540, -95.4190
KX = 111320 * math.cos(math.radians(LAT0))
KY = 110574
SPACING = 70.0     # metres between poles along an edge
OFFSET = 4.0       # metres outside the apron edge
MIN_GAP = 45.0     # minimum distance between any two poles
RUNWAY_CLEAR = 160.0   # from runway centre line (half width included)
RUNWAY_EXT = 400.0     # also keep clear this far past each runway end (approach)
TAXI_CLEAR = 22.0      # from taxi path centre lines
HANGAR_CLEAR = 8.0     # from hangar walls


def xy(lat, lon):
    return ((lon - LON0) * KX, (lat - LAT0) * KY)


def latlon(x, y):
    return (LAT0 + y / KY, LON0 + x / KX)


def seg_dist(p, a, b):
    ax, ay = a
    bx, by = b
    dx, dy = bx - ax, by - ay
    L2 = dx * dx + dy * dy
    t = 0 if L2 == 0 else max(0, min(1, ((p[0] - ax) * dx + (p[1] - ay) * dy) / L2))
    return math.hypot(p[0] - ax - t * dx, p[1] - ay - t * dy)


def point_in_poly(p, poly):
    x, y = p
    inside = False
    for i in range(len(poly)):
        x1, y1 = poly[i]
        x2, y2 = poly[(i + 1) % len(poly)]
        if (y1 > y) != (y2 > y) and x < (x2 - x1) * (y - y1) / (y2 - y1) + x1:
            inside = not inside
    return inside


def main(xml_path, out_path, png_path=None):
    root = ET.parse(xml_path).getroot()
    airport = root.find('Airport')
    aprons = [[xy(float(v.get('lat')), float(v.get('lon'))) for v in a.findall('Vertex')]
              for a in airport.findall('Aprons/Apron') + airport.findall('Apron')]
    runways = []
    for r in airport.findall('Runway'):
        c = xy(float(r.get('lat')), float(r.get('lon')))
        h = math.radians(float(r.get('heading')))
        half = float(r.get('length')) / 2 + RUNWAY_EXT
        d = (math.sin(h) * half, math.cos(h) * half)
        runways.append(((c[0] - d[0], c[1] - d[1]), (c[0] + d[0], c[1] + d[1])))
    pts = {int(p.get('index')): xy(float(p.get('lat')), float(p.get('lon')))
           for p in airport.findall('TaxiwayPoint')}
    taxi = [(pts[int(p.get('start'))], pts[int(p.get('end'))])
            for p in airport.findall('TaxiwayPath')
            if p.get('type') != 'PARKING' and int(p.get('start')) in pts and int(p.get('end')) in pts]
    hangars = json.load(open(__file__.rsplit('/', 1)[0] + '/kcxo_hangars.json'))

    def near_hangar(p):
        for h in hangars:
            c = xy(h['lat'], h['lon'])
            a = math.radians(h['heading'])
            dx, dy = p[0] - c[0], p[1] - c[1]
            u = dx * math.cos(a) - dy * math.sin(a)     # along local +X (width)
            v = dx * math.sin(a) + dy * math.cos(a)     # along local +Y (length)
            if abs(u) < h['width'] / 2 + HANGAR_CLEAR and abs(v) < h['length'] / 2 + HANGAR_CLEAR:
                return True
        return False

    poles = []
    for poly in aprons:
        if len(poly) < 3:
            continue
        area = sum(poly[i][0] * poly[(i + 1) % len(poly)][1] - poly[(i + 1) % len(poly)][0] * poly[i][1]
                   for i in range(len(poly))) / 2
        ccw = area > 0
        perim = []
        for i in range(len(poly)):
            a, b = poly[i], poly[(i + 1) % len(poly)]
            L = math.dist(a, b)
            if L < 1:
                continue
            tx, ty = (b[0] - a[0]) / L, (b[1] - a[1]) / L
            nx, ny = (ty, -tx) if ccw else (-ty, tx)   # outward normal
            perim.append((a, b, L, (tx, ty), (nx, ny)))
        total = sum(s[2] for s in perim)
        n = max(1, round(total / SPACING))
        step = total / n
        s_acc, k = 0.0, 0
        for a, b, L, t, nrm in perim:
            while k * step < s_acc + L and k < n:
                d = k * step - s_acc
                p = (a[0] + t[0] * d + nrm[0] * OFFSET, a[1] + t[1] * d + nrm[1] * OFFSET)
                k += 1
                if any(point_in_poly(p, q) for q in aprons):
                    continue
                if any(seg_dist(p, *r) < RUNWAY_CLEAR for r in runways):
                    continue
                if any(seg_dist(p, *s) < TAXI_CLEAR for s in taxi):
                    continue
                if near_hangar(p):
                    continue
                if any(math.dist(p, q['xy']) < MIN_GAP for q in poles):
                    continue
                heading = math.degrees(math.atan2(-nrm[0], -nrm[1])) % 360   # face into the apron
                lat, lon = latlon(*p)
                poles.append({'xy': p, 'lat': lat, 'lon': lon, 'heading': round(heading, 2)})
            s_acc += L
    json.dump([{k: v for k, v in q.items() if k != 'xy'} for q in poles], open(out_path, 'w'), indent=1)
    print(len(poles), 'poles')

    if png_path:
        import matplotlib
        matplotlib.use('Agg')
        import matplotlib.pyplot as plt
        fig, ax = plt.subplots(figsize=(12, 12))
        for poly in aprons:
            xs, ys = zip(*(poly + poly[:1]))
            ax.fill(xs, ys, color='#bbb')
        for a, b in taxi:
            ax.plot([a[0], b[0]], [a[1], b[1]], color='#d9a400', lw=0.8)
        for a, b in runways:
            ax.plot([a[0], b[0]], [a[1], b[1]], color='k', lw=4)
        for h in hangars:
            c = xy(h['lat'], h['lon'])
            ax.plot(*c, 's', color='#3b6fb6', ms=6)
        for i, q in enumerate(poles):
            ax.plot(*q['xy'], 'o', color='#e8590c', ms=5)
            ax.annotate(str(i + 1), q['xy'], fontsize=6)
        ax.set_aspect('equal')
        ax.set_title('KCXO apron light poles (orange)')
        fig.savefig(png_path, dpi=110, bbox_inches='tight')


if __name__ == '__main__':
    main(*sys.argv[1:])
