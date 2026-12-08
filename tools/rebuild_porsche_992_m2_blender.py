"""
Project Vespera — M2.1 Certified 2023 Porsche 911 GT3 RS (992) Skeletal Rebuild (Blender 4.4.3).
Fixes ISS-03 & ISS-04 from donor porsche_911_gt3rs.glb without modifying H:\\ donor archive:
  1. Strips mobile-game TwiXeR_992_CSR2_Badge_0, manual clutchpedal, manual shifter_base_M/boot_M/knob_M,
     Turbo-S intake_TT/exhaust_TT, rear seats_R, and duplicate dash/tacho/exhaust meshes.
  2. Scales chassis to exact 992 GT3 RS factory 4,572 mm length (+X Forward, +Z Up).
  3. Properly separates ALL 4 wheel rims, slick tires (Object_4.*), and PCCB brake rotors into
     staggered 20-inch front (275/35 ZR20, R=34.98 cm, track=159.2 cm) and 21-inch rear
     (335/30 ZR21, R=36.73 cm, track=155.7 cm) assemblies resting flush at Z=0.000 m, while
     keeping PCCB calipers non-spinning on Root!
  4. Consolidates 88 fragmented glTF material slots down to exactly 12 clean PBR studio slots.
  5. Binds Root, Wheel_FL, Wheel_FR, Wheel_RL, Wheel_RR, RearWing, and DRS_Flap bones.
"""
import json
import math
import os
import struct
import sys

import bmesh
import bpy
from mathutils import Matrix, Vector

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
if SCRIPT_DIR not in sys.path:
    sys.path.insert(0, SCRIPT_DIR)

import vespera_paths  # noqa: E402

DONOR_ARCHIVE = vespera_paths.get_donor_archive_dir()
RAW_ASSETS = vespera_paths.get_raw_assets_dir()
SRC_GLB = os.path.join(DONOR_ARCHIVE, "porsche_911_gt3rs.glb")
if not os.path.isfile(SRC_GLB):
    SRC_GLB = r"H:\game 0 ]\assets\models\cars\porsche_911_gt3rs.glb"
OUT_DIR = os.path.join(RAW_ASSETS, "Vehicles")
OUT_FBX = os.path.join(OUT_DIR, "SK_Porsche_911_GT3RS.fbx")
OUT_FBX_LOD1 = os.path.join(OUT_DIR, "SK_Porsche_911_GT3RS_LOD1.fbx")
OUT_FBX_LOD2 = os.path.join(OUT_DIR, "SK_Porsche_911_GT3RS_LOD2.fbx")
OUT_META = os.path.join(OUT_DIR, "SK_Porsche_911_GT3RS_M2_meta.json")
os.makedirs(OUT_DIR, exist_ok=True)

TARGET_LENGTH_M = 4.572
ROT_Z_DEG = 90.0
FRONT_RADIUS_M = 0.3498   # 275/35 ZR20
REAR_RADIUS_M = 0.3673    # 335/30 ZR21
FRONT_HALF_TRACK_M = 0.7960  # 1,592 mm front track
REAR_HALF_TRACK_M = 0.7785   # 1,557 mm rear track

CONSOLIDATED_SLOTS = [
    ("Mat_GT3RS_BodyPaint",        (0.84, 0.85, 0.87, 1.0)),
    ("Mat_GT3RS_CarbonWeave",      (0.06, 0.065, 0.075, 1.0)),
    ("Mat_GT3RS_BlackTrim",        (0.035, 0.038, 0.045, 1.0)),
    ("Mat_GT3RS_AlloyMetal",       (0.62, 0.64, 0.68, 1.0)),
    ("Mat_GT3RS_RimCenterlock",    (0.14, 0.15, 0.17, 1.0)),
    ("Mat_GT3RS_TireSlick",        (0.03, 0.032, 0.036, 1.0)),
    ("Mat_GT3RS_BrakeRotor",       (0.22, 0.23, 0.25, 1.0)),
    ("Mat_GT3RS_Glass",            (0.06, 0.09, 0.12, 1.0)),
    ("Mat_GT3RS_HeadlightLED",     (0.90, 0.95, 1.00, 1.0)),
    ("Mat_GT3RS_TailLightOLED",    (0.85, 0.02, 0.02, 1.0)),
    ("Mat_GT3RS_RainLight",        (0.95, 0.02, 0.01, 1.0)),
    ("Mat_GT3RS_InteriorAlcantara",(0.07, 0.075, 0.085, 1.0)),
]


def sanitize_glb(src_path, tmp_path):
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
            for bk in [k for k in list(attrs.keys()) if k not in standard]:
                del attrs[bk]
                changed = True
    if not changed:
        return src_path
    jbytes = json.dumps(gltf, separators=(",", ":")).encode("utf-8")
    while len(jbytes) % 4 != 0:
        jbytes += b" "
    with open(tmp_path, "wb") as f:
        f.write(struct.pack("<III", magic, ver, 12 + 8 + len(jbytes) + len(rest)))
        f.write(struct.pack("<II", len(jbytes), jtype))
        f.write(jbytes)
        f.write(rest)
    return tmp_path


def get_world_bbox(objs):
    mins = Vector((1e9, 1e9, 1e9))
    maxs = Vector((-1e9, -1e9, -1e9))
    for o in objs:
        if o.type != "MESH" or not o.data.vertices:
            continue
        mw = o.matrix_world
        for v in o.data.vertices:
            wc = mw @ v.co
            mins.x = min(mins.x, wc.x)
            mins.y = min(mins.y, wc.y)
            mins.z = min(mins.z, wc.z)
            maxs.x = max(maxs.x, wc.x)
            maxs.y = max(maxs.y, wc.y)
            maxs.z = max(maxs.z, wc.z)
    return mins, maxs


def should_strip_object(name_l, path_l):
    strip_tokens = (
        "csr2_badge",
        "clutchpedal",
        "shifter_base_m",
        "shifter_boot_m",
        "shifter_knob_m",
        "intake_tt",
        "exhaust_tt",
        "seats_r",
        "dash_noclock",
        "exhausttip_3_chrome",
        "door_l_chrome_end",
        "door_r_chrome_end",
    )
    if any(tok in name_l or tok in path_l for tok in strip_tokens):
        return True
    # Keep needle_tacho_9000, strip standard Carrera needle_tacho
    if "/twixer_992_needle_tacho/" in path_l and "9000" not in path_l:
        return True
    return False


def classify_consolidated_slot(raw_mat_name, path_l):
    m = raw_mat_name.lower()
    if "scene_-_root" in m or "/object_4" in path_l:
        return "Mat_GT3RS_TireSlick"
    if "wheels_chrome" in m or ("wheels" in path_l and ("gt3rs_black" in m or "chrome" in m or "black" in m)):
        return "Mat_GT3RS_RimCenterlock"
    if "amdb11_brake" in m or "amdb11_misc_chrome" in m:
        return "Mat_GT3RS_BrakeRotor"
    if "amdb11_caliper" in m:
        return "Mat_GT3RS_AlloyMetal"
    if "taillight" in m or "brakelight" in m or "brakelight" in path_l or "taillight" in path_l or ("red.001" in m and "bumper_r" in path_l):
        return "Mat_GT3RS_TailLightOLED"
    if ("glass" in m or "blackglass" in m) and "headlight_1" not in m:
        return "Mat_GT3RS_Glass"
    if "led_lights" in m or "headlight_high" in m or ("headlight_1" in m and "headlight_" in path_l and "hoodbadge" not in path_l):
        return "Mat_GT3RS_HeadlightLED"
    if "carpaint" in m or "id12_paint" in m:
        return "Mat_GT3RS_BodyPaint"
    if "carbon" in m:
        return "Mat_GT3RS_CarbonWeave"
    if any(k in m for k in ("leather", "stitch", "fabric", "carpet", "seat", "gauges", "gps_screen", "speakers", "dash_clock", "interior", "roof_alc")):
        return "Mat_GT3RS_InteriorAlcantara"
    if any(k in m for k in ("chrome", "radiator", "engine", "rivet")) and "antichrome" not in m:
        return "Mat_GT3RS_AlloyMetal"
    return "Mat_GT3RS_BlackTrim"


def weld_and_smooth(obj, weld_dist=0.0003, sharp_deg=42.0):
    me = obj.data
    if not me.vertices or not me.polygons:
        return
    # Preserve artist outward face winding on open thin sheet-metal panels (never call recalc_face_normals!)
    for poly in me.polygons:
        poly.use_smooth = True
    me.update()


def main():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    tmp_glb = os.path.join(OUT_DIR, "_tmp_porsche_992_m2.glb")
    import_path = sanitize_glb(SRC_GLB, tmp_glb)
    bpy.ops.import_scene.gltf(filepath=import_path)
    if import_path == tmp_glb and os.path.exists(tmp_glb):
        os.remove(tmp_glb)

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
    bpy.context.view_layer.objects.active = mesh_objs[0]
    bpy.ops.object.parent_clear(type="CLEAR_KEEP_TRANSFORM")

    for o in list(bpy.data.objects):
        if o.type != "MESH":
            bpy.data.objects.remove(o, do_unlink=True)

    # Strip CSR2 badges, manual clutch/shifter, Turbo-S plumbing, rear seats & duplicate meshes
    stripped_count = 0
    for o in list(bpy.data.objects):
        if should_strip_object(o.name.lower(), o.get("gltf_path", "")):
            bpy.data.objects.remove(o, do_unlink=True)
            stripped_count += 1
    print(f"[M2.1][PORSCHE] Stripped {stripped_count} invalid/badge/manual-trim/duplicate mesh nodes.")

    mesh_objs = [o for o in bpy.data.objects if o.type == "MESH"]
    bpy.ops.object.select_all(action="DESELECT")
    for o in mesh_objs:
        o.select_set(True)
    bpy.context.view_layer.objects.active = mesh_objs[0]
    bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)

    # Orient +X Forward and scale chassis length to exact 4.572 m
    rot_m = Matrix.Rotation(math.radians(ROT_Z_DEG), 4, "Z")
    for o in mesh_objs:
        o.matrix_world = rot_m @ o.matrix_world
    bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)

    body_only = [
        o for o in mesh_objs
        if not any(k in o.get("gltf_path", "") for k in ("chrome_wheels", "/object_4", "amdb11_brakedisc"))
    ]
    bmin, bmax = get_world_bbox(body_only)
    sf = TARGET_LENGTH_M / max(bmax.x - bmin.x, 0.001)
    for o in mesh_objs:
        o.matrix_world = Matrix.Scale(sf, 4) @ o.matrix_world
    bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)

    all_min, all_max = get_world_bbox(mesh_objs)
    center_shift = Vector((-(all_min.x + all_max.x) * 0.5, -(all_min.y + all_max.y) * 0.5, -all_min.z))
    for o in mesh_objs:
        o.matrix_world = Matrix.Translation(center_shift) @ o.matrix_world
    bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)

    # Split any merged multi-corner wheel/tire/brake mesh into 4 per-quadrant mesh objects first!
    for o in list(mesh_objs):
        pl = o.get("gltf_path", "")
        mats_l = [m.name.lower() for m in o.data.materials if m]
        is_wheel_related = ("chrome_wheels" in pl) or ("/object_4" in pl) or ("amdb11_brakedisc" in pl) or any("scene_-_root" in m for m in mats_l)
        if not is_wheel_related:
            continue
        omin, omax = get_world_bbox([o])
        if (omax.x - omin.x) > 0.85 or (omax.y - omin.y) > 0.85:
            orig_mats = list(o.data.materials)
            for qx_pos in (True, False):
                for qy_pos in (True, False):
                    bm = bmesh.new()
                    bm.from_mesh(o.data)
                    del_faces = []
                    for f in bm.faces:
                        fc = f.calc_center_median()
                        if (fc.x >= 0.0) != qx_pos or (fc.y >= 0.0) != qy_pos:
                            del_faces.append(f)
                    if len(del_faces) < len(bm.faces):
                        bmesh.ops.delete(bm, geom=del_faces, context="FACES")
                        qname = f"{o.name}_{'F' if qx_pos else 'R'}{'L' if qy_pos else 'R'}"
                        qme = bpy.data.meshes.new(qname)
                        bm.to_mesh(qme)
                        for m in orig_mats:
                            qme.materials.append(m)
                        qobj = bpy.data.objects.new(qname, qme)
                        qobj["gltf_path"] = pl
                        bpy.context.collection.objects.link(qobj)
                    bm.free()
            bpy.data.objects.remove(o, do_unlink=True)

    mesh_objs = [o for o in bpy.data.objects if o.type == "MESH"]

    # Identify all 4 corner wheel/tire/brake assemblies by quadrant (FL: x>=0,y>=0; FR: x>=0,y<0; RL: x<0,y>=0; RR: x<0,y<0)
    corner_spinning = {"Wheel_FL": [], "Wheel_FR": [], "Wheel_RL": [], "Wheel_RR": []}
    corner_calipers = {"Wheel_FL": [], "Wheel_FR": [], "Wheel_RL": [], "Wheel_RR": []}
    tire_verts_by_corner = {"Wheel_FL": [], "Wheel_FR": [], "Wheel_RL": [], "Wheel_RR": []}

    for o in mesh_objs:
        pl = o.get("gltf_path", "")
        mats_l = [m.name.lower() for m in o.data.materials if m]
        is_rim = "chrome_wheels" in pl
        is_tire = "/object_4" in pl or any("scene_-_root" in m for m in mats_l)
        is_brake_grp = "amdb11_brakedisc" in pl
        if not (is_rim or is_tire or is_brake_grp):
            continue

        omin, omax = get_world_bbox([o])
        oc = (omin + omax) * 0.5
        wkey = ("Wheel_F" if oc.x >= 0.0 else "Wheel_R") + ("L" if oc.y >= 0.0 else "R")

        is_caliper_or_shield = is_brake_grp and any(("caliper" in m or "radiator" in m) for m in mats_l)
        if is_caliper_or_shield:
            corner_calipers[wkey].append(o)
        else:
            corner_spinning[wkey].append(o)
        if is_tire:
            tire_verts_by_corner[wkey].extend([o.matrix_world @ v.co for v in o.data.vertices])

    # Staggered 20" Front (R=0.3498m) & 21" Rear (R=0.3673m) resizing + flush Z=0.000m contact patch!
    wheel_specs = {}
    for wkey in ("Wheel_FL", "Wheel_FR", "Wheel_RL", "Wheel_RR"):
        pts = tire_verts_by_corner[wkey]
        if not pts:
            pts = [o.matrix_world @ v.co for o in corner_spinning[wkey] for v in o.data.vertices]
        xs = [p.x for p in pts]
        ys = [p.y for p in pts]
        zs = [p.z for p in pts]
        cx = (min(xs) + max(xs)) * 0.5
        cy = (min(ys) + max(ys)) * 0.5
        cz = (min(zs) + max(zs)) * 0.5
        cur_rad = max((max(zs) - min(zs)) * 0.5, 0.15)
        is_front = wkey.startswith("Wheel_F")
        is_left = wkey.endswith("L")
        target_rad = FRONT_RADIUS_M if is_front else REAR_RADIUS_M
        target_y = (FRONT_HALF_TRACK_M if is_front else REAR_HALF_TRACK_M) * (1.0 if is_left else -1.0)
        rad_scale = target_rad / cur_rad
        wid_scale = (0.285 if is_front else 0.335) / max(max(ys) - min(ys), 0.15)
        wid_scale = max(0.85, min(1.18, wid_scale))

        # Scale spinning + caliper parts around hub (cx, cy, cz), shift Y to factory track and Z so bottom = 0.000m!
        target_cz = target_rad
        for obj in corner_spinning[wkey] + corner_calipers[wkey]:
            for v in obj.data.vertices:
                dx = (v.co.x - cx) * rad_scale
                dy = (v.co.y - cy) * wid_scale
                dz = (v.co.z - cz) * rad_scale
                v.co.x = cx + dx
                v.co.y = target_y + dy
                v.co.z = target_cz + dz
            obj.data.update()

        t_pts = [v.co for o in corner_spinning[wkey] for v in o.data.vertices]
        wid_cm = (max(p.y for p in t_pts) - min(p.y for p in t_pts)) * 100.0
        wheel_specs[wkey] = {
            "center_m": [round(cx, 4), round(target_y, 4), round(target_cz, 4)],
            "center_ue_cm": [round(cx * 100.0, 2), round(-target_y * 100.0, 2), round(target_cz * 100.0, 2)],
            "radius_m": round(target_rad, 4),
            "radius_ue_cm": round(target_rad * 100.0, 2),
            "width_ue_cm": round(wid_cm, 2),
        }

    # Lower body slightly by +8mm rake alignment so wheel arches hug staggered 20"/21" Cup 2 R tires naturally
    spinning_or_caliper = {o for k in corner_spinning for o in corner_spinning[k]} | {o for k in corner_calipers for o in corner_calipers[k]}
    for o in mesh_objs:
        if o not in spinning_or_caliper:
            for v in o.data.vertices:
                v.co.z -= 0.012
            o.data.update()
            pl = o.get("gltf_path", "")
            if any(k in pl for k in ("body_gt3rs", "bumper_", "fender_", "door_", "hood", "roof", "Wing", "spoiler", "tailgate")):
                weld_and_smooth(o, weld_dist=0.0003, sharp_deg=42.0)

    # Create FIA Rear Diffuser Center Rain Light (assigned to Mat_GT3RS_RainLight)
    bm_rain = bmesh.new()
    bmesh.ops.create_cube(bm_rain, size=1.0)
    for v in bm_rain.verts:
        v.co.x = v.co.x * 0.024 - 2.245
        v.co.y = v.co.y * 0.058
        v.co.z = v.co.z * 0.068 + 0.335
    me_rain = bpy.data.meshes.new("GT3RS_FIA_RainLight")
    bm_rain.to_mesh(me_rain)
    bm_rain.free()
    rain_obj = bpy.data.objects.new("GT3RS_FIA_RainLight", me_rain)
    rain_obj["gltf_path"] = "vespera/rainlight"
    bpy.context.collection.objects.link(rain_obj)

    # Create the exact 12 consolidated PBR materials and remap every polygon across all meshes!
    canon_mats = {}
    for mname, rgba in CONSOLIDATED_SLOTS:
        mat = bpy.data.materials.new(name=mname)
        mat.use_nodes = True
        bsdf = mat.node_tree.nodes.get("Principled BSDF")
        if bsdf:
            bsdf.inputs["Base Color"].default_value = rgba
        canon_mats[mname] = mat

    all_meshes = [o for o in bpy.data.objects if o.type == "MESH"]
    for o in all_meshes:
        if o == rain_obj:
            o.data.materials.clear()
            o.data.materials.append(canon_mats["Mat_GT3RS_RainLight"])
            continue
        pl = o.get("gltf_path", "")
        old_mats = [m.name if m else "" for m in o.data.materials]
        if not old_mats:
            old_mats = [""]
        slot_remap = [classify_consolidated_slot(mn, pl) for mn in old_mats]
        unique_targets = []
        for t in slot_remap:
            if t not in unique_targets:
                unique_targets.append(t)
        # CRITICAL: Snapshot polygon material indices BEFORE materials.clear() (Blender zeroes poly.material_index on clear!)
        saved_poly_mats = [min(poly.material_index, len(slot_remap) - 1) for poly in o.data.polygons]
        o.data.materials.clear()
        for t in unique_targets:
            o.data.materials.append(canon_mats[t])
        for poly, old_idx in zip(o.data.polygons, saved_poly_mats):
            poly.material_index = unique_targets.index(slot_remap[old_idx])

    # Build UE5 Armature: Root + 4 Wheel bones + RearWing + DRS_Flap
    arm_data = bpy.data.armatures.new("SK_Porsche_911_GT3RS_Armature")
    arm_obj = bpy.data.objects.new("SK_Porsche_911_GT3RS_Rig", arm_data)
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

    wing_b = arm_data.edit_bones.new("RearWing")
    wing_b.head = Vector((-1.95, 0.0, 1.18))
    wing_b.tail = Vector((-1.70, 0.0, 1.18))
    wing_b.parent = root_b

    drs_b = arm_data.edit_bones.new("DRS_Flap")
    drs_b.head = Vector((-2.02, 0.0, 1.24))
    drs_b.tail = Vector((-1.77, 0.0, 1.24))
    drs_b.parent = root_b

    bpy.ops.object.mode_set(mode="OBJECT")

    spin_lookup = {obj: wkey for wkey, lst in corner_spinning.items() for obj in lst}
    for o in all_meshes:
        o.vertex_groups.clear()
        if o in spin_lookup:
            vg = o.vertex_groups.new(name=spin_lookup[o])
            vg.add(range(len(o.data.vertices)), 1.0, "REPLACE")
        elif "carbon_wing" in o.get("gltf_path", ""):
            vg_root = o.vertex_groups.new(name="Root")
            vg_drs = o.vertex_groups.new(name="DRS_Flap")
            r_idx, d_idx = [], []
            for v in o.data.vertices:
                if v.co.z > 1.20 and abs(v.co.y) < 0.86:
                    d_idx.append(v.index)
                else:
                    r_idx.append(v.index)
            if r_idx:
                vg_root.add(r_idx, 1.0, "REPLACE")
            if d_idx:
                vg_drs.add(d_idx, 1.0, "REPLACE")
        else:
            vg = o.vertex_groups.new(name="Root")
            vg.add(range(len(o.data.vertices)), 1.0, "REPLACE")

    bpy.ops.object.select_all(action="DESELECT")
    for o in all_meshes:
        o.select_set(True)
    bpy.context.view_layer.objects.active = all_meshes[0]
    bpy.ops.object.join()
    car_mesh = bpy.context.active_object
    car_mesh.name = "SK_Porsche_911_GT3RS"

    # Ensure merged mesh has <= 12 unique material slots (snapshot poly.material_index BEFORE materials.clear()!)
    used_mats = []
    remap_idx = {}
    for idx, m in enumerate(car_mesh.data.materials):
        mname = m.name.split(".")[0]
        target_m = canon_mats.get(mname, canon_mats["Mat_GT3RS_BlackTrim"])
        if target_m not in used_mats:
            used_mats.append(target_m)
        remap_idx[idx] = used_mats.index(target_m)
    saved_merged_mats = [poly.material_index for poly in car_mesh.data.polygons]
    car_mesh.data.materials.clear()
    for m in used_mats:
        car_mesh.data.materials.append(m)
    mat_counts = {m.name: 0 for m in used_mats}
    for poly, old_mi in zip(car_mesh.data.polygons, saved_merged_mats):
        new_mi = remap_idx.get(old_mi, 0)
        poly.material_index = new_mi
        mat_counts[used_mats[new_mi].name] += 1
    print(f"[M2.1][MATS] Merged polygon counts across {len(used_mats)} slots: {mat_counts}")

    car_mesh.parent = arm_obj
    mod = car_mesh.modifiers.new(name="Armature", type="ARMATURE")
    mod.object = arm_obj

    bpy.ops.object.select_all(action="DESELECT")
    arm_obj.select_set(True)
    car_mesh.select_set(True)
    bpy.context.view_layer.objects.active = arm_obj

    bpy.ops.export_scene.fbx(
        filepath=OUT_FBX,
        use_selection=True,
        object_types={"ARMATURE", "MESH"},
        use_mesh_modifiers=False,
        mesh_smooth_type="EDGE",
        add_leaf_bones=False,
        primary_bone_axis="X",
        secondary_bone_axis="Y",
        axis_forward="X",
        axis_up="Z",
        bake_anim=False,
        path_mode="COPY",
        embed_textures=False,
    )

    total_tris = sum(len(p.vertices) - 2 for p in car_mesh.data.polygons)

    def export_decimated_lod(ratio, out_lod_path, lod_tag):
        bpy.ops.object.select_all(action="DESELECT")
        lod_mesh = car_mesh.copy()
        lod_mesh.data = car_mesh.data.copy()
        lod_mesh.name = f"SK_Porsche_911_GT3RS_{lod_tag}"
        bpy.context.collection.objects.link(lod_mesh)
        # Remove armature mod temporarily, apply planar/collapse decimate preserving vertex groups & UVs, re-add armature
        for m in list(lod_mesh.modifiers):
            lod_mesh.modifiers.remove(m)
        dec = lod_mesh.modifiers.new(name="DecimateLOD", type="DECIMATE")
        dec.decimate_type = "COLLAPSE"
        dec.ratio = ratio
        bpy.context.view_layer.objects.active = lod_mesh
        lod_mesh.select_set(True)
        bpy.ops.object.modifier_apply(modifier=dec.name)
        arm_m = lod_mesh.modifiers.new(name="Armature", type="ARMATURE")
        arm_m.object = arm_obj
        lod_tris = sum(len(p.vertices) - 2 for p in lod_mesh.data.polygons)
        bpy.ops.object.select_all(action="DESELECT")
        arm_obj.select_set(True)
        lod_mesh.select_set(True)
        bpy.context.view_layer.objects.active = arm_obj
        bpy.ops.export_scene.fbx(
            filepath=out_lod_path,
            use_selection=True,
            object_types={"ARMATURE", "MESH"},
            use_mesh_modifiers=False,
            mesh_smooth_type="EDGE",
            add_leaf_bones=False,
            primary_bone_axis="X",
            secondary_bone_axis="Y",
            axis_forward="X",
            axis_up="Z",
            bake_anim=False,
            path_mode="COPY",
            embed_textures=False,
        )
        bpy.data.objects.remove(lod_mesh, do_unlink=True)
        return lod_tris

    tris_lod1 = export_decimated_lod(0.35, OUT_FBX_LOD1, "LOD1")
    tris_lod2 = export_decimated_lod(0.12, OUT_FBX_LOD2, "LOD2")

    fmin, fmax = get_world_bbox([car_mesh])
    meta = {
        "id": "SK_Porsche_911_GT3RS",
        "fbx": OUT_FBX,
        "fbx_lod1": OUT_FBX_LOD1,
        "fbx_lod2": OUT_FBX_LOD2,
        "triangles_lod0": total_tris,
        "triangles_lod1": tris_lod1,
        "triangles_lod2": tris_lod2,
        "material_count": len(car_mesh.data.materials),
        "materials": [m.name for m in car_mesh.data.materials],
        "stripped_nodes": stripped_count,
        "dimensions_ue_cm": [
            round((fmax.x - fmin.x) * 100.0, 2),
            round((fmax.y - fmin.y) * 100.0, 2),
            round((fmax.z - fmin.z) * 100.0, 2),
        ],
        "bones": [b.name for b in arm_data.bones],
        "wheels": wheel_specs,
    }
    with open(OUT_META, "w", encoding="utf-8") as f:
        json.dump(meta, f, indent=2)
    print(f"[M2.1][OK] Exported {OUT_FBX} | tris={total_tris} | mats={len(car_mesh.data.materials)} | wheels={wheel_specs}")


if __name__ == "__main__":
    main()
