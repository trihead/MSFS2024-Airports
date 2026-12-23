# Adds the airport office to KCXO.xml, right after the last top-level SceneryObject. Changes nothing else, and does
# nothing if the office is already there (so a position set by hand in the Scenery Editor is kept).
#   python place_airport_office.py <KCXO.xml>
import re, sys

GUID = "{2AF8932C-9102-4A2A-8C80-BC5895019AA8}"
LAT, LON, HEADING = 30.353341, -95.418487, -72.6     # roof centre and front bearing, Google satellite + OSM

path = sys.argv[1]
raw = open(path, "rb").read()
text = raw.decode("utf-8-sig")
if GUID in text.upper():
    raise SystemExit("office already placed, file left alone")
nl = "\r\n" if "\r\n" in text else "\n"
idx = max(int(m) for m in re.findall(r'<SceneryObject [^>]*?groupIndex="(\d+)"', text)) + 1
block = nl.join([
    f'\t<SceneryObject displayName="kcxo_airport_office" groupIndex="{idx}" lat="{LAT:.14f}" lon="{LON:.14f}" '
    f'alt="0.00000000000000" pitch="0.000000" bank="0.000000" heading="{HEADING:.6f}" imageComplexity="VERY_SPARSE" '
    'altitudeIsAgl="TRUE" snapToGround="TRUE" snapToNormal="FALSE">',
    f'\t\t<LibraryObject name="{GUID}" scale="1.000000"/>',
    '\t</SceneryObject>', ''])
# last top-level object (one tab): the tower model sits deeper, inside <Tower>, and must not be used
end = [m.end() for m in re.finditer(r"^\t</SceneryObject>\r?\n", text, re.M)][-1]
bom = b"\xef\xbb\xbf" if raw.startswith(b"\xef\xbb\xbf") else b""
open(path, "wb").write(bom + (text[:end] + block + text[end:]).encode("utf-8"))
print("placed with groupIndex", idx)
