# KCXO

Conroe-North Houston Regional Airport (KCXO) scenery for Microsoft Flight Simulator 2024.

## Files

- `KCXO.xml`: the MSFS 2024 project file. Open it in Developer Mode with Project Editor > Open project.
- `PackageDefinitions/trihead-airport-kcxo.xml`: package definition (scenery package, BGL asset group).
- `PackageSources/scene/KCXO.xml`: airport definition (BGL source) with runways 14/32 and 1/19, lighting, PAPIs, ILS 14, start positions, frequencies, fuel, aprons, the taxiway network with taxiway letters and hold-short points, the ramps from the FAA airport diagram, and 114 GA parking spots. It replaces the stock runways, starts, frequencies, taxiways, aprons and parking. Hold-short positions, taxiway widths and parking spots are approximate.
- `tools/osm_to_taxiways.py`, `tools/osm-kcxo.txt` and `tools/faa-kcxo.txt`: the script, the OpenStreetMap data (© OpenStreetMap contributors, ODbL) and the ramps and buildings traced from the FAA airport diagram that produced the taxiways, aprons and parking. Run `python osm_to_taxiways.py osm-kcxo.txt faa-kcxo.txt` to regenerate that part of the XML.
- `tools/place_signs.py`: adds the runway holding, taxiway direction/location and runway exit signs to the airport XML from its taxiway network. Signs moved by hand are kept unless it is run with `--replace`.
