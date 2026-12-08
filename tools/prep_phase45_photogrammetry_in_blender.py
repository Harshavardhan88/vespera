"""
Project Vespera — Phase 4.5 Blender 4.4.3 Photogrammetry glTF -> UE5 Nanite FBX Normalizer
& High-Density 19,500-Instance Alpine Motorsport Ecosystem Generator.
"""
import json
import math
import os
import random
import bpy
from mathutils import Vector

PG_ROOT = r"V:\VesperaStudio\Project\VesperaUE5\RawAssets\Photogrammetry"
PG_MANIFEST = os.path.join(PG_ROOT, "photogrammetry_manifest.json")
OUT_FBX_DIR = r"V:\VesperaStudio\Project\VesperaUE5\RawAssets\PhotogrammetryFBX"
CIRCUIT_JSON = r"V:\VesperaStudio\Project\VesperaUE5\Content\Data\Track\VesperaGP_CircuitData.json"
OUT_SCATTER_JSON = r"V:\VesperaStudio\Project\VesperaUE5\Content\Data\Track\VesperaGP_PhotogrammetryScatter.json"
os.makedirs(OUT_FBX_DIR, exist_ok=True)


def clear_scene():
    bpy.ops.wm.read_factory_settings(use_empty=True)


def get_world_bbox(objs):
    mn = Vector((1e18, 1e18, 1e18))
    mx = Vector((-1e18, -1e18, -1e18))
    for o in objs:
        if o.type != "MESH":
            continue
        for corner in o.bound_box:
            wc = o.matrix_world @ Vector(corner)
            mn.x, mn.y, mn.z = min(mn.x, wc.x), min(mn.y, wc.y), min(mn.z, wc.z)
            mx.x, mx.y, mx.z = max(mx.x, wc.x), max(mx.y, wc.y), max(mx.z, wc.z)
    return mn, mx


def extract_mat_textures(mesh_obj, model_dir):
    """Inspect Blender Principled BSDF image textures per material slot so UE5 builds exact PBR shaders."""
    slots_info = []
    tex_dir = os.path.join(model_dir, "textures")
    all_disk_tex = []
    if os.path.isdir(tex_dir):
        all_disk_tex = [os.path.join(tex_dir, f) for f in os.listdir(tex_dir)]

    for m in mesh_obj.data.materials:
        if not m:
            continue
        info = {"name": m.name, "diff": None, "nor": None, "arm": None, "rough": None, "alpha": None}
        if m.use_nodes and m.node_tree:
            for node in m.node_tree.nodes:
                if node.type == "TEX_IMAGE" and node.image and node.image.filepath:
                    fp = bpy.path.abspath(node.image.filepath)
                    if not os.path.exists(fp):
                        bn = os.path.basename(fp)
                        cand = os.path.join(tex_dir, bn)
                        if os.path.exists(cand):
                            fp = cand
                    lbn = os.path.basename(fp).lower()
                    if "diff" in lbn or "albedo" in lbn or "col" in lbn:
                        info["diff"] = fp
                    elif "nor" in lbn:
                        info["nor"] = fp
                    elif "arm" in lbn or "orm" in lbn:
                        info["arm"] = fp
                    elif "rough" in lbn:
                        info["rough"] = fp
                    elif "alpha" in lbn or "mask" in lbn:
                        info["alpha"] = fp

        # Look for matching separate alpha texture on disk (e.g. twig_alpha / grass_medium_01_alpha)
        lname = m.name.lower()
        for dt in all_disk_tex:
            lbn = os.path.basename(dt).lower()
            if "alpha" in lbn or "mask" in lbn:
                if ("twig" in lname and "twig" in lbn) or ("leaf" in lname and "leaf" in lbn) or ("bark" not in lname and "trunk" not in lname and "twig" not in lbn):
                    if info["alpha"] is None:
                        info["alpha"] = dt
        slots_info.append(info)
    return slots_info


def normalize_and_export_gltf(gltf_path, out_name, target_height_m=None, pick_single_cluster=False, variant_rank=0, stack_count=1, lay_flat_for_stack=False, max_xy_m=None):
    clear_scene()
    model_dir = os.path.dirname(gltf_path)
    bpy.ops.import_scene.gltf(filepath=gltf_path)

    meshes = [o for o in bpy.context.scene.objects if o.type == "MESH" and len(o.data.polygons) > 0]
    assert len(meshes) > 0, f"No mesh objects in {gltf_path}"

    # Apply parent transforms & pick cleanest single hero mesh/cluster!
    bpy.context.view_layer.update()
    if pick_single_cluster and len(meshes) > 1:
        scored = []
        for m in meshes:
            mn, mx = get_world_bbox([m])
            sz = mx - mn
            vol = max(sz.x, 0.01) * max(sz.y, 0.01) * max(sz.z, 0.01)
            scored.append((vol, len(m.data.polygons), m, mn, mx))
        scored.sort(key=lambda t: (-t[0], -t[1]))
        chosen_idx = min(variant_rank, len(scored) - 1)
        hero = scored[chosen_idx][2]
        keep = [hero]
        # If the chosen object is a tiny piece of a multi-part tree (e.g. trunk+canopy with identical XY center within 0.25m), keep co-located parts
        h_mn, h_mx = scored[chosen_idx][3], scored[chosen_idx][4]
        h_cx, h_cy = (h_mn.x + h_mx.x) * 0.5, (h_mn.y + h_mx.y) * 0.5
        for idx_s, (_, _, m, mn, mx) in enumerate(scored):
            if m is hero:
                continue
            cx, cy = (mn.x + mx.x) * 0.5, (mn.y + mx.y) * 0.5
            if math.hypot(cx - h_cx, cy - h_cy) <= 0.25:
                keep.append(m)
        for o in list(bpy.context.scene.objects):
            if o.type == "MESH" and o not in keep:
                bpy.data.objects.remove(o, do_unlink=True)
        meshes = keep

    # Bake transforms and join into a single clean Nanite StaticMesh
    bpy.ops.object.select_all(action="DESELECT")
    for o in meshes:
        o.select_set(True)
    bpy.context.view_layer.objects.active = meshes[0]
    bpy.ops.object.parent_clear(type="CLEAR_KEEP_TRANSFORM")
    bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
    if len(meshes) > 1:
        bpy.ops.object.join()
    obj = bpy.context.view_layer.objects.active
    obj.name = out_name

    # If tyre is standing upright, lay it flat horizontally so its thinnest dimension is Z!
    if lay_flat_for_stack:
        bpy.context.view_layer.update()
        mn0, mx0 = get_world_bbox([obj])
        dx, dy, dz = mx0.x - mn0.x, mx0.y - mn0.y, mx0.z - mn0.z
        if dy < dz and dy <= dx:
            obj.rotation_euler = (math.pi * 0.5, 0.0, 0.0)
        elif dx < dz and dx <= dy:
            obj.rotation_euler = (0.0, math.pi * 0.5, 0.0)
        bpy.ops.object.select_all(action="DESELECT")
        obj.select_set(True)
        bpy.context.view_layer.objects.active = obj
        bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)

    # Center XY at 0 and place bottom cleanly at Z = 0!
    bpy.context.view_layer.update()
    mn, mx = get_world_bbox([obj])
    cx = (mn.x + mx.x) * 0.5
    cy = (mn.y + mx.y) * 0.5
    cur_h = max(0.01, mx.z - mn.z)
    scale_f = (target_height_m / cur_h) if target_height_m else 1.0
    if max_xy_m:
        cur_xy = max(mx.x - mn.x, mx.y - mn.y, 0.01)
        scale_f = min(scale_f, max_xy_m / cur_xy)

    for v in obj.data.vertices:
        v.co.x = (v.co.x - cx) * scale_f
        v.co.y = (v.co.y - cy) * scale_f
        v.co.z = (v.co.z - mn.z) * scale_f
    obj.data.update()

    # Optional vertical tyre stack (e.g., 3-high FIA rubber tyre barrier wall!)
    if stack_count > 1:
        bpy.context.view_layer.update()
        mn2, mx2 = get_world_bbox([obj])
        one_h = mx2.z - mn2.z
        clones = [obj]
        for k in range(1, stack_count):
            du = obj.copy()
            du.data = obj.data.copy()
            du.location = Vector((0.0, 0.0, k * one_h * 0.94))
            du.rotation_euler = (0.0, 0.0, k * 1.15)
            bpy.context.collection.objects.link(du)
            clones.append(du)
        bpy.ops.object.select_all(action="DESELECT")
        for c in clones:
            c.select_set(True)
        bpy.context.view_layer.objects.active = obj
        bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
        bpy.ops.object.join()

    # Export clean FBX (axis_forward=X, axis_up=Z -> exact UE5 cm parity!)
    out_fbx = os.path.join(OUT_FBX_DIR, f"{out_name}.fbx")
    bpy.ops.object.select_all(action="DESELECT")
    obj.select_set(True)
    bpy.context.view_layer.objects.active = obj
    bpy.ops.export_scene.fbx(
        filepath=out_fbx,
        use_selection=True,
        object_types={"MESH"},
        mesh_smooth_type="FACE",
        axis_forward="X",
        axis_up="Z",
        bake_anim=False,
    )

    mn_f, mx_f = get_world_bbox([obj])
    tris = sum(len(p.vertices) - 2 for p in obj.data.polygons)
    slots = extract_mat_textures(obj, model_dir)
    print(f"  [PG FBX OK] {out_name}.fbx | tris={tris} | size=({mx_f.x-mn_f.x:.2f}x{mx_f.y-mn_f.y:.2f}x{mx_f.z-mn_f.z:.2f}m) | slots={[s['name'] for s in slots]}")
    return {"fbx": out_fbx, "tris": tris, "slots": slots}


def generate_photogrammetry_scatter():
    """Generate ~19,500 real 3D photogrammetry transforms cleanly grounded on terrain & track verges!"""
    with open(CIRCUIT_JSON, "r", encoding="utf-8") as f:
        cdata = json.load(f)
    samples = []
    for p in cdata["points"]:
        pos = Vector((p["x"] * 0.01, p["y"] * 0.01, p["z"] * 0.01))
        fwd = Vector((p["fx"], p["fy"], p["fz"])).normalized()
        rgt = Vector((p["rx"], p["ry"], p["rz"])).normalized()
        samples.append({"s": p["s"], "pos": pos, "fwd": fwd, "right": rgt, "hw": p["hw"], "k": p["k"]})

    sub_track = [samples[k]["pos"] for k in range(0, len(samples), 3)]
    n = len(samples)
    rng = random.Random(202645)

    def eval_terrain(wx, wy):
        best_d2 = 1e18
        near_z = 0.0
        for tp in sub_track:
            d2 = (wx - tp.x) ** 2 + (wy - tp.y) ** 2
            if d2 < best_d2:
                best_d2 = d2
                near_z = tp.z
        dist = math.sqrt(best_d2)
        if dist < 42.0:
            wz = near_z - 0.65
        else:
            hill_t = min(1.0, (dist - 42.0) / 360.0)
            hill_wave = (
                22.0 * math.sin(wx * 0.0024 + 0.5) * math.cos(wy * 0.0028)
                + 14.0 * math.sin((wx + wy) * 0.0037)
                + 38.0 * (hill_t ** 1.6)
            )
            wz = (near_z - 0.65) + hill_t * max(-2.0, hill_wave)
        return wz, dist

    def in_paddock_clear_zone(wx, wy):
        return (-175.0 <= wx <= 185.0) and (-68.0 <= wy <= 64.0)

    def pack(wx, wy, wz, yaw, sc):
        return [round(wx * 100.0, 1), round(wy * 100.0, 1), round(wz * 100.0, 1), round(yaw, 1), round(sc, 2)]

    out = {
        "fir_trees": [],
        "pine_trees": [],
        "broadleaf_trees": [],
        "shrubs": [],
        "ferns": [],
        "grass_a": [],
        "grass_b": [],
        "boulders": [],
        "rock_moss": [],
        "cliffs": [],
        "tyre_stacks": [],
    }

    # 1. REAL 3D GRASS CLUMPS (~13,500 clumps!) blanketing BOTH grass verges along all 4.57 km!
    # Verge starts at half_w + 5.6m (just outside tarmac runoff) -> up to half_w + 22m (skip gravel traps!)
    for i in range(n):
        sm = samples[i]
        k_abs = abs(sm["k"])
        out_side = -1.0 if sm["k"] > 0.0 else 1.0
        for side in (-1.0, 1.0):
            # Skip pit lane & paddock straight right side
            if side > 0 and (-205.0 <= sm["pos"].x <= 255.0) and abs(sm["pos"].y) < 35.0:
                continue
            # Skip where gravel trap sits outside sharp curves (put grass only behind gravel!)
            has_gravel = (k_abs > 0.0044 and side == out_side)
            min_lat = sm["hw"] + (20.2 if has_gravel else 5.8)
            max_lat = sm["hw"] + (28.0 if has_gravel else 20.5)
            # 6 grass clumps per 4m per side -> dense lush trackside turf!
            for _ in range(6):
                lat = rng.uniform(min_lat, max_lat)
                fwd_j = rng.uniform(-2.0, 2.0)
                p = sm["pos"] + sm["right"] * (side * lat) + sm["fwd"] * fwd_j
                if in_paddock_clear_zone(p.x, p.y):
                    continue
                # Grass sits cleanly on the verge ribbon height (sm["pos"].z - 0.04) or terrain if > 24m
                gz = (sm["pos"].z - 0.05) if lat < 23.5 else eval_terrain(p.x, p.y)[0]
                sc = rng.uniform(0.95, 1.85)
                yaw = rng.uniform(0, 360)
                if rng.random() < 0.55:
                    out["grass_a"].append(pack(p.x, p.y, gz, yaw, sc))
                else:
                    out["grass_b"].append(pack(p.x, p.y, gz, yaw, sc))

            # Trackside wild shrubs, ferns & mossy rocks just outside barriers!
            if i % 3 == 0 and rng.random() < 0.72:
                lat_b = sm["hw"] + (23.5 if k_abs > 0.0040 else 15.2) + rng.uniform(0.5, 9.0)
                p = sm["pos"] + sm["right"] * (side * lat_b) + sm["fwd"] * rng.uniform(-2.5, 2.5)
                if not in_paddock_clear_zone(p.x, p.y):
                    wz, dist = eval_terrain(p.x, p.y)
                    if dist >= 16.0:
                        r = rng.random()
                        if r < 0.45:
                            out["shrubs"].append(pack(p.x, p.y, wz - 0.05, rng.uniform(0, 360), rng.uniform(0.85, 1.65)))
                        elif r < 0.80:
                            out["ferns"].append(pack(p.x, p.y, wz - 0.03, rng.uniform(0, 360), rng.uniform(0.90, 1.60)))
                        else:
                            out["rock_moss"].append(pack(p.x, p.y, wz - 0.15, rng.uniform(0, 360), rng.uniform(0.75, 1.45)))

            # Real 3D Photogrammetry Stacked FIA Rubber Tyre Barriers outside high-curvature corners!
            if k_abs > 0.0052 and side == out_side and (i % 2 == 0):
                lat_t = sm["hw"] + 20.1
                p = sm["pos"] + sm["right"] * (side * lat_t)
                if not in_paddock_clear_zone(p.x, p.y):
                    yaw_t = math.degrees(math.atan2(sm["fwd"].y, sm["fwd"].x))
                    out["tyre_stacks"].append(pack(p.x, p.y, sm["pos"].z - 0.02, yaw_t, 1.0))

    # 2. REAL 3D PHOTOGRAMMETRY ALPINE FOREST (3,200+ Real Scanned 3D Fir, Pine & Broadleaf Trees!)
    for idx in range(0, n, 2):
        sm = samples[idx]
        for side in (-1.0, 1.0):
            for depth_m in (30.0, 48.0, 74.0, 112.0):
                p = sm["pos"] + sm["right"] * (side * (depth_m + rng.uniform(-6.0, 9.0))) + sm["fwd"] * rng.uniform(-5.0, 5.0)
                if in_paddock_clear_zone(p.x, p.y):
                    continue
                wz, dist = eval_terrain(p.x, p.y)
                if dist < 28.0:
                    continue
                clump = math.sin(p.x * 0.011) * math.cos(p.y * 0.013) + rng.uniform(-0.32, 0.32)
                if clump < -0.18:
                    continue
                sc = rng.uniform(0.82, 1.48)
                yaw = rng.uniform(0, 360)
                r = rng.random()
                if r < 0.48:
                    out["fir_trees"].append(pack(p.x, p.y, wz - 0.35, yaw, sc))
                elif r < 0.80:
                    out["pine_trees"].append(pack(p.x, p.y, wz - 0.35, yaw, sc))
                else:
                    out["broadleaf_trees"].append(pack(p.x, p.y, wz - 0.35, yaw, sc * 0.95))

    # Hillside backdrop forests + Nanite Mountain Cliff Outcrops & Boulders!
    for _ in range(1400):
        wx = rng.uniform(-1650.0, 1450.0)
        wy = rng.uniform(-750.0, 1450.0)
        if in_paddock_clear_zone(wx, wy):
            continue
        wz, dist = eval_terrain(wx, wy)
        if dist < 95.0 or dist > 680.0:
            continue
        r = rng.random()
        if r < 0.55:
            out["fir_trees"].append(pack(wx, wy, wz - 0.45, rng.uniform(0, 360), rng.uniform(1.0, 1.75)))
        elif r < 0.85:
            out["pine_trees"].append(pack(wx, wy, wz - 0.45, rng.uniform(0, 360), rng.uniform(1.0, 1.75)))
        else:
            out["broadleaf_trees"].append(pack(wx, wy, wz - 0.45, rng.uniform(0, 360), rng.uniform(0.95, 1.55)))

    for _ in range(280):
        wx = rng.uniform(-1450.0, 1250.0)
        wy = rng.uniform(-620.0, 1250.0)
        if in_paddock_clear_zone(wx, wy):
            continue
        wz, dist = eval_terrain(wx, wy)
        if 48.0 < dist < 460.0:
            if dist > 110.0 and rng.random() < 0.45:
                out["cliffs"].append(pack(wx, wy, wz - 1.8, rng.uniform(0, 360), rng.uniform(0.95, 2.15)))
            else:
                out["boulders"].append(pack(wx, wy, wz - 0.35, rng.uniform(0, 360), rng.uniform(0.85, 2.25)))

    with open(OUT_SCATTER_JSON, "w", encoding="utf-8") as f:
        json.dump(out, f, separators=(",", ":"))

    total = sum(len(v) for v in out.values())
    counts = {k: len(v) for k, v in out.items()}
    print(f"[PHASE 4.5 SCATTER] Generated {total} REAL 3D PHOTOGRAMMETRY INSTANCES -> {counts}")


def main():
    print("=== [VESPERA PHASE 4.5] NORMALIZING 13 PHOTOGRAMMETRY SCANS FOR UE5 NANITE ===")
    with open(PG_MANIFEST, "r", encoding="utf-8") as f:
        man = json.load(f)

    # (polyhaven_id, out_fbx_name, target_height_m, pick_single_cluster, variant_rank, stack_count, lay_flat, max_xy_m)
    specs = [
        ("fir_sapling_medium",     "SM_PG_FirTree",         14.0, True,  0, 1, False, 9.0),
        ("fir_sapling_medium",     "SM_PG_PineTree",        12.5, True,  1, 1, False, 8.5),
        ("island_tree_01",         "SM_PG_BroadleafTree",   11.0, True,  0, 1, False, 10.5),
        ("shrub_02",               "SM_PG_Shrub",            1.8, True,  0, 1, False, 3.2),
        ("fern_02",                "SM_PG_Fern",             0.85,True,  0, 1, False, 2.2),
        ("grass_medium_01",        "SM_PG_GrassA",           0.48,True,  0, 1, False, 1.5),
        ("grass_medium_02",        "SM_PG_GrassB",           0.55,True,  0, 1, False, 1.5),
        ("boulder_01",             "SM_PG_Boulder",          2.6, True,  0, 1, False, 4.5),
        ("rock_moss_set_01",       "SM_PG_RockMoss",         1.4, True,  0, 1, False, 2.8),
        ("coastal_cliff_01",       "SM_PG_Cliff",           14.0, True,  0, 1, False, 38.0),
        ("old_tyre",               "SM_PG_TyreStack",        0.30,False, 0, 3, True,  0.85),
    ]

    fbx_manifest = {}
    for aid, out_name, tgt_h, pick_one, vrank, stack_n, lay_flat, max_xy in specs:
        if aid in man:
            fbx_manifest[out_name] = normalize_and_export_gltf(
                man[aid], out_name, target_height_m=tgt_h, pick_single_cluster=pick_one,
                variant_rank=vrank, stack_count=stack_n, lay_flat_for_stack=lay_flat, max_xy_m=max_xy
            )

    out_man = os.path.join(OUT_FBX_DIR, "pg_fbx_manifest.json")
    with open(out_man, "w", encoding="utf-8") as f:
        json.dump(fbx_manifest, f, indent=2)
    print(f"[PHASE 4.5] Wrote Photogrammetry FBX Manifest -> {out_man}")

    generate_photogrammetry_scatter()


if __name__ == "__main__":
    main()
