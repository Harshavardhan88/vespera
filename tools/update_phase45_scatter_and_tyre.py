"""
Project Vespera — Phase 4.5B Fast Blender Fix:
1. Fix SM_PG_TyreStack orientation so tyres lie truly flat horizontally (smallest dimension -> Z, stacked 3-high = ~0.72x0.72x0.81m).
2. Regenerate VesperaGP_PhotogrammetryScatter.json (~22,000 terrain-grounded Nanite instances) with lush 3D grass clumps
   immediately lining the Pit Straight left verge AND dense multi-species Alpine Fir/Pine/Broadleaf forest + rocky cliff
   outcrops blanketing the Turn 1 uphill valley ridge and behind the Main Grandstand!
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


def fix_tyre_stack():
    with open(PG_MANIFEST, "r", encoding="utf-8") as f:
        man = json.load(f)
    gltf_path = man["old_tyre"]
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.gltf(filepath=gltf_path)
    meshes = [o for o in bpy.context.scene.objects if o.type == "MESH" and len(o.data.polygons) > 0]
    bpy.ops.object.select_all(action="DESELECT")
    for o in meshes:
        o.select_set(True)
    bpy.context.view_layer.objects.active = meshes[0]
    bpy.ops.object.parent_clear(type="CLEAR_KEEP_TRANSFORM")
    bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
    if len(meshes) > 1:
        bpy.ops.object.join()
    obj = bpy.context.view_layer.objects.active
    obj.name = "SM_PG_TyreStack"

    bpy.context.view_layer.update()
    mn0, mx0 = get_world_bbox([obj])
    dx, dy, dz = mx0.x - mn0.x, mx0.y - mn0.y, mx0.z - mn0.z
    print(f"  [TYRE RAW] dx={dx:.3f}, dy={dy:.3f}, dz={dz:.3f}")
    # Rotate so the SMALLEST axis (tread width) becomes Z! (glTF imports with QUATERNION rotation_mode!)
    obj.rotation_mode = "XYZ"
    if dx <= dy and dx <= dz:
        obj.rotation_euler = (0.0, math.pi * 0.5, 0.0)
    elif dy <= dx and dy <= dz:
        obj.rotation_euler = (math.pi * 0.5, 0.0, 0.0)
    bpy.ops.object.select_all(action="DESELECT")
    obj.select_set(True)
    bpy.context.view_layer.objects.active = obj
    bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)

    bpy.context.view_layer.update()
    mn, mx = get_world_bbox([obj])
    cx, cy = (mn.x + mx.x) * 0.5, (mn.y + mx.y) * 0.5
    cur_xy = max(mx.x - mn.x, mx.y - mn.y, 0.01)
    scale_f = 0.72 / cur_xy  # Real FIA 72cm racing slick outer diameter!
    for v in obj.data.vertices:
        v.co.x = (v.co.x - cx) * scale_f
        v.co.y = (v.co.y - cy) * scale_f
        v.co.z = (v.co.z - mn.z) * scale_f
    obj.data.update()

    # Stack 3 horizontal tyres cleanly into an 82cm FIA barrier stack!
    bpy.context.view_layer.update()
    mn2, mx2 = get_world_bbox([obj])
    one_h = mx2.z - mn2.z
    clones = [obj]
    for k in range(1, 3):
        du = obj.copy()
        du.data = obj.data.copy()
        du.location = Vector((0.0, 0.0, k * one_h * 0.94))
        du.rotation_euler = (0.0, 0.0, k * 1.18)
        bpy.context.collection.objects.link(du)
        clones.append(du)
    bpy.ops.object.select_all(action="DESELECT")
    for c in clones:
        c.select_set(True)
    bpy.context.view_layer.objects.active = obj
    bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
    bpy.ops.object.join()

    out_fbx = os.path.join(OUT_FBX_DIR, "SM_PG_TyreStack.fbx")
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
    print(f"  [TYRE FIXED] SM_PG_TyreStack.fbx size=({mx_f.x-mn_f.x:.2f}x{mx_f.y-mn_f.y:.2f}x{mx_f.z-mn_f.z:.2f}m)")


def regenerate_rich_scatter():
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
    rng = random.Random(202646)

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

    def in_grandstand_or_pit_footprint(wx, wy):
        # Main Grandstand (Y = -24..-52m, X = -145..+125m)
        if -148.0 <= wx <= 128.0 and -53.0 <= wy <= -24.5:
            return True
        # Pit Lane + Pit Complex (Y = +7.5..+53m, X = -205..+255m)
        if -205.0 <= wx <= 255.0 and 7.5 <= wy <= 53.0:
            return True
        return False

    def in_tree_paddock_clear(wx, wy):
        # Keep Main Grandstand & Pit Complex footprints clear of tall trees, but allow forest right behind them!
        return (-170.0 <= wx <= 170.0) and (-55.0 <= wy <= 55.0)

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

    # 1. DENSE LUSH 3D GRASS CLUMPS (~14,800 clumps!) right up to BOTH grass verges including Pit Straight left verge!
    for i in range(n):
        sm = samples[i]
        k_abs = abs(sm["k"])
        out_side = -1.0 if sm["k"] > 0.0 else 1.0
        for side in (-1.0, 1.0):
            if side > 0 and (-205.0 <= sm["pos"].x <= 255.0) and abs(sm["pos"].y) < 35.0:
                continue
            has_gravel = (k_abs > 0.0044 and side == out_side)
            min_lat = sm["hw"] + (20.2 if has_gravel else 5.8)
            max_lat = sm["hw"] + (28.0 if has_gravel else 19.8)
            # Even denser on the Pit Straight left verge so Start/Finish looks immediately alive!
            is_pit_left = (side < 0 and -90.0 <= sm["pos"].x <= 260.0 and abs(sm["pos"].y) < 35.0)
            clumps_here = 9 if is_pit_left else 6
            for _ in range(clumps_here):
                lat = rng.uniform(min_lat, max_lat)
                fwd_j = rng.uniform(-2.0, 2.0)
                p = sm["pos"] + sm["right"] * (side * lat) + sm["fwd"] * fwd_j
                if in_grandstand_or_pit_footprint(p.x, p.y):
                    continue
                # Also skip gantry concrete plinths at X = -2..+2, Y = +-11..+-14
                if abs(p.x) < 2.2 and 10.5 <= abs(p.y) <= 14.0:
                    continue
                gz = (sm["pos"].z - 0.04) if lat < 23.5 else eval_terrain(p.x, p.y)[0]
                sc = rng.uniform(0.95, 1.75)
                yaw = rng.uniform(0, 360)
                if rng.random() < 0.55:
                    out["grass_a"].append(pack(p.x, p.y, gz, yaw, sc))
                else:
                    out["grass_b"].append(pack(p.x, p.y, gz, yaw, sc))

            # Wild shrubs, ferns & mossy trackside rocks outside barriers
            if i % 3 == 0 and rng.random() < 0.78:
                lat_b = sm["hw"] + (23.5 if k_abs > 0.0040 else 15.2) + rng.uniform(0.6, 10.0)
                p = sm["pos"] + sm["right"] * (side * lat_b) + sm["fwd"] * rng.uniform(-2.5, 2.5)
                if not in_grandstand_or_pit_footprint(p.x, p.y):
                    wz, dist = eval_terrain(p.x, p.y)
                    if dist >= 16.0:
                        r = rng.random()
                        if r < 0.45:
                            out["shrubs"].append(pack(p.x, p.y, wz - 0.05, rng.uniform(0, 360), rng.uniform(0.85, 1.65)))
                        elif r < 0.80:
                            out["ferns"].append(pack(p.x, p.y, wz - 0.03, rng.uniform(0, 360), rng.uniform(0.90, 1.60)))
                        else:
                            out["rock_moss"].append(pack(p.x, p.y, wz - 0.15, rng.uniform(0, 360), rng.uniform(0.75, 1.45)))

            # Real 3D horizontal stacked FIA tyre walls outside sharp curves
            if k_abs > 0.0052 and side == out_side and (i % 2 == 0):
                lat_t = sm["hw"] + 20.1
                p = sm["pos"] + sm["right"] * (side * lat_t)
                if not in_tree_paddock_clear(p.x, p.y):
                    yaw_t = math.degrees(math.atan2(sm["fwd"].y, sm["fwd"].x))
                    out["tyre_stacks"].append(pack(p.x, p.y, sm["pos"].z - 0.02, yaw_t, 1.0))

    # 2. RICH EUROPEAN ALPINE FOREST BELTS around all 4.57 km (Fir, Pine & Broadleaf!)
    for idx in range(0, n, 2):
        sm = samples[idx]
        for side in (-1.0, 1.0):
            for depth_m in (29.0, 46.0, 72.0, 108.0, 152.0):
                p = sm["pos"] + sm["right"] * (side * (depth_m + rng.uniform(-6.0, 10.0))) + sm["fwd"] * rng.uniform(-5.5, 5.5)
                if in_tree_paddock_clear(p.x, p.y):
                    continue
                wz, dist = eval_terrain(p.x, p.y)
                if dist < 27.0:
                    continue
                clump = math.sin(p.x * 0.011) * math.cos(p.y * 0.013) + rng.uniform(-0.38, 0.38)
                if clump < -0.25:
                    continue
                sc = rng.uniform(0.90, 1.65)
                yaw = rng.uniform(0, 360)
                r = rng.random()
                if r < 0.48:
                    out["fir_trees"].append(pack(p.x, p.y, wz - 0.40, yaw, sc))
                elif r < 0.80:
                    out["pine_trees"].append(pack(p.x, p.y, wz - 0.40, yaw, sc))
                else:
                    out["broadleaf_trees"].append(pack(p.x, p.y, wz - 0.40, yaw, sc * 0.95))

    # 3. HERO HILLSIDE BACKDROP FORESTS (Extra lush Alpine ridge ahead of Turn 1 + behind Main Grandstand!)
    # Dedicated dense conifer ridge covering the entire Turn 1 valley backdrop visible from Start/Finish!
    for _ in range(750):
        wx = rng.uniform(140.0, 1380.0)
        wy = rng.uniform(-680.0, 480.0)
        if in_tree_paddock_clear(wx, wy):
            continue
        wz, dist = eval_terrain(wx, wy)
        if dist < 34.0 or dist > 820.0:
            continue
        sc = rng.uniform(1.15, 2.05)
        r = rng.random()
        if r < 0.54:
            out["fir_trees"].append(pack(wx, wy, wz - 0.55, rng.uniform(0, 360), sc))
        elif r < 0.84:
            out["pine_trees"].append(pack(wx, wy, wz - 0.55, rng.uniform(0, 360), sc))
        else:
            out["broadleaf_trees"].append(pack(wx, wy, wz - 0.55, rng.uniform(0, 360), sc * 0.92))

    # Surrounding 360-degree valley hills forest
    for _ in range(1500):
        wx = rng.uniform(-1650.0, 1450.0)
        wy = rng.uniform(-780.0, 1450.0)
        if in_tree_paddock_clear(wx, wy):
            continue
        wz, dist = eval_terrain(wx, wy)
        if dist < 85.0 or dist > 720.0:
            continue
        sc = rng.uniform(1.10, 1.95)
        r = rng.random()
        if r < 0.55:
            out["fir_trees"].append(pack(wx, wy, wz - 0.50, rng.uniform(0, 360), sc))
        elif r < 0.85:
            out["pine_trees"].append(pack(wx, wy, wz - 0.50, rng.uniform(0, 360), sc))
        else:
            out["broadleaf_trees"].append(pack(wx, wy, wz - 0.50, rng.uniform(0, 360), sc * 0.95))

    # Mountain Cliff Outcrops & Boulders on steeper valley slopes
    for _ in range(320):
        wx = rng.uniform(-1450.0, 1320.0)
        wy = rng.uniform(-680.0, 1280.0)
        if in_tree_paddock_clear(wx, wy):
            continue
        wz, dist = eval_terrain(wx, wy)
        if 48.0 < dist < 520.0:
            if dist > 105.0 and rng.random() < 0.45:
                out["cliffs"].append(pack(wx, wy, wz - 2.0, rng.uniform(0, 360), rng.uniform(1.0, 2.25)))
            else:
                out["boulders"].append(pack(wx, wy, wz - 0.35, rng.uniform(0, 360), rng.uniform(0.85, 2.20)))

    with open(OUT_SCATTER_JSON, "w", encoding="utf-8") as f:
        json.dump(out, f, separators=(",", ":"))

    total = sum(len(v) for v in out.values())
    counts = {k: len(v) for k, v in out.items()}
    print(f"[PHASE 4.5B SCATTER] Generated {total} REAL 3D NANITE INSTANCES -> {counts}")


def main():
    fix_tyre_stack()
    regenerate_rich_scatter()


if __name__ == "__main__":
    main()
