import json, struct
p = r"H:\game 0 ]\assets\models\cars\porsche_911_gt3rs.glb"
with open(p, "rb") as f:
    magic, ver, length, jlen, jtype = struct.unpack("<IIIII", f.read(20))
    j = json.loads(f.read(jlen).decode("utf-8"))

print(f"Nodes={len(j.get('nodes', []))} Meshes={len(j.get('meshes', []))} Mats={len(j.get('materials', []))}")
nodes = j.get("nodes", [])
parent_of = {}
for idx, n in enumerate(nodes):
    for c in n.get("children", []):
        parent_of[c] = idx

def get_path(idx):
    parts = []
    cur = idx
    seen = set()
    while cur is not None and cur not in seen:
        seen.add(cur)
        parts.append(nodes[cur].get("name", f"node_{cur}"))
        cur = parent_of.get(cur)
    return "/".join(reversed(parts))

for idx, n in enumerate(nodes):
    if "mesh" in n:
        mi = n["mesh"]
        m = j["meshes"][mi]
        mat_names = [j["materials"][pr["material"]]["name"] for pr in m.get("primitives", []) if "material" in pr]
        print(f"MESH_NODE[{idx}]: path={get_path(idx)} | mesh={m.get('name','')} | mats={mat_names}")
