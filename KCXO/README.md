# KCXO

Conroe-North Houston Regional Airport (KCXO) scenery for Microsoft Flight Simulator 2024.

## Files

- `KCXO.xml`: the MSFS 2024 project file. Open it in Developer Mode with Project Editor > Open project.
- `PackageDefinitions/trihead-airport-kcxo.xml`: package definition (scenery package, BGL asset group).
- `PackageSources/scene/KCXO.xml`: airport definition (BGL source) with runways 14/32 and 1/19, lighting, PAPIs, ILS 14, start positions, frequencies, fuel, aprons, the taxiway network with hold-short points, and 44 GA parking spots. It replaces the stock runways, starts, frequencies, taxiways, aprons and parking. Hold-short positions, taxiway widths and parking spots are approximate; taxiway letters are not set yet.
- `tools/osm_to_taxiways.py` and `tools/osm-kcxo.txt`: the script and OpenStreetMap data (© OpenStreetMap contributors, ODbL) that produced the taxiways, aprons and parking. Run `python osm_to_taxiways.py osm-kcxo.txt` to regenerate that part of the XML.
