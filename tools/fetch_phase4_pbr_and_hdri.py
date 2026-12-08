"""
Project Vespera — Phase 4.1 CC0 PBR Texture & 4K HDRI Sky Downloader (PolyHaven Official API).
Downloads strictly into V:/VesperaStudio/Project/VesperaUE5/RawAssets/PBR_Phase4/ (ZERO C: usage).
Every asset is CC0 public domain from polyhaven.com.
"""
import json
import os
import urllib.request

OUT_ROOT = r"V:\VesperaStudio\Project\VesperaUE5\RawAssets\PBR_Phase4"
HDRI_DIR = os.path.join(OUT_ROOT, "HDRI")
TEX_DIR = os.path.join(OUT_ROOT, "Textures")
os.makedirs(HDRI_DIR, exist_ok=True)
os.makedirs(TEX_DIR, exist_ok=True)

HEADERS = {"User-Agent": "ProjectVespera/1.0 (UE5 Motorsport Simulator Asset Pipeline)"}


def api_json(url):
    req = urllib.request.Request(url, headers=HEADERS)
    with urllib.request.urlopen(req, timeout=25) as r:
        return json.loads(r.read().decode("utf-8"))


def download_file(url, dest_path):
    if os.path.exists(dest_path) and os.path.getsize(dest_path) > 4096:
        print(f"  [CACHED] {os.path.basename(dest_path)} ({os.path.getsize(dest_path)//1024} KB)")
        return True
    req = urllib.request.Request(url, headers=HEADERS)
    with urllib.request.urlopen(req, timeout=60) as r:
        data = r.read()
    with open(dest_path, "wb") as f:
        f.write(data)
    print(f"  [DL OK] {os.path.basename(dest_path)} ({len(data)//1024} KB)")
    return True


def fetch_hdri(slot_name, candidate_ids, res="4k"):
    for aid in candidate_ids:
        try:
            files = api_json(f"https://api.polyhaven.com/files/{aid}")
            hdri_node = files.get("hdri", {}).get(res, {})
            # Prefer .hdr (UE5 native Radiance HDR TextureCube / SkyDome import!)
            fmt_node = hdri_node.get("hdr") or hdri_node.get("exr")
            if fmt_node and "url" in fmt_node:
                ext = ".hdr" if "hdr" in hdri_node else ".exr"
                dest = os.path.join(HDRI_DIR, f"HDRI_{slot_name}_{aid}{ext}")
                download_file(fmt_node["url"], dest)
                return dest, aid
        except Exception as e:
            print(f"  [WARN] HDRI candidate {aid} failed: {e}")
    raise RuntimeError(f"Could not download any HDRI for {slot_name}")


def fetch_pbr_pack(pack_name, candidate_ids, res="2k"):
    pack_dir = os.path.join(TEX_DIR, pack_name)
    os.makedirs(pack_dir, exist_ok=True)
    for aid in candidate_ids:
        try:
            files = api_json(f"https://api.polyhaven.com/files/{aid}")
            got_any = False
            result = {"id": aid, "files": {}}
            for map_key, out_suffix in (
                ("Diffuse", "diff"),
                ("Rough", "rough"),
                ("nor_gl", "nor"),
                ("Metal", "metal"),
            ):
                node = files.get(map_key, {}).get(res, {})
                # Prefer png or jpg (fast, clean UE5 import)
                fmt = node.get("jpg") or node.get("png")
                if fmt and "url" in fmt:
                    ext = ".jpg" if "jpg" in node else ".png"
                    dest = os.path.join(pack_dir, f"{pack_name}_{out_suffix}{ext}")
                    download_file(fmt["url"], dest)
                    result["files"][out_suffix] = dest
                    got_any = True
            if got_any and "diff" in result["files"]:
                print(f"[PBR PACK OK] {pack_name} <- PolyHaven '{aid}' ({list(result['files'].keys())})")
                return result
        except Exception as e:
            print(f"  [WARN] PBR candidate {aid} failed: {e}")
    raise RuntimeError(f"Could not download PBR pack {pack_name}")


def main():
    print("=== [VESPERA PHASE 4.1] DOWNLOADING CC0 4K HDRI SKIES & 2K PBR TEXTURES ===")
    manifest = {"hdris": {}, "pbr": {}}

    # 1. Three Real European Racing Sky HDRIs (Day, Golden Sunset, Night)
    hdri_targets = {
        "Day":    ["kloofendal_48d_partly_cloudy_puresky", "qwantani_puresky", "syferfontein_1d_clear_puresky"],
        "Sunset": ["kloppenheim_02_puresky", "qwantani_sunset_puresky", "kloofendal_43d_clear_puresky"],
        "Night":  ["dikhololo_night", "kloppenheim_02", "satara_night"],
    }
    for slot, cands in hdri_targets.items():
        path, aid = fetch_hdri(slot, cands, res="4k")
        manifest["hdris"][slot] = {"id": aid, "path": path}

    # 2. Five Real Scanned 2K PBR Packs covering EVERY circuit & motorsport surface!
    pbr_targets = {
        "ValleyGrass":   ["coast_land_rocks_01", "forrest_ground_01", "aerial_grass_rock", "brown_mud_leaves_01"],
        "AlpineCliff":   ["rock_face_03", "cliff_side", "rock_boulder_dry", "aerial_rocks_04"],
        "GravelTrap":    ["gravel_embedded_concrete", "gravel_stones", "river_small_rocks", "gravel_road"],
        "BrushedArmco":  ["metal_plate", "corrugated_iron", "rusty_metal_02", "factory_wall"],
        "TrackAsphalt2": ["asphalt_04", "asphalt_pit_lane", "road_asphalt_01", "concrete_floor_02"],
    }
    for pack, cands in pbr_targets.items():
        manifest["pbr"][pack] = fetch_pbr_pack(pack, cands, res="2k")

    manifest_path = os.path.join(OUT_ROOT, "phase4_assets_manifest.json")
    with open(manifest_path, "w", encoding="utf-8") as f:
        json.dump(manifest, f, indent=2)
    print(f"[VESPERA PHASE 4.1] Saved asset manifest -> {manifest_path}")


if __name__ == "__main__":
    main()
