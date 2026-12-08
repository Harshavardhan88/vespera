import struct, json, hashlib, os, glob

def read_glb_json(p):
    with open(p, "rb") as f:
        _, _, _ = struct.unpack("<III", f.read(12))
        jlen, _ = struct.unpack("<II", f.read(8))
        return json.loads(f.read(jlen).decode("utf-8", errors="replace"))

p_porsche = r"H:\game 0 ]\assets\models\cars\porsche_911_gt3rs.glb"
g = read_glb_json(p_porsche)
print("=== PORSCHE 992 GT3 RS GLB STRUCTURE ===")
print("Nodes count:", len(g.get("nodes", [])), "Meshes count:", len(g.get("meshes", [])), "Materials count:", len(g.get("materials", [])))
for idx, n in enumerate(g.get("nodes", [])):
    nm = n.get("name", "")
    if any(k in nm.lower() for k in ("wheel", "tire", "tyre", "rim", "brake", "caliper", "disc", "steer", "cockpit", "int", "wing", "drs", "mirror", "gauge", "chrome")):
        print(f"  Node[{idx}]: {nm} (mesh={n.get('mesh')}, children={n.get('children')})")

p_rise = r"H:\game 0 ]\assets\tracks\rise_motordrome\rise_motordrome.glb"
if os.path.exists(p_rise):
    gr = read_glb_json(p_rise)
    print("=== RISE MOTORDROME GLB ===", gr.get("asset", {}))

# Check if 190E ogg files exist inside FMOD Studio examples!
for root_dir in [r"V:\VesperaStudio\FMOD", r"V:\VesperaStudio\FMODProjects", r"V:\VesperaStudio\EngineSim"]:
    matches = glob.glob(os.path.join(root_dir, "**", "*190E*"), recursive=True)
    if matches:
        print(f"190E matches in {root_dir}: {len(matches)} -> sample: {matches[:4]}")

# Check all LICENSE / TXT files in FMOD, EngineSim, KinetiForge
for root_dir in [r"V:\VesperaStudio\FMOD", r"V:\VesperaStudio\EngineSim", r"V:\VesperaStudio\Project\VesperaUE5\Plugins"]:
    lics = []
    for pat in ("*LICENSE*", "*COPYRIGHT*", "*CREDITS*", "*ATTRIBUTION*", "*EULA*"):
        lics.extend(glob.glob(os.path.join(root_dir, "**", pat), recursive=True))
    print(f"Legal files in {root_dir}: {lics[:12]}")

# Check Project Binaries
for b in glob.glob(r"V:\VesperaStudio\Project\VesperaUE5\Binaries\Win64\*"):
    print(f"ProjBin: {os.path.basename(b)} ({os.path.getsize(b)/(1024*1024):.2f} MB)")
