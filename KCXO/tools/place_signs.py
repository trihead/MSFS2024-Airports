# Adds runway holding, taxiway direction/location and runway exit signs to KCXO.xml, using the taxiway network that is
# already in the file. Only <TaxiwaySign> elements are added; nothing else is moved. Signs follow the layout rules in
# FAA AC 150/5340-18: on the pilot's left, location in the middle, directions ordered left to right.
#   python place_signs.py <KCXO.xml>              add the signs (does nothing if the file already has signs)
#   python place_signs.py <KCXO.xml> --replace    remove the kcxo_sign_* signs and place them again
#   python place_signs.py <KCXO.xml> --list       print the signs without changing the file
import math, re, sys
import xml.etree.ElementTree as ET

SIZE = "SIZE2"
FLIP = False            # set True if every sign shows its back to the pilot
HALF_WIDTH = 2.5        # assumed half width of a sign, metres
CLEAR = 4.0             # pavement edge to the near end of the sign, metres
LAT0, LON0 = 30.35339, -95.41508
MX, MY = 111320 * math.cos(math.radians(LAT0)), 110850

# Taxiway intersections: name, centre (metres from LAT0/LON0), arms as (letter, true bearing leaving the centre)
JUNCTIONS = [
    ("AJ", (-358, 590), [("A", 326), ("A", 146), ("J", 57), ("J", 237)]),
    ("AK", (-247, 425), [("A", 326), ("A", 146), ("K", 55)]),
    ("AD", (-160, 295), [("A", 326), ("A", 146), ("D", 197)]),
    ("DH", (-201, 175), [("D", 17), ("D", 197), ("H", 287)]),
    ("AB", (16, 43), [("A", 326), ("A", 146), ("B", 68), ("B", 248)]),
    ("BD", (-274, -72), [("D", 17), ("D", 197), ("B", 69), ("B", 249)]),
    ("CD", (-328, -243), [("D", 17), ("D", 197), ("C", 143), ("C", 323)]),
    ("DR", (-364, -362), [("D", 17), ("D", 197), ("R", 283)]),
    ("CF", (-105, -550), [("F", 94), ("F", 274), ("C", 323)]),
    ("AL", (258, -309), [("A", 326), ("A", 146), ("L", 56)]),
    ("AF", (447, -585), [("A", 326), ("A", 146), ("F", 60), ("F", 274)]),
]
# D crosses F with a 60 m jog, so each approach has its own centre: (centre, arm)
DF_ARMS = [("D", 17, (-408, -527)), ("D", 187, (-472, -525)), ("F", 94, (-408, -528)), ("F", 274, (-472, -524))]
# Runway exits: letter, bearings leaving the runway
EXITS = {
    "14": [("J", [57, 237]), ("K", [235]), ("B", [248]), ("L", [236]), ("F", [236])],
    "01": [("F", [94, 274]), ("C", [143, 323]), ("B", [68, 248]), ("A", [146, 326])],
}
# Exits at the runway ends: runway, landing heading, letter, bearing
END_EXITS = [("14", 145.6, "A", 234), ("14", 325.6, "A", 240), ("01", 197.1, "D", 288), ("01", 17.1, "J", 325)]


def unit(b):
    return math.sin(math.radians(b)), math.cos(math.radians(b))


def turn(frm, to):
    return (to - frm + 180) % 360 - 180


def seg_dist(p, a, b):
    vx, vy = b[0] - a[0], b[1] - a[1]
    n = vx * vx + vy * vy
    t = max(0, min(1, ((p[0] - a[0]) * vx + (p[1] - a[1]) * vy) / n)) if n else 0
    return math.hypot(p[0] - a[0] - t * vx, p[1] - a[1] - t * vy)


def direction(letter, t):
    if t < 0:
        return f"d[{'/' if t < -115 else '<'}{letter}]"
    return "d[%s%s]" % (letter, "\\" if t > 115 else ">")


class Airport:
    def __init__(self, text):
        self.root = ET.fromstring(text).find("Airport")
        xy = lambda e: ((float(e.get("lon")) - LON0) * MX, (float(e.get("lat")) - LAT0) * MY)
        self.pts = {p.get("index"): xy(p) for p in self.root.iter("TaxiwayPoint")}
        self.names = {t.get("index"): t.get("name") for t in self.root.iter("TaxiName")}
        self.holds = [p.get("index") for p in self.root.iter("TaxiwayPoint") if p.get("type") == "HOLD_SHORT"]
        self.paths, self.runways = [], {}
        for t in self.root.iter("TaxiwayPath"):
            if t.get("type") not in ("RUNWAY", "PARKING"):   # parking paths lie on the aprons
                self.paths.append((t.get("start"), t.get("end"), float(t.get("width")) / 2,
                                   self.names.get(t.get("name"), "")))
        for r in self.root.iter("Runway"):
            c, u, h = xy(r), unit(float(r.get("heading"))), float(r.get("length")) / 2
            self.runways[r.get("number")] = dict(
                heading=float(r.get("heading")), half=float(r.get("width")) / 2, c=c, u=u,
                a=(c[0] - u[0] * h, c[1] - u[1] * h), b=(c[0] + u[0] * h, c[1] + u[1] * h))
        self.aprons = [[xy(v) for v in a.iter("Vertex")] for a in self.root.iter("Apron")]
        self.signs = []

    def edge_distance(self, p):
        """Distance from p to the nearest pavement edge, negative on pavement."""
        d = min(seg_dist(p, self.pts[s], self.pts[e]) - w for s, e, w, _ in self.paths)
        d = min([d] + [seg_dist(p, r["a"], r["b"]) - r["half"] for r in self.runways.values()])
        for poly in self.aprons:
            near = min(seg_dist(p, poly[i - 1], poly[i]) for i in range(len(poly)))
            inside = False
            for i in range(len(poly)):
                (x1, y1), (x2, y2) = poly[i - 1], poly[i]
                if (y1 > p[1]) != (y2 > p[1]) and p[0] < (x2 - x1) * (p[1] - y1) / (y2 - y1) + x1:
                    inside = not inside
            d = min(d, -near if inside else near)
        return d

    def add(self, name, label, base, track, side, along, lateral):
        """Closest clear spot to base: step back along the track, then sideways. side -1 = pilot's left."""
        u, v = unit(track), unit(track + 90 * side)
        best = None
        for s in along:
            for off in range(0, 25):
                o = lateral + off
                p = (base[0] - u[0] * s + v[0] * o, base[1] - u[1] * s + v[1] * o)
                if self.edge_distance(p) < CLEAR + HALF_WIDTH:
                    continue
                if any(math.hypot(p[0] - q["p"][0], p[1] - q["p"][1]) < 9 for q in self.signs):
                    continue
                cost = off * 2 + abs(s - along[0])
                if best is None or cost < best[0]:
                    best = (cost, p)
                break
        if best is None:
            raise SystemExit("no clear spot for " + name)
        self.signs.append(dict(name=name, label=label, p=best[1], track=track % 360))


def layout(ap):
    # 1. runway holding position signs
    done = []
    width = lambda h: max(w for s, e, w, _ in ap.paths if h in (s, e))
    for h in sorted(ap.holds, key=width, reverse=True):
        p = ap.pts[h]
        if any(math.hypot(p[0] - q[0], p[1] - q[1]) < 25 for q in done):
            continue                                    # two branches of B share one sign
        done.append(p)
        num, r = min(ap.runways.items(), key=lambda kv: seg_dist(p, kv[1]["a"], kv[1]["b"]))
        ways = []
        for s, e, w, n in ap.paths:
            if h in (s, e):
                q = ap.pts[e if h == s else s]
                b = math.degrees(math.atan2(q[0] - p[0], q[1] - p[1])) % 360
                u = unit(b)
                ways.append((seg_dist((p[0] + u[0], p[1] + u[1]), r["a"], r["b"]), b, w, n))
        _, track, w, letter = min(ways)
        low, high = str(int(num)), str(int(num) + 18)
        t = (p[0] - r["c"][0]) * r["u"][0] + (p[1] - r["c"][1]) * r["u"][1]
        half = math.dist(r["a"], r["b"]) / 2
        if abs(t) > half - 60:
            rwy = low if t < 0 else high
        else:                                           # the number on the left is the threshold to the left
            rwy = f"{low}-{high}" if abs(turn(track - 90, r["heading"] + 180)) < 90 else f"{high}-{low}"
        ap.add(f"hold_{letter}_{rwy}", f"l[{letter}]m[{rwy}]", p, track, -1, [0, 1, -1, 2, -2, 3, -3, 4, -4, -5, -6, -7, -8],
               w + CLEAR + HALF_WIDTH)
    # 2. direction signs before each taxiway intersection
    def approach(name, centre, letter, bearing, arms):
        track = bearing + 180
        turns = sorted((turn(track, b), n) for n, b in arms if (n, b) != (letter, bearing))
        turns = [(t, n) for t, n in turns if not (n == letter and abs(t) < 40)]     # straight on needs no arrow
        left = "".join(direction(n, t) for t, n in turns if t < 0)
        right = "".join(direction(n, t) for t, n in turns if t >= 0)
        ap.add(f"dir_{name}_{letter}{round(track) % 360:03d}", f"{left}l[{letter}]{right}", centre, track, -1,
               list(range(38, 64)) + list(range(37, 24, -1)), 7.6 + CLEAR + HALF_WIDTH)
    for name, centre, arms in JUNCTIONS:
        for letter, bearing in arms:
            if (name, letter, bearing) == ("BD", "B", 249):
                continue                                # all ramp there, no grass for a sign
            approach(name, centre, letter, bearing, arms)
    for letter, bearing, centre in DF_ARMS:
        approach("DF", centre, letter, bearing, [(n, b) for n, b, _ in DF_ARMS])
    # 3. runway exit signs, on the exit side of the runway, before the exit in both landing directions
    def exit_sign(num, r, landing, letter, b, centre):
        t = turn(landing, b)
        ap.add(f"exit_{num}_{letter}{b:03d}_{round(landing):03d}", direction(letter, t), centre, landing,
               1 if t > 0 else -1, list(range(60, 110)), r["half"] + 6 + CLEAR)
    for num, exits in EXITS.items():
        r = ap.runways[num]
        for letter, bearings in exits:
            ends = [ap.pts[i] for s, e, _, n in ap.paths if n == letter for i in (s, e)
                    if seg_dist(ap.pts[i], r["a"], r["b"]) < 3]
            centre = (sum(p[0] for p in ends) / len(ends), sum(p[1] for p in ends) / len(ends))
            for b in bearings:
                for landing in (r["heading"], r["heading"] + 180):
                    exit_sign(num, r, landing % 360, letter, b, centre)
    for num, landing, letter, b in END_EXITS:
        r = ap.runways[num]
        exit_sign(num, r, landing, letter, b, r["b"] if abs(turn(landing, r["heading"])) < 90 else r["a"])
    return ap.signs


def main():
    path, opts = sys.argv[1], sys.argv[2:]
    raw = open(path, "rb").read()
    text = raw.decode("utf-8-sig")
    if "--replace" in opts:
        text = re.sub(r'[ \t]*<TaxiwaySign [^>]*displayName="kcxo_sign_[^>]*/>\r?\n', "", text)
    elif "--list" not in opts and "<TaxiwaySign " in text:
        raise SystemExit("signs already placed, file left alone")
    signs = layout(Airport(text))
    if "--list" in opts:
        for s in signs:
            print(f"{s['name']:24} {s['label']:22} {s['p'][0]:7.0f} {s['p'][1]:7.0f}  read heading {s['track']:3.0f}")
        return
    nl = "\r\n" if "\r\n" in text else "\n"
    idx = max(int(m) for m in re.findall(r'groupIndex="(\d+)"', text)) + 1
    lines = []
    for i, s in enumerate(signs):
        # SDK: the text faces 90 degrees clockwise from the sign heading, and it has to face the arriving pilot
        heading = (s["track"] + 90 + (180 if FLIP else 0)) % 360
        lines.append(f'\t\t<TaxiwaySign displayName="kcxo_sign_{s["name"]}" parentGroupID="1" groupIndex="{idx + i}" '
                     f'lat="{LAT0 + s["p"][1] / MY:.14f}" lon="{LON0 + s["p"][0] / MX:.14f}" heading="{heading:.6f}" '
                     f'label="{s["label"].replace("<", "&lt;").replace(">", "&gt;")}" '
                     f'justification="LEFT" size="{SIZE}"/>')
    at = re.search(r"^[ \t]*<Aprons>", text, re.M).start()
    text = text[:at] + nl.join(lines) + nl + text[at:]
    text = text.replace('deleteAllTaxiwaySigns="FALSE"', 'deleteAllTaxiwaySigns="TRUE"')    # no stock duplicates
    bom = b"\xef\xbb\xbf" if raw.startswith(b"\xef\xbb\xbf") else b""
    open(path, "wb").write(bom + text.encode("utf-8"))
    print("placed", len(signs), "signs")


if __name__ == "__main__":
    main()
