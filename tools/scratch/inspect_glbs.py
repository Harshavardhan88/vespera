import struct, json, hashlib, glob, os
paths = sorted(glob.glob(r"H:\game 0 ]\assets\models\cars\*.glb") + glob.glob(r"H:\game 0 ]\assets\tracks\**\*.glb", recursive=True))
for p in paths:
    data = open(p, "rb").read()
    h = hashlib.sha256(data).hexdigest()
    _, _, _ = struct.unpack("<III", data[:12])
    jlen, _ = struct.unpack("<II", data[12:20])
    g = json.loads(data[20:20+jlen].decode("utf-8", errors="replace"))
    mats = [m.get("name","") for m in g.get("materials",[])]
    nodes = [n.get("name","") for n in g.get("nodes",[]) if n.get("name")]
    imgs = [im.get("name","") or im.get("uri","") for im in g.get("images",[])]
    print(f"=== GLB: {os.path.basename(p)} | MB={len(data)/(1024*1024):.2f} | SHA256={h} ===")
    print("  asset:", json.dumps(g.get("asset",{})))
    print(f"  mats ({len(mats)}):", mats)
    print(f"  imgs ({len(imgs)}):", imgs[:20])
    print(f"  nodes ({len(nodes)}):", nodes[:30])
