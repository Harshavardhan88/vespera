"""
Project Vespera — Phase 4.5 Real CC0 3D Photogrammetry Downloader (Game-Ready Nanite PolyHaven glTF 2K).
Uses streaming downloads with retries and picks real-time game-ready scanned evergreens (fir_sapling_medium,
pine_sapling_medium, tree_small_02, island_tree_01) instead of 480MB raw VFX dumps!
"""
import json
import os
import shutil
import urllib.request

OUT_ROOT = r"V:\VesperaStudio\Project\VesperaUE5\RawAssets\Photogrammetry"
os.makedirs(OUT_ROOT, exist_ok=True)
HEADERS = {"User-Agent": "ProjectVespera/1.0 (UE5 Nanite Photogrammetry Pipeline)"}

# Clean out any partial giant fir_tree_01 / pine_tree_01 folders if incomplete
for huge in ("fir_tree_01", "pine_tree_01"):
    hp = os.path.join(OUT_ROOT, huge)
    if os.path.isdir(hp):
        shutil.rmtree(hp, ignore_errors=True)

MODELS = [
    "fir_sapling_medium",
    "pine_sapling_medium",
    "tree_small_02",
    "island_tree_01",
    "shrub_02",
    "fern_02",
    "grass_medium_01",
    "grass_medium_02",
    "boulder_01",
    "rock_moss_set_01",
    "coastal_cliff_01",
    "concrete_road_barrier",
    "old_tyre",
    "modular_chainlink_fence",
]


def dl(url, dest, expected_size=None):
    os.makedirs(os.path.dirname(dest), exist_ok=True)
    if os.path.exists(dest) and os.path.getsize(dest) > 256:
        if expected_size is None or os.path.getsize(dest) == expected_size:
            return dest
    tmp = dest + ".part"
    for attempt in range(3):
        try:
            req = urllib.request.Request(url, headers=HEADERS)
            with urllib.request.urlopen(req, timeout=120) as r, open(tmp, "wb") as f:
                while True:
                    chunk = r.read(1024 * 256)
                    if not chunk:
                        break
                    f.write(chunk)
            os.replace(tmp, dest)
            return dest
        except Exception as e:
            if attempt == 2:
                raise
            print(f"  [RETRY {attempt+1}] {os.path.basename(dest)}: {e}")


def fetch_model(aid):
    model_dir = os.path.join(OUT_ROOT, aid)
    os.makedirs(model_dir, exist_ok=True)
    req = urllib.request.Request(f"https://api.polyhaven.com/files/{aid}", headers=HEADERS)
    with urllib.request.urlopen(req, timeout=25) as r:
        data = json.loads(r.read().decode("utf-8"))

    gltf_root = data.get("gltf", {})
    res_key = "2k" if "2k" in gltf_root else ("1k" if "1k" in gltf_root else list(gltf_root.keys())[0])
    inner = gltf_root[res_key]["gltf"]
    includes = inner.get("include", {})

    total_mb = (inner.get("size", 0) + sum(v.get("size", 0) for v in includes.values())) / (1024 * 1024)
    if total_mb > 90.0:
        print(f"  [SKIP HUGE] {aid} is {total_mb:.1f} MB — skipping raw VFX dump")
        return None

    gltf_url = inner["url"]
    gltf_fname = os.path.basename(gltf_url)
    gltf_path = os.path.join(model_dir, gltf_fname)
    dl(gltf_url, gltf_path, inner.get("size"))

    count = 1
    for rel_path, info in includes.items():
        if "url" in info:
            dest = os.path.join(model_dir, rel_path.replace("/", os.sep))
            dl(info["url"], dest, info.get("size"))
            count += 1

    for alpha_key in ("Alpha", "twig_alpha", "leaf_alpha", "alpha"):
        anode = data.get(alpha_key, {}).get(res_key, {})
        fmt = anode.get("png") or anode.get("jpg")
        if fmt and "url" in fmt:
            dest = os.path.join(model_dir, "textures", os.path.basename(fmt["url"]))
            dl(fmt["url"], dest, fmt.get("size"))
            count += 1

    print(f"  [PHOTOGRAMMETRY OK] {aid} ({res_key}, {total_mb:.1f} MB, {count} files) -> {gltf_fname}")
    return gltf_path


def main():
    print("=== [VESPERA PHASE 4.5] FETCHING GAME-READY 3D PHOTOGRAMMETRY SCANS ===")
    manifest = {}
    for aid in MODELS:
        p = fetch_model(aid)
        if p:
            manifest[aid] = p
    mpath = os.path.join(OUT_ROOT, "photogrammetry_manifest.json")
    with open(mpath, "w", encoding="utf-8") as f:
        json.dump(manifest, f, indent=2)
    print(f"[VESPERA PHASE 4.5] ALL {len(manifest)} 3D PHOTOGRAMMETRY SCANS READY -> {mpath}")


if __name__ == "__main__":
    main()
