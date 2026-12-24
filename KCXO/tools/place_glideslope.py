# Adds the runway 14 glide slope station to KCXO.xml, right after the last top-level SceneryObject. Changes nothing
# else, and does nothing if the station is already there (so a position set by hand in the Scenery Editor is kept).
# The <GlideSlope> signal in the ILS data is separate and stays as it is.
#   python place_glideslope.py <KCXO.xml>
import re, sys

GUID = "{A42C03F0-CA88-4187-B8C3-46C86E9B7B25}"
LAT, LON, HEADING = 30.361178, -95.417669, 145.6    # shelter centre and runway direction, Google satellite

path = sys.argv[1]
raw = open(path, "rb").read()
text = raw.decode("utf-8-sig")
if GUID in text.upper():
    raise SystemExit("glide slope station already placed, file left alone")
nl = "\r\n" if "\r\n" in text else "\n"
idx = max(int(m) for m in re.findall(r'<SceneryObject [^>]*?groupIndex="(\d+)"', text)) + 1
block = nl.join([
    f'\t<SceneryObject displayName="kcxo_glideslope_14" groupIndex="{idx}" lat="{LAT:.14f}" lon="{LON:.14f}" '
    f'alt="0.00000000000000" pitch="0.000000" bank="0.000000" heading="{HEADING:.6f}" imageComplexity="VERY_SPARSE" '
    'altitudeIsAgl="TRUE" snapToGround="TRUE" snapToNormal="FALSE">',
    f'\t\t<LibraryObject name="{GUID}" scale="1.000000"/>',
    '\t</SceneryObject>', ''])
# last top-level object (one tab): the tower model sits deeper, inside <Tower>, and must not be used
end = [m.end() for m in re.finditer(r"^\t</SceneryObject>\r?\n", text, re.M)][-1]
bom = b"\xef\xbb\xbf" if raw.startswith(b"\xef\xbb\xbf") else b""
open(path, "wb").write(bom + (text[:end] + block + text[end:]).encode("utf-8"))
print("placed with groupIndex", idx)
