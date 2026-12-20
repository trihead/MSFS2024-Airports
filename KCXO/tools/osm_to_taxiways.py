#!/usr/bin/env python3
"""
Build the KCXO taxiway network, aprons and GA parking for the MSFS airport XML
from OpenStreetMap data (osm-kcxo.txt in this folder).

Usage:  python osm_to_taxiways.py osm-kcxo.txt [faa-kcxo.txt] > taxiways.xml
Paste the output into PackageSources/scene/KCXO.xml, inside <Airport>, in place of
the taxiway elements and <Aprons> (MSFS writes taxiways first, then runways and aprons;
move <Aprons> after the runways to match).

Input format, one element per line:
  <type> <id> <k=v;k=v;...> <lat,lon> <lat,lon> ...

What it does:
  * Every OSM taxiway way becomes a chain of TaxiwayPoints and TaxiwayPaths.
    Ways that share a node are joined there. Straight runs are thinned so the
    network stays small.
  * Where a taxiway reaches a runway, a HOLD_SHORT point is put on the taxiway
    (75 m from the centreline of 14/32, 60 m for 1/19) and the runway is joined
    with RUNWAY paths so AI traffic can enter and cross it.
  * Each OSM apron becomes an Apron polygon.
  * OSM has no parking spots at KCXO, so GA tie-downs are laid out on a 20 m
    grid inside each apron, clear of hangars and taxiways. These positions are
    approximate.

Map data (c) OpenStreetMap contributors, ODbL 1.0.
"""
import heapq
import math
import re
import sys

LAT0 = 30.3534
M_PER_DEG_LAT = 110_850.0
M_PER_DEG_LON = 111_320.0 * math.cos(math.radians(LAT0))

RUNWAYS = {  # OSM runway way id -> (primary number, hold-short distance in m)
    "52639084": ("14", 75.0),
    "52639085": ("1", 60.0),
}
# OSM ways tagged taxiway that are really service roads: skip them.
SKIP_WAYS = {"346644560", "346644568"}
GRID_ANGLE = 17.0  # degrees true
PARK_R = 9.0       # parking radius in m, also the clearance from hangars and apron edges


def xy(p):
    return ((p[1] + 95.415) * M_PER_DEG_LON, (p[0] - LAT0) * M_PER_DEG_LAT)


def ll(x, y):
    return (y / M_PER_DEG_LAT + LAT0, x / M_PER_DEG_LON - 95.415)


def dist(a, b):
    ax, ay = xy(a)
    bx, by = xy(b)
    return math.hypot(ax - bx, ay - by)


def heading(a, b):
    """True heading in degrees from point a to point b."""
    ax, ay = xy(a)
    bx, by = xy(b)
    return math.degrees(math.atan2(bx - ax, by - ay)) % 360.0


def poly_len(pts):
    return sum(dist(pts[i], pts[i + 1]) for i in range(len(pts) - 1))


def point_seg_dist(p, a, b):
    px, py = xy(p)
    ax, ay = xy(a)
    bx, by = xy(b)
    dx, dy = bx - ax, by - ay
    L2 = dx * dx + dy * dy
    t = 0.0 if L2 == 0 else max(0.0, min(1.0, ((px - ax) * dx + (py - ay) * dy) / L2))
    return math.hypot(px - ax - t * dx, py - ay - t * dy)


def simplify(pts, keep, tol=1.5):
    """Douglas-Peucker, never dropping points in `keep`."""
    if len(pts) <= 2:
        return pts
    idx = [0, len(pts) - 1] + [i for i, p in enumerate(pts) if p in keep]
    idx = sorted(set(idx))
    out = []
    for s, e in zip(idx, idx[1:]):
        out.extend(_dp(pts[s:e + 1], tol)[:-1])
    out.append(pts[-1])
    return out


def _dp(pts, tol):
    if len(pts) <= 2:
        return pts
    a, b = pts[0], pts[-1]
    i, d = max(((i, point_seg_dist(p, a, b)) for i, p in enumerate(pts[1:-1], 1)),
               key=lambda t: t[1])
    if d <= tol:
        return [a, b]
    return _dp(pts[:i + 1], tol)[:-1] + _dp(pts[i:], tol)


def point_at(pts, d):
    """Point at distance d along polyline pts; returns (point, segment index)."""
    for i in range(len(pts) - 1):
        L = dist(pts[i], pts[i + 1])
        if d <= L or i == len(pts) - 2:
            t = 0 if L == 0 else min(1.0, d / L)
            (ax, ay), (bx, by) = xy(pts[i]), xy(pts[i + 1])
            return ll(ax + t * (bx - ax), ay + t * (by - ay)), i
        d -= L


def inside(p, poly):
    x, y = xy(p)
    c = False
    P = [xy(q) for q in poly]
    for i in range(len(P)):
        (x1, y1), (x2, y2) = P[i], P[i - 1]
        if (y1 > y) != (y2 > y) and x < (x2 - x1) * (y - y1) / (y2 - y1) + x1:
            c = not c
    return c


def edge_dist(p, poly):
    return min(point_seg_dist(p, poly[i], poly[i + 1]) for i in range(len(poly) - 1))


def parse(path):
    els = []
    for line in open(path, encoding="utf-8"):
        m = re.match(r"(\w+) (\d+) (.*?;) ([-\d., ]+)$", line.strip())
        if not m:
            continue
        typ, oid, tags, coords = m.groups()
        tagd = dict(kv.split("=", 1) for kv in tags.strip(";").split(";") if "=" in kv)
        pts = [tuple(float(v) for v in s.split(",")) for s in coords.split()]
        els.append((typ, oid, tagd, pts))
    return els


# Taxiway letters, read off the FAA airport diagram (AL-5573): each label's
# position. A label names the nearest OSM taxiway way within 45 m; the short
# fillets and stubs then take the name of the way they join.
LABELS = [
    ("A", 30.36062, -95.42063), ("A", 30.35781, -95.41816), ("A", 30.35446, -95.41555),
    ("A", 30.34991, -95.41297), ("A", 30.34663, -95.40932), ("A", 30.34535, -95.40772),
    ("B", 30.35297, -95.41727), ("B", 30.35399, -95.41426),
    ("C", 30.34942, -95.41696),
    ("D", 30.35529, -95.41707), ("D", 30.35345, -95.41767), ("D", 30.35186, -95.41829),
    ("D", 30.34977, -95.41901), ("D", 30.34692, -95.42019),
    ("F", 30.34864, -95.42219), ("F", 30.34837, -95.41749), ("F", 30.34829, -95.41388),
    ("F", 30.34826, -95.40994),
    ("H", 30.35519, -95.41812),
    ("J", 30.35888, -95.41834), ("J", 30.35965, -95.41560), ("J", 30.35709, -95.42072),
    ("K", 30.35752, -95.41727),
    ("L", 30.35087, -95.41188),
    ("R", 30.35012, -95.41927),
]
PARALLELS = {"A", "D", "F", "J"}


def name_ways(taxi, runways):
    def way_dist(p, pts):
        return min(point_seg_dist(p, a, b) for a, b in zip(pts, pts[1:]))

    long_ways = [(oid, pts) for oid, pts in taxi if poly_len(pts) > 60]
    names = {}
    for nm, la, lo in LABELS:
        oid, pts = min(long_ways, key=lambda w: way_dist((la, lo), w[1]))
        if way_dist((la, lo), pts) < 45:
            names[oid] = nm
    rwy_nodes = {p for pts in runways.values() for p in pts}
    # Unnamed ways take a neighbour's name: a connector's name before a
    # parallel taxiway's. Repeat so chains of short pieces fill in.
    for _ in range(4):
        ends = {}
        for oid, pts in taxi:
            if oid in names:
                for p in pts:
                    if p not in rwy_nodes:
                        ends.setdefault(p, set()).add(names[oid])
        for oid, pts in taxi:
            if oid in names or poly_len(pts) > 250:
                continue
            near = set().union(*(ends.get(p, set()) for p in (pts[0], pts[-1])))
            if near:
                pick = sorted(near - PARALLELS) or sorted(near)
                names[oid] = pick[0]
    return names


def main(path, extra=None):
    els = parse(path)
    runways = {oid: pts for t, oid, tg, pts in els if tg.get("aeroway") == "runway"}
    taxi = [(oid, pts) for t, oid, tg, pts in els
            if tg.get("aeroway") == "taxiway" and oid not in SKIP_WAYS]
    aprons = [pts for t, oid, tg, pts in els if tg.get("aeroway") == "apron"]
    hangars = [pts for t, oid, tg, pts in els if tg.get("aeroway") == "hangar"]
    if extra:
        # Ramps and buildings traced from the FAA airport diagram. Its aprons
        # (already merged with the OSM ones) replace the OSM aprons.
        xels = parse(extra)
        aprons = [pts for t, oid, tg, pts in xels if tg.get("aeroway") == "apron"] or aprons
        hangars += [pts for t, oid, tg, pts in xels if tg.get("building")]
    way_name = name_ways(taxi, runways)

    rwy_of = {}  # runway node -> runway way id
    for rid, pts in runways.items():
        for p in pts:
            rwy_of.setdefault(p, rid)

    use = {}
    for _, pts in taxi:
        for p in pts:
            use[p] = use.get(p, 0) + 1
    junction = {p for p, n in use.items() if n > 1} | set(rwy_of)
    for _, pts in taxi:
        junction.add(pts[0])
        junction.add(pts[-1])

    points = []   # [lat, lon, type]
    pindex = {}

    def pid(p, typ="NORMAL"):
        if p not in pindex:
            pindex[p] = len(points)
            points.append([p[0], p[1], typ])
        elif typ != "NORMAL":
            points[pindex[p]][2] = typ
        return pindex[p]

    def P(i):
        return (points[i][0], points[i][1])

    # 1. Taxiways from OSM.
    edges = []    # [start, end, width]
    rwy_nodes = {rid: set() for rid in runways}
    for oid, pts in taxi:
        pts = simplify(pts, junction)
        touches = any(p in rwy_of for p in pts)
        width = 15.2 if (poly_len(pts) > 250 or touches) else 10.7
        for p in pts:
            if p in rwy_of:
                rwy_nodes[rwy_of[p]].add(p)
        for a, b in zip(pts, pts[1:]):
            # A stretch that runs along a runway centreline is a RUNWAY path, not a taxiway.
            if a in rwy_of and b in rwy_of and rwy_of[a] == rwy_of[b]:
                continue
            if dist(a, b) >= 0.5:
                edges.append([pid(a), pid(b), (width, way_name.get(oid, ""))])

    # Where the two runways cross, join both runways' paths.
    for rid, pts in runways.items():
        for p in pts:
            if any(p in other for oid, other in runways.items() if oid != rid):
                rwy_nodes[rid].add(p)

    # 2. Hold-short points: wherever a taxiway edge crosses the hold-line
    #    distance from a runway centreline, split it and mark the point.
    rwy_line = {rid: (pts[0], pts[-1]) for rid, pts in runways.items()}
    for rid, (ra, rb) in rwy_line.items():
        hold = RUNWAYS[rid][1]
        new_edges = []
        for s, e, wd in edges:
            ds, de = point_seg_dist(P(s), ra, rb), point_seg_dist(P(e), ra, rb)
            if (ds < hold) == (de < hold) or min(ds, de) > hold or max(ds, de) < hold:
                new_edges.append([s, e, wd])
                continue
            # Bisect for the point exactly `hold` metres from the centreline.
            (ax, ay), (bx, by) = xy(P(s)), xy(P(e))
            lo, hi = 0.0, 1.0
            for _ in range(30):
                mid = (lo + hi) / 2
                d = point_seg_dist(ll(ax + mid * (bx - ax), ay + mid * (by - ay)), ra, rb)
                if (d < hold) == (ds < hold):
                    lo = mid
                else:
                    hi = mid
            hp = ll(ax + lo * (bx - ax), ay + lo * (by - ay))
            # If the hold line falls within 3 m of this edge's own end, mark that
            # end instead of splitting; otherwise split this edge only.
            end = next((i for i in (s, e) if dist(hp, P(i)) < 3), None)
            if end is not None:
                points[end][2] = "HOLD_SHORT"
                new_edges.append([s, e, wd])
            else:
                h = len(points)
                points.append([hp[0], hp[1], "HOLD_SHORT"])
                new_edges += [[s, h, wd], [h, e, wd]]
        edges = new_edges

    # 3. Runway paths between the points where taxiways join each runway.
    rwy_paths = []
    for rid, nodes in rwy_nodes.items():
        line = runways[rid]
        order = sorted(nodes, key=lambda p: line.index(p))
        for a, b in zip(order, order[1:]):
            rwy_paths.append((pid(a), pid(b), RUNWAYS[rid][0]))

    # 4. GA parking. OSM has no parking spots at KCXO, so each apron gets
    #    taxilanes along its long side (lined up with the hangar rows) with
    #    tie-down spots on both sides, clear of hangars and the OSM taxiways.
    #    These positions are approximate.
    osm_segs = [(P(s), P(e)) for s, e, wd in edges]
    rot = math.radians(GRID_ANGLE)
    parking = []  # (lat, lon, heading, lane point index)

    def blocked(p, clear):
        return any(inside(p, h) or edge_dist(p, h) < clear for h in hangars)

    def seg_hits_hangar(a, b):
        return any(blocked(ll(*(xa + t / 10 * (xb - xa) for xa, xb in zip(xy(a), xy(b)))), 3)
                   for t in range(11))

    # 4a. Tie-downs beside the OSM taxilanes that run across an apron.
    new_edges = []
    for s, e, wd in edges:
        a, b = P(s), P(e)
        L = dist(a, b)
        mid = ll(*((xa + xb) / 2 for xa, xb in zip(xy(a), xy(b))))
        poly = next((q for q in aprons if inside(mid, q)), None)
        if poly is None or L < 20:
            new_edges.append([s, e, wd])
            continue
        (ax, ay), (bx, by) = xy(a), xy(b)
        nx, ny = (by - ay) / L, -(bx - ax) / L    # unit normal
        chain = [s]
        k = 9.0
        while k < L - 5:
            t = k / L
            fx, fy = ax + t * (bx - ax), ay + t * (by - ay)
            spots = []
            for side in (-1, 1):
                sp = ll(fx + side * 15 * nx, fy + side * 15 * ny)
                if (inside(sp, poly) and edge_dist(sp, poly) > PARK_R and not blocked(sp, PARK_R)
                        and all(point_seg_dist(sp, q1, q2) > 12 for q1, q2 in osm_segs)
                        and all(dist(sp, (q[0], q[1])) >= 2 * PARK_R for q in parking + spots)):
                    spots.append(sp)
            if spots:
                f = pid(ll(fx, fy))
                chain.append(f)
                parking += [(sp[0], sp[1], heading(sp, P(f)), f) for sp in spots]
            k += 18
        chain.append(e)
        new_edges += [[x, y, wd] for x, y in zip(chain, chain[1:])]
    edges = new_edges

    for poly in aprons:
        cx = sum(xy(p)[0] for p in poly[:-1]) / (len(poly) - 1)
        cy = sum(xy(p)[1] for p in poly[:-1]) / (len(poly) - 1)
        corners = [xy(p) for p in poly]
        # Line the lanes up with the apron's own long axis (principal axis of
        # its outline); fall back to the hangar-row angle for squarish aprons.
        sxx = sum((x - cx) ** 2 for x, y in corners)
        syy = sum((y - cy) ** 2 for x, y in corners)
        sxy = sum((x - cx) * (y - cy) for x, y in corners)
        rot = (math.atan2(2 * sxy, syy - sxx) / 2) if abs(sxx - syy) + abs(sxy) > 1e-6 else math.radians(GRID_ANGLE)
        for axis in (0, 1):
            # axis 0: lanes run along GRID_ANGLE; axis 1: across it.
            ang = rot + axis * math.pi / 2
            ux, uy = math.sin(ang), math.cos(ang)      # along the lane
            vx, vy = uy, -ux                           # across the lane
            us = [(x - cx) * ux + (y - cy) * uy for x, y in corners]
            vs = [(x - cx) * vx + (y - cy) * vy for x, y in corners]
            if (max(us) - min(us)) >= (max(vs) - min(vs)):
                break

        def at(u, v):
            return ll(cx + u * ux + v * vx, cy + u * uy + v * vy)

        v = min(vs) + 15
        while v < max(vs) - 10:
            placed = False
            # Longest stretch of this lane that is on the apron and clear.
            run, best, u = [], [], min(us)
            while u <= max(us):
                p = at(u, v)
                ok = (inside(p, poly) and edge_dist(p, poly) > 5 and not blocked(p, 6)
                      and all(point_seg_dist(p, a, b) > 12 for a, b in osm_segs))
                if ok:
                    run.append(u)
                else:
                    best, run = max(best, run, key=len), []
                u += 2
            best = max(best, run, key=len)
            if len(best) * 2 >= 30:
                lane_us = [best[0] + k * 18 for k in range(int((best[-1] - best[0]) / 18) + 1)]
                lane = [at(u, v) for u in lane_us]
                # Join the lane to the network: each end to its nearest taxiway
                # point, or else the closest lane point, if close and clear.
                links = []
                for end in (lane[0], lane[-1]):
                    j = min(range(len(points)), key=lambda i: dist(end, P(i)))
                    if dist(end, P(j)) < 90 and not seg_hits_hangar(end, P(j)):
                        links.append((end, j))
                if not links:
                    d, lp, j = min((dist(lp, P(i)), lp, i) for lp in lane for i in range(len(points)))
                    if d < 130 and not seg_hits_hangar(lp, P(j)):
                        links.append((lp, j))
                spots = []
                for u, lp in zip(lane_us, lane):
                    for side in (-1, 1):
                        sp = at(u, v + side * 15)
                        if (inside(sp, poly) and edge_dist(sp, poly) > PARK_R and not blocked(sp, PARK_R)
                                and all(point_seg_dist(sp, a, b) > 12 for a, b in osm_segs)
                                and all(dist(sp, (q[0], q[1])) >= 2 * PARK_R for q in parking + spots)):
                            spots.append((sp[0], sp[1], heading(sp, lp), lp))
                if links and spots:
                    ids = [pid(p) for p in lane]
                    for a, b in zip(ids, ids[1:]):
                        edges.append([a, b, (10.7, "")])
                    for end, j in links:
                        edges.append([j, pid(end), (10.7, "")])
                    parking += [(la, lo, h, pid(lp)) for la, lo, h, lp in spots]
                    osm_segs += [(P(a), P(b)) for a, b in zip(ids, ids[1:])]
                    placed = True
            # After a lane, leave room for its tie-downs and the next lane's.
            v += 48 if placed else 6

    seen, uniq = set(), []
    for s_, e_, wd in edges:
        k = (min(s_, e_), max(s_, e_))
        if k not in seen and s_ != e_:
            seen.add(k)
            uniq.append([s_, e_, wd])
    edges = uniq

    out = []
    w = out.append
    w(f"    <!-- Taxiway points: {len(points)} -->")
    for i, (la, lo, typ) in enumerate(points):
        w(f'    <TaxiwayPoint index="{i}" type="{typ}" orientation="FORWARD" lat="{la:.7f}" lon="{lo:.7f}"/>')
    w("")
    w(f"    <!-- GA parking: {len(parking)} tie-downs, APPROXIMATE (laid out on the aprons, not surveyed) -->")
    for i, (la, lo, hdg, _) in enumerate(parking):
        w(f'    <TaxiwayParking index="{i}" lat="{la:.7f}" lon="{lo:.7f}" heading="{hdg:.1f}" '
          f'radius="{PARK_R:.1f}" type="RAMP_GA_SMALL" name="PARKING" number="{i + 1}"/>')
    w("")
    names = [""] + sorted({wd[1] for s_, e_, wd in edges if wd[1]})
    for i, nm in enumerate(names):
        w(f'    <TaxiName index="{i}" name="{nm}"/>')
    w("")
    w(f"    <!-- Taxiway paths: {len(edges) + len(rwy_paths) + len(parking)} -->")
    common = ('weightLimit="0" surface="ASPHALT" drawDetail="TRUE" '
              'centerLine="TRUE" leftEdge="NONE" rightEdge="NONE"')
    # No painted edge lines (Payam's preference). Blue edge lights only on
    # lettered taxiways near the runway hold-shorts, as at the real airport:
    # a path is lit when it ends within LIGHT_R metres (along the network) of
    # a hold-short point. Paths on an apron don't draw their own surface.
    LIGHT_R = 30.0
    adj = {}
    for s_, e_, _ in edges + rwy_paths:
        L = dist(P(s_), P(e_))
        adj.setdefault(s_, []).append((e_, L))
        adj.setdefault(e_, []).append((s_, L))
    hold_d = {i: 0.0 for i, p in enumerate(points) if p[2] == "HOLD_SHORT"}
    heap = [(0.0, i) for i in hold_d]
    while heap:
        d0, u = heapq.heappop(heap)
        if d0 > hold_d.get(u, 1e9):
            continue
        for v, L in adj.get(u, []):
            if d0 + L < hold_d.get(v, 1e9):
                hold_d[v] = d0 + L
                heapq.heappush(heap, (d0 + L, v))
    taxi_common = common
    park_common = common + ' drawSurface="FALSE" leftEdgeLighted="FALSE" rightEdgeLighted="FALSE"'

    def on_apron(a, b, n=9):
        hits = sum(any(inside(((a[0] * (n - 1 - k) + b[0] * k) / (n - 1),
                               (a[1] * (n - 1 - k) + b[1] * k) / (n - 1)), q)
                       for q in aprons) for k in range(n))
        return hits / n >= 0.75
    for s, e, num in rwy_paths:
        w(f'    <TaxiwayPath type="RUNWAY" start="{s}" end="{e}" width="30.0" weightLimit="0" '
          f'surface="CONCRETE" drawSurface="FALSE" drawDetail="FALSE" centerLine="FALSE" '
          f'leftEdge="NONE" leftEdgeLighted="FALSE" rightEdge="NONE" '
          f'rightEdgeLighted="FALSE" number="{num}" designator="NONE"/>')
    for s, e, (width, nm) in edges:
        draw = "FALSE" if on_apron(P(s), P(e)) else "TRUE"
        lit = "TRUE" if nm and min(hold_d.get(s, 1e9), hold_d.get(e, 1e9)) < LIGHT_R else "FALSE"
        w(f'    <TaxiwayPath type="TAXI" start="{s}" end="{e}" width="{width:.1f}" {taxi_common} '
          f'drawSurface="{draw}" leftEdgeLighted="{lit}" rightEdgeLighted="{lit}" '
          f'name="{names.index(nm)}"/>')
    for i, (la, lo, hdg, lp) in enumerate(parking):
        w(f'    <TaxiwayPath type="PARKING" start="{lp}" end="{i}" width="10.7" {park_common} name="0"/>')
    w("")
    w("    <!-- Aprons: " + ("FAA airport diagram ramps merged with OpenStreetMap" if extra
                          else "OpenStreetMap outlines") + " -->")
    w("    <Aprons>")
    for poly in aprons:
        w('      <Apron surface="CONCRETE" drawSurface="TRUE" drawDetail="TRUE">')
        for p in poly[:-1]:
            w(f'        <Vertex lat="{p[0]:.7f}" lon="{p[1]:.7f}"/>')
        w("      </Apron>")
    w("    </Aprons>")
    w("")
    print("\n".join(out))
    print(f"points={len(points)} holds={sum(1 for p in points if p[2] == 'HOLD_SHORT')} "
          f"taxi={len(edges)} runway={len(rwy_paths)} parking={len(parking)}", file=sys.stderr)


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2] if len(sys.argv) > 2 else None)
