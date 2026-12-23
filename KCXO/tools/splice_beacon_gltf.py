# Splices the new beacon mesh (from a one-object glTF export) into an existing exported glTF,
# replacing the mesh of the given lamp nodes, without touching anything else (animations, node order).
#   python splice_beacon_gltf.py <beacon.gltf> <target.gltf> <lens material name> <lamp:light,...> [dz_lamp=-0.4] [lens_mid=0.288]
import json, sys, os, struct

src_path, dst_path, lens_name, pairs = sys.argv[1:5]
dz = float(sys.argv[5]) if len(sys.argv) > 5 else -0.4
lens_mid = float(sys.argv[6]) if len(sys.argv) > 6 else 0.288
pairs = [p.split(":") for p in pairs.split(",")]

S = json.load(open(src_path, encoding="utf-8"))
D = json.load(open(dst_path, encoding="utf-8"))
sbin = open(os.path.join(os.path.dirname(src_path), S["buffers"][0]["uri"]), "rb").read()
dbin_path = os.path.join(os.path.dirname(dst_path), D["buffers"][0]["uri"])
dbin = bytearray(open(dbin_path, "rb").read())

# 1. append source buffer data (4-byte aligned) and remap its bufferViews/accessors
while len(dbin) % 4:
    dbin.append(0)
off = len(dbin)
dbin += sbin
bv_map = {}
for i, bv in enumerate(S["bufferViews"]):
    nb = dict(bv); nb["buffer"] = 0; nb["byteOffset"] = bv.get("byteOffset", 0) + off
    bv_map[i] = len(D["bufferViews"]); D["bufferViews"].append(nb)
acc_map = {}
for i, a in enumerate(S["accessors"]):
    na = dict(a)
    if "bufferView" in na:
        na["bufferView"] = bv_map[na["bufferView"]]
    acc_map[i] = len(D["accessors"]); D["accessors"].append(na)
D["buffers"][0]["byteLength"] = len(dbin)

# 2. materials: lens -> existing target material; others (housing) appended once
dmat = {m["name"]: i for i, m in enumerate(D["materials"])}
mat_map = {}
for i, m in enumerate(S["materials"]):
    if m["name"] == lens_name or m["name"] == "kcxo_beacon_red" or m["name"] == "KCXO_Beacon":
        mat_map[i] = dmat[lens_name]
    elif m["name"] in dmat:
        mat_map[i] = dmat[m["name"]]
    else:
        if any(k in json.dumps(m) for k in ("Texture", "texture")):
            raise SystemExit("housing material has textures - not handled")
        mat_map[i] = len(D["materials"]); D["materials"].append(m)

# 3. new mesh
sm = S["meshes"][0]
prims = []
for p in sm["primitives"]:
    np_ = dict(p)
    np_["attributes"] = {k: acc_map[v] for k, v in p["attributes"].items()}
    if "indices" in p:
        np_["indices"] = acc_map[p["indices"]]
    if "material" in p:
        np_["material"] = mat_map[p["material"]]
    prims.append(np_)
new_mesh = len(D["meshes"])
D["meshes"].append({"name": "kcxo_beacon_lamp", "primitives": prims})

# 4. repoint lamp nodes, move lamp + light
names = {n.get("name"): i for i, n in enumerate(D["nodes"])}
old_meshes = set()
for lamp, light in pairs:
    n = D["nodes"][names[lamp]]
    old_meshes.add(n["mesh"]); n["mesh"] = new_mesh
    t = n.setdefault("translation", [0, 0, 0])
    assert "rotation" not in n and "scale" not in n, lamp
    t[1] += dz
    lt = D["nodes"][names[light]].setdefault("translation", [0, 0, 0])
    lt[0], lt[1], lt[2] = t[0], t[1] + lens_mid, t[2]
    print("node", lamp, [round(v, 3) for v in t], light, [round(v, 3) for v in lt])

# 5. drop the old globe mesh(es) if nothing else uses them (re-index meshes)
used = {n["mesh"] for n in D["nodes"] if "mesh" in n}
for om in sorted(old_meshes, reverse=True):
    if om in used:
        continue
    del D["meshes"][om]
    for n in D["nodes"]:
        if "mesh" in n and n["mesh"] > om:
            n["mesh"] -= 1
    print("removed old mesh", om)

for ext in S.get("extensionsUsed", []):
    if ext not in D.setdefault("extensionsUsed", []):
        D["extensionsUsed"].append(ext)
open(dbin_path, "wb").write(dbin)
open(dst_path, "w", encoding="utf-8").write(json.dumps(D, indent="\t", separators=(",", ":")))
print("OK", dst_path, "meshes", len(D["meshes"]), "bin", len(dbin))
