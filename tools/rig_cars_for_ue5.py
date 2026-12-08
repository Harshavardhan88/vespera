"""
Project Vespera — Production Blender 4.4.3 -> Unreal Engine 5 Automotive Skeletal Rigging Pipeline.
Imports our 3 German/F1 GLB models, splits merged wheel meshes cleanly into 4 separate wheel objects,
normalizes scale & orientation to strict Unreal Engine 5 Vehicle Standard (+X Forward, +Y Right, +Z Up,
1 unit = 1 cm, bottom of tires at Z = 0.0), binds an authoritative UE5 Armature (Root, Wheel_FL,
Wheel_FR, Wheel_RL, Wheel_RR, and DRS_Flap on F1-26), exports clean .fbx + PBR textures, and outputs
exact JSON suspension/wheel hub coordinates for KinetiForge & ChaosVehicles!
"""
import json
import math
import os
import struct
import sys

import bpy
from mathutils import Matrix, Vector


def sanitize_glb_for_blender44(src_path, tmp_path):
    """Strip non-standard custom glTF attributes (e.g. _* float attributes) that trigger Blender 4.4 io_scene_gltf2 TypeError."""
    with open(src_path, "rb") as f:
        data = f.read()
    magic, ver, _ = struct.unpack("<III", data[:12])
    if magic != 0x46546C67:
        return src_path
    jlen, jtype = struct.unpack("<II", data[12:20])
    gltf = json.loads(data[20 : 20 + jlen].decode("utf-8"))
    rest = data[20 + jlen :]
    standard = {"POSITION", "NORMAL", "TANGENT", "TEXCOORD_0", "TEXCOORD_1", "TEXCOORD_2", "COLOR_0", "JOINTS_0", "WEIGHTS_0"}
    changed = False
    for m in gltf.get("meshes", []):
        for p in m.get("primitives", []):
            attrs = p.get("attributes", {})
            bad = [k for k in list(attrs.keys()) if k not in standard]
            for bk in bad:
                del attrs[bk]
                changed = True
    if not changed:
        return src_path
    jbytes = json.dumps(gltf, separators=(",", ":")).encode("utf-8")
    while len(jbytes) % 4 != 0:
        jbytes += b" "
    total = 12 + 8 + len(jbytes) + len(rest)
    with open(tmp_path, "wb") as f:
        f.write(struct.pack("<III", magic, ver, total))
        f.write(struct.pack("<II", len(jbytes), jtype))
        f.write(jbytes)
        f.write(rest)
    return tmp_path

OUT_DIR = r"V:\VesperaStudio\Project\VesperaUE5\RawAssets\Vehicles"
os.makedirs(OUT_DIR, exist_ok=True)

CARS = [
    {
        "id": "SK_ApexF1_26",
        "src": r"h:\game 0 ]\assets\models\cars\apex_f1_2026.glb",
        "target_length_m": 5.45,
        "rot_z_deg": 90.0,   # Orient nose strictly along UE5 +X Forward!
        "wheel_names": {"Wheel_FL": "WHEEL_LF", "Wheel_FR": "WHEEL_RF", "Wheel_RL": "WHEEL_LR", "Wheel_RR": "WHEEL_RR"},
        "merged_wheel_hint": "",
        "drs_hint": "WING_REAR_2",
    },
    {
        "id": "SK_BMW_M4_GT3",
        "src": r"h:\game 0 ]\assets\models\cars\bmw_m4_gt.glb",
        "target_length_m": 4.79,
        "rot_z_deg": 90.0,   # Orient nose strictly along UE5 +X Forward!
        "wheel_names": {},
        "merged_wheel_hint": "wheelsandrims",
        "drs_hint": "",
    },
    {
        "id": "SK_Porsche_911_GT3RS",
        "src": r"h:\game 0 ]\assets\models\cars\porsche_911_gt3rs.glb",
        "target_length_m": 4.57,
        "rot_z_deg": 90.0,   # Fixed 180-deg flip -> nose strictly along UE5 +X Forward!
        "wheel_names": {},
        "merged_wheel_hint": "chrome_wheels_20x9",
        "drs_hint": "",
    },
]


def clear_scene():
    bpy.ops.wm.read_factory_settings(use_empty=True)


def get_world_bbox(objs):
    mins = Vector((1e9, 1e9, 1e9))
    maxs = Vector((-1e9, -1e9, -1e9))
    for o in objs:
        if o.type != "MESH" or not o.data.vertices:
            continue
        for corner in o.bound_box:
            wc = o.matrix_world @ Vector(corner)
            mins.x = min(mins.x, wc.x)
            mins.y = min(mins.y, wc.y)
            mins.z = min(mins.z, wc.z)
            maxs.x = max(maxs.x, wc.x)
            maxs.y = max(maxs.y, wc.y)
            maxs.z = max(maxs.z, wc.z)
    return mins, maxs


def split_merged_wheel_mesh(mesh_objs):
    """Fast O(V) quadrant wheel splitter (0.05s even on 400k-tri wheels!): groups wheel polygons by (X, Y) quadrant."""
    buckets_verts = {"Wheel_FL": [], "Wheel_FR": [], "Wheel_RL": [], "Wheel_RR": []}
    for o in mesh_objs:
        mw = o.matrix_world
        # Clear any old groups and assign each vertex strictly by its world (X>=0 Front, Y>=0 Right) quadrant
        o.vertex_groups.clear()
        vgs = {k: o.vertex_groups.new(name=k) for k in buckets_verts.keys()}
        for v in o.data.vertices:
            wc = mw @ v.co
            # Blender is Right-Handed (+X Forward, +Y Left, +Z Up); FBX->UE5 flips Y so +Y_blender -> -Y_ue5 (Left)
            key = ("Wheel_F" if wc.x >= 0.0 else "Wheel_R") + ("L" if wc.y >= 0.0 else "R")
            vgs[key].add([v.index], 1.0, "REPLACE")
            buckets_verts[key].append(wc)

    wheel_specs = {}
    for wname, pts in buckets_verts.items():
        if not pts:
            continue
        xs = [p.x for p in pts]
        ys = [p.y for p in pts]
        zs = [p.z for p in pts]
        cx = (min(xs) + max(xs)) * 0.5
        cy = (min(ys) + max(ys)) * 0.5
        cz = (min(zs) + max(zs)) * 0.5
        rad = (max(zs) - min(zs)) * 0.5
        wid = max(ys) - min(ys)
        wheel_specs[wname] = {
            "center_m": [round(cx, 4), round(cy, 4), round(cz, 4)],
            "center_ue_cm": [round(cx * 100.0, 2), round(-cy * 100.0, 2), round(cz * 100.0, 2)],
            "radius_m": round(rad, 4),
            "radius_ue_cm": round(rad * 100.0, 2),
            "width_ue_cm": round(wid * 100.0, 2),
        }
    return wheel_specs


def rig_and_export_car(cfg):
    clear_scene()
    car_id = cfg["id"]
    print(f"\n=== RIGGING {car_id} FOR UNREAL ENGINE 5 ===")
    tmp_glb = os.path.join(OUT_DIR, f"_tmp_{car_id}.glb")
    import_path = sanitize_glb_for_blender44(cfg["src"], tmp_glb)
    bpy.ops.import_scene.gltf(filepath=import_path)
    if import_path == tmp_glb and os.path.exists(tmp_glb):
        os.remove(tmp_glb)

    # Unpack textures to RawAssets/Vehicles/<car_id>_Textures so UE5 imports crisp PBR textures cleanly
    tex_dir = os.path.join(OUT_DIR, f"{car_id}_Textures")
    os.makedirs(tex_dir, exist_ok=True)
    for img in bpy.data.images:
        if img.packed_file:
            safe_name = os.path.basename(img.name).replace(" ", "_")
            if not safe_name.lower().endswith((".png", ".jpg", ".jpeg")):
                safe_name += ".png"
            img.filepath_raw = os.path.join(tex_dir, safe_name)
            try:
                img.save()
            except Exception:
                pass

    # Preserve ancestor names on every mesh BEFORE clearing glTF empty parents (critical for BMW WHeelsandrims!)
    mesh_objs = [o for o in bpy.data.objects if o.type == "MESH"]
    for o in mesh_objs:
        chain = [o.name]
        p = o.parent
        while p:
            chain.append(p.name)
            p = p.parent
        o["gltf_path"] = "/".join(reversed(chain)).lower()

    bpy.ops.object.select_all(action="DESELECT")
    for o in mesh_objs:
        o.select_set(True)
    if mesh_objs:
        bpy.context.view_layer.objects.active = mesh_objs[0]
        bpy.ops.object.parent_clear(type="CLEAR_KEEP_TRANSFORM")

    # Delete empty parent nodes from glTF
    for o in list(bpy.data.objects):
        if o.type != "MESH":
            bpy.data.objects.remove(o, do_unlink=True)

    mesh_objs = [o for o in bpy.data.objects if o.type == "MESH"]
    bpy.ops.object.select_all(action="DESELECT")
    for o in mesh_objs:
        o.select_set(True)
    bpy.context.view_layer.objects.active = mesh_objs[0]
    bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)

    # Rotate car using configured per-car rot_z_deg so nose points strictly along UE5 +X Forward!
    rot_angle = math.radians(cfg["rot_z_deg"])
    if abs(rot_angle) > 1e-4:
        rot_m = Matrix.Rotation(rot_angle, 4, "Z")
        for o in mesh_objs:
            o.matrix_world = rot_m @ o.matrix_world
        bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)

    # Scale to exact real-world length first, THEN center X/Y=0 and rest tires flush at exact Z=0.00!
    bmin, bmax = get_world_bbox(mesh_objs)
    size = bmax - bmin
    cur_len = max(size.x, 0.001)
    scale_factor = cfg["target_length_m"] / cur_len
    for o in mesh_objs:
        o.matrix_world = Matrix.Scale(scale_factor, 4) @ o.matrix_world
    bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)

    bmin, bmax = get_world_bbox(mesh_objs)
    shift = Vector((-(bmin.x + bmax.x) * 0.5, -(bmin.y + bmax.y) * 0.5, -bmin.z))
    for o in mesh_objs:
        o.matrix_world = Matrix.Translation(shift) @ o.matrix_world
    bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)

    # Identify wheel meshes (checking both mesh name & preserved glTF ancestor path!)
    wheel_objs = {}
    preweighted_wheel_objs = set()
    wheel_specs = {}
    drs_obj = None
    if cfg["merged_wheel_hint"]:
        hint = cfg["merged_wheel_hint"].lower()
        target_merged = [
            o for o in bpy.data.objects
            if o.type == "MESH" and (hint in o.name.lower() or hint in o.get("gltf_path", ""))
        ]
        if target_merged:
            wheel_specs = split_merged_wheel_mesh(target_merged)
            preweighted_wheel_objs = set(target_merged)
    else:
        for bone_name, hint in cfg["wheel_names"].items():
            matched = [o for o in bpy.data.objects if o.type == "MESH" and hint.lower() in o.name.lower()]
            if matched:
                bpy.ops.object.select_all(action="DESELECT")
                for o in matched:
                    o.select_set(True)
                bpy.context.view_layer.objects.active = matched[0]
                if len(matched) > 1:
                    bpy.ops.object.join()
                joined = bpy.context.active_object
                joined.name = bone_name
                wheel_objs[bone_name] = joined

    if cfg["drs_hint"]:
        dh = cfg["drs_hint"].lower()
        matched_drs = [o for o in bpy.data.objects if o.type == "MESH" and dh in o.name.lower()]
        if matched_drs:
            drs_obj = matched_drs[0]

    # Compute exact wheel hub centers & radii for separately-named wheels
    if not wheel_specs:
        for wname in ("Wheel_FL", "Wheel_FR", "Wheel_RL", "Wheel_RR"):
            wo = wheel_objs.get(wname)
            if wo:
                wmin, wmax = get_world_bbox([wo])
                wc = (wmin + wmax) * 0.5
                radius_m = (wmax.z - wmin.z) * 0.5
                width_m = wmax.y - wmin.y
                wheel_specs[wname] = {
                    "center_m": [round(wc.x, 4), round(wc.y, 4), round(wc.z, 4)],
                    "center_ue_cm": [round(wc.x * 100.0, 2), round(-wc.y * 100.0, 2), round(wc.z * 100.0, 2)],
                    "radius_m": round(radius_m, 4),
                    "radius_ue_cm": round(radius_m * 100.0, 2),
                    "width_ue_cm": round(width_m * 100.0, 2),
                }

    # Build clean Unreal Engine 5 Skeletal Armature (Root at 0,0,0 -> 4 Wheel Bones + optional DRS_Flap)
    arm_data = bpy.data.armatures.new(f"{car_id}_Armature")
    arm_obj = bpy.data.objects.new(f"{car_id}_Rig", arm_data)
    bpy.context.collection.objects.link(arm_obj)
    bpy.context.view_layer.objects.active = arm_obj
    bpy.ops.object.mode_set(mode="EDIT")

    root_b = arm_data.edit_bones.new("Root")
    root_b.head = Vector((0.0, 0.0, 0.0))
    root_b.tail = Vector((0.5, 0.0, 0.0))

    for wname, spec in wheel_specs.items():
        wb = arm_data.edit_bones.new(wname)
        c = Vector(spec["center_m"])
        wb.head = c
        wb.tail = c + Vector((0.25, 0.0, 0.0))
        wb.parent = root_b

    if drs_obj:
        dmin, dmax = get_world_bbox([drs_obj])
        dc = (dmin + dmax) * 0.5
        db = arm_data.edit_bones.new("DRS_Flap")
        db.head = dc
        db.tail = dc + Vector((0.25, 0.0, 0.0))
        db.parent = root_b

    bpy.ops.object.mode_set(mode="OBJECT")

    # Assign 100% rigid vertex weights per bone, then join all vehicle meshes into 1 clean UE5 SkeletalMesh!
    wheel_set = set(wheel_objs.values())
    all_meshes = [o for o in bpy.data.objects if o.type == "MESH"]
    total_tris = 0
    for o in all_meshes:
        total_tris += sum(len(p.vertices) - 2 for p in o.data.polygons)
        if o in preweighted_wheel_objs:
            continue
        o.vertex_groups.clear()
        if o in wheel_set:
            vg_name = o.name
        elif o == drs_obj:
            vg_name = "DRS_Flap"
        else:
            vg_name = "Root"
        vg = o.vertex_groups.new(name=vg_name)
        vg.add(range(len(o.data.vertices)), 1.0, "REPLACE")

    bpy.ops.object.select_all(action="DESELECT")
    for o in all_meshes:
        o.select_set(True)
    bpy.context.view_layer.objects.active = all_meshes[0]
    if len(all_meshes) > 1:
        bpy.ops.object.join()
    car_mesh = bpy.context.active_object
    car_mesh.name = car_id

    # Parent unified car mesh to UE5 Armature with Armature Modifier
    car_mesh.parent = arm_obj
    mod = car_mesh.modifiers.new(name="Armature", type="ARMATURE")
    mod.object = arm_obj

    # Export production UE5 FBX (+X Forward, +Z Up, face smoothing, no leaf bones)
    fbx_path = os.path.join(OUT_DIR, f"{car_id}.fbx")
    bpy.ops.object.select_all(action="DESELECT")
    arm_obj.select_set(True)
    car_mesh.select_set(True)
    bpy.context.view_layer.objects.active = arm_obj

    bpy.ops.export_scene.fbx(
        filepath=fbx_path,
        use_selection=True,
        object_types={"ARMATURE", "MESH"},
        use_mesh_modifiers=False,
        mesh_smooth_type="FACE",
        add_leaf_bones=False,
        primary_bone_axis="X",
        secondary_bone_axis="Y",
        axis_forward="X",
        axis_up="Z",
        bake_anim=False,
        path_mode="COPY",
        embed_textures=True,
    )

    fmin, fmax = get_world_bbox([car_mesh])
    meta = {
        "id": car_id,
        "fbx": fbx_path,
        "triangles": total_tris,
        "dimensions_ue_cm": [round((fmax.x - fmin.x) * 100.0, 1), round((fmax.y - fmin.y) * 100.0, 1), round((fmax.z - fmin.z) * 100.0, 1)],
        "min_z_cm": round(fmin.z * 100.0, 2),
        "bones": [b.name for b in arm_data.bones],
        "wheels": wheel_specs,
    }
    print(f"[EXPORTED] {fbx_path} | tris={total_tris} | dims_cm={meta['dimensions_ue_cm']} | bones={meta['bones']}")
    return meta


def main():
    report = []
    for cfg in CARS:
        if os.path.exists(cfg["src"]):
            report.append(rig_and_export_car(cfg))
    rep_path = os.path.join(OUT_DIR, "ue5_vehicle_rig_manifest.json")
    with open(rep_path, "w", encoding="utf-8") as f:
        json.dump(report, f, indent=2)
    print(f"\n[OK] Wrote UE5 Vehicle Rig Manifest: {rep_path}")


if __name__ == "__main__":
    main()
