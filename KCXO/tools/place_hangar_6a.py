# Swaps the kcxo_hangar_04 placeholder in KCXO.xml for the Hangar 6-A model. Changes nothing else, and does nothing
# if Hangar 6-A is already there (so a position set by hand in the Scenery Editor is kept).
#   python place_hangar_6a.py <KCXO.xml>
import re, sys
import xml.dom.minidom

GUID = "{6D1E4B7A-3C52-4F0E-9A64-B1C06A10030A}"
OLD_GUID = "{77F3BDE5-C7A3-4831-9593-FD31AA754265}"
OLD_LAT, OLD_LON = 30.3568554, -95.42179075
LAT, LON, HEADING = 30.356862, -95.421801, 127.77    # main roof centre and door side bearing, Google satellite + OSM

path = sys.argv[1]
raw = open(path, "rb").read()
text = raw.decode("utf-8-sig")
if GUID in text.upper():
    raise SystemExit("Hangar 6-A already placed, file left alone")
blocks = [m for m in re.finditer(r"[ \t]*<SceneryObject [^>]*>.*?</SceneryObject>[ \t]*", text, re.S)
          if OLD_GUID in m.group(0).upper()]
if len(blocks) != 1:
    raise SystemExit(f"expected one kcxo_hangar_04 placeholder, found {len(blocks)}: file left alone")
old = blocks[0].group(0)
lat, lon = (float(re.search(rf'\b{k}="([^"]+)"', old).group(1)) for k in ("lat", "lon"))
if abs(lat - OLD_LAT) > 2e-6 or abs(lon - OLD_LON) > 2e-6:
    raise SystemExit(f"the placeholder was moved by hand to {lat}, {lon}: file left alone")
new = old.replace("kcxo_hangar_04", "kcxo_hangar_6a")
new = re.sub(re.escape(OLD_GUID), GUID, new, flags=re.I)
for key, val in (("lat", f"{LAT:.14f}"), ("lon", f"{LON:.14f}"), ("heading", f"{HEADING:.6f}")):
    new, n = re.subn(rf'\b{key}="[^"]*"', f'{key}="{val}"', new, count=1)
    assert n == 1, key
text = text[:blocks[0].start()] + new + text[blocks[0].end():]
out = text.encode("utf-8")
xml.dom.minidom.parseString(out)                     # still well-formed
open(path, "wb").write((b"\xef\xbb\xbf" if raw.startswith(b"\xef\xbb\xbf") else b"") + out)
print("placeholder kcxo_hangar_04 replaced")
