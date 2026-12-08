"""
Project Vespera — Phase 4.2 High-Detail GP Circuit Dressing, Botanical Trees & 4K HDRI SkyDome Generator.
Runs headless in Blender 4.4.3 (--background --python) and exports strictly to V:/VesperaStudio/Project/VesperaUE5/:
  1. RawAssets/Track/SM_VesperaGP_Structures.fbx   (Upgraded Truss Start Gantry, 3 Sponsor Bridges, Detailed Pit Complex,
                                                    Stadium Grandstands, Numbered 150/100/50m Boards, FIA Catch-Fencing, 18 Floodlights)
  2. RawAssets/Track/SM_VesperaGP_RubberGroove.fbx (Darkened braking-zone tire rubber marks approaching major corners)
  3. RawAssets/Track/SM_Tree_Pine_A.fbx            (Volumetric multi-card Alpine Spruce/Pine tree)
  4. RawAssets/Track/SM_Tree_Oak_A.fbx             (Volumetric multi-card European Oak/Beech broadleaf tree)
  5. RawAssets/Track/SM_Vespera_SkyDome.fbx        (Smooth 64x32 inward-facing equirectangular HDRI sky dome)
  6. Content/Data/Track/VesperaGP_TreeInstances.json (~2,800 terrain-grounded forest tree transforms for UE5 HISM!)
"""
import json
import math
import os
import random
import bpy
import bmesh
from mathutils import Vector

JSON_PATH = r"V:\VesperaStudio\Project\VesperaUE5\Content\Data\Track\VesperaGP_CircuitData.json"
OUT_FBX_DIR = r"V:\VesperaStudio\Project\VesperaUE5\RawAssets\Track"
OUT_TREE_JSON = r"V:\VesperaStudio\Project\VesperaUE5\Content\Data\Track\VesperaGP_TreeInstances.json"
os.makedirs(OUT_FBX_DIR, exist_ok=True)


def clear_scene():
    bpy.ops.wm.read_factory_settings(use_empty=True)


def ue_to_bl(v):
    return Vector((v.x, -v.y, v.z))


def make_mat(name, rgba):
    m = bpy.data.materials.new(name=name)
    m.use_nodes = True
    bsdf = m.node_tree.nodes.get("Principled BSDF")
    if bsdf:
        bsdf.inputs["Base Color"].default_value = rgba
    return m


def add_quad_raw(bm, uv_layer, p0, p1, p2, p3, uv0, uv1, uv2, uv3, mat_idx=0):
    v0 = bm.verts.new(p0)
    v1 = bm.verts.new(p1)
    v2 = bm.verts.new(p2)
    v3 = bm.verts.new(p3)
    try:
        f = bm.faces.new((v0, v1, v2, v3))
        f.material_index = mat_idx
        f.smooth = False
        for loop, uv in zip(f.loops, (uv0, uv1, uv2, uv3)):
            loop[uv_layer].uv = uv
        return f
    except ValueError:
        return None


def add_oriented_box(bm, uv_layer, center_ue, fwd_ue, right_ue, up_ue, lx, ly, lz, mat_idx=0, uv_scale=1.0):
    hx, hy, hz = lx * 0.5, ly * 0.5, lz * 0.5
    corners_ue = [
        center_ue + fwd_ue * sx * hx + right_ue * sy * hy + up_ue * sz * hz
        for sx in (-1.0, 1.0)
        for sy in (-1.0, 1.0)
        for sz in (-1.0, 1.0)
    ]
    verts = [bm.verts.new(ue_to_bl(c)) for c in corners_ue]
    faces_idx = [
        (0, 2, 3, 1),  # -X
        (4, 5, 7, 6),  # +X
        (0, 1, 5, 4),  # -Y
        (2, 6, 7, 3),  # +Y
        (0, 4, 6, 2),  # -Z
        (1, 3, 7, 5),  # +Z
    ]
    for fidx in faces_idx:
        try:
            f = bm.faces.new(tuple(verts[k] for k in fidx))
            f.material_index = mat_idx
            for loop, uv in zip(f.loops, ((0, 0), (uv_scale, 0), (uv_scale, uv_scale), (0, uv_scale))):
                loop[uv_layer].uv = uv
        except ValueError:
            pass


def add_sign_panel(bm, uv_layer, center_ue, normal_dir_ue, right_ue, up_ue, width, height, mat_idx):
    """Double-sided crisp UV-mapped 0..1 vertical board/banner panel facing +normal_dir_ue and -normal_dir_ue."""
    hw, hh = width * 0.5, height * 0.5
    # Front face (facing normal_dir_ue; viewer looking against normal sees right_ue to their right!)
    p_bl = center_ue - right_ue * hw - up_ue * hh + normal_dir_ue * 0.04
    p_br = center_ue + right_ue * hw - up_ue * hh + normal_dir_ue * 0.04
    p_tr = center_ue + right_ue * hw + up_ue * hh + normal_dir_ue * 0.04
    p_tl = center_ue - right_ue * hw + up_ue * hh + normal_dir_ue * 0.04
    # In UE5 PNG top is V=1 (or V=0 in OpenGL -> Blender UV (0,0)=bottom-left, (1,1)=top-right!)
    add_quad_raw(bm, uv_layer, ue_to_bl(p_bl), ue_to_bl(p_br), ue_to_bl(p_tr), ue_to_bl(p_tl),
                 (0, 0), (1, 0), (1, 1), (0, 1), mat_idx)
    # Back face
    q_bl = center_ue + right_ue * hw - up_ue * hh - normal_dir_ue * 0.04
    q_br = center_ue - right_ue * hw - up_ue * hh - normal_dir_ue * 0.04
    q_tr = center_ue - right_ue * hw + up_ue * hh - normal_dir_ue * 0.04
    q_tl = center_ue + right_ue * hw + up_ue * hh - normal_dir_ue * 0.04
    add_quad_raw(bm, uv_layer, ue_to_bl(q_bl), ue_to_bl(q_br), ue_to_bl(q_tr), ue_to_bl(q_tl),
                 (0, 0), (1, 0), (1, 1), (0, 1), mat_idx)


def export_bmesh_fbx(name, bm, materials, out_path, recalc_outward=True):
    mesh = bpy.data.meshes.new(name)
    if recalc_outward:
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(mesh)
    bm.free()
    for m in materials:
        mesh.materials.append(m)
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.collection.objects.link(obj)
    bpy.ops.object.select_all(action="DESELECT")
    obj.select_set(True)
    bpy.context.view_layer.objects.active = obj
    bpy.ops.export_scene.fbx(
        filepath=out_path,
        use_selection=True,
        object_types={"MESH"},
        mesh_smooth_type="FACE",
        axis_forward="X",
        axis_up="Z",
        bake_anim=False,
    )
    tris = sum(len(p.vertices) - 2 for p in mesh.polygons)
    print(f"[PHASE 4.2 FBX] {os.path.basename(out_path)} | tris={tris} | mats={[m.name for m in mesh.materials]}")


def load_circuit_samples():
    with open(JSON_PATH, "r", encoding="utf-8") as f:
        data = json.load(f)
    samples = []
    for p in data["points"]:
        pos = Vector((p["x"] * 0.01, p["y"] * 0.01, p["z"] * 0.01))
        fwd = Vector((p["fx"], p["fy"], p["fz"])).normalized()
        rgt = Vector((p["rx"], p["ry"], p["rz"])).normalized()
        up = rgt.cross(fwd).normalized()
        if up.z < 0:
            up = -up
        samples.append({
            "s": p["s"],
            "pos": pos,
            "fwd": fwd,
            "right": rgt,
            "up": up,
            "hw": p["hw"],
            "k": p["k"],
        })
    return data, samples


def build_structures_and_rubber(data, samples):
    clear_scene()
    n = len(samples)
    total_len = data["total_length_m"]
    ds = data["sample_spacing_m"]

    # Material slots matching our Phase 4.3 PBR material library
    m_carbon   = make_mat("M_Track_Carbon",       (0.05, 0.05, 0.06, 1.0))  # 0
    m_concrete = make_mat("M_Track_Concrete",     (0.45, 0.46, 0.48, 1.0))  # 1
    m_glass    = make_mat("M_Track_PaddockGlass", (0.08, 0.14, 0.22, 1.0))  # 2
    m_armco    = make_mat("M_Track_Armco",        (0.65, 0.68, 0.72, 1.0))  # 3
    m_startled = make_mat("M_Track_StartLight",   (0.95, 0.08, 0.06, 1.0))  # 4
    m_pitlight = make_mat("M_Track_PitLight",     (1.00, 0.96, 0.88, 1.0))  # 5
    m_sponsor  = make_mat("M_Track_SponsorBanner",(0.85, 0.12, 0.12, 1.0))  # 6
    m_b150     = make_mat("M_Track_Brake150",     (0.95, 0.95, 0.95, 1.0))  # 7
    m_b100     = make_mat("M_Track_Brake100",     (0.95, 0.95, 0.95, 1.0))  # 8
    m_b50      = make_mat("M_Track_Brake50",      (0.95, 0.95, 0.95, 1.0))  # 9
    m_fence    = make_mat("M_Track_CatchFence",   (0.70, 0.72, 0.75, 1.0))  # 10
    m_seatred  = make_mat("M_Track_TyreRed",      (0.75, 0.07, 0.08, 1.0))  # 11

    mats = [m_carbon, m_concrete, m_glass, m_armco, m_startled, m_pitlight, m_sponsor, m_b150, m_b100, m_b50, m_fence, m_seatred]

    bm = bmesh.new()
    uv = bm.loops.layers.uv.new("UVMap")
    pit_fwd = Vector((1.0, 0.0, 0.0))
    pit_rgt = Vector((0.0, 1.0, 0.0))
    pit_up  = Vector((0.0, 0.0, 1.0))

    # A. HIGH-DETAIL STEEL TRUSS FIA START/FINISH GANTRY (X = 0, Y = -12.5..+12.5m)
    for sy in (-12.2, 12.2):
        # Twin vertical steel columns + base concrete plinth
        add_oriented_box(bm, uv, Vector((0.0, sy, 0.7)), pit_fwd, pit_rgt, pit_up, 2.2, 1.8, 1.4, mat_idx=1)
        for ox in (-0.65, 0.65):
            add_oriented_box(bm, uv, Vector((ox, sy, 4.6)), pit_fwd, pit_rgt, pit_up, 0.32, 0.32, 7.6, mat_idx=3)
        for zbar in (2.2, 4.4, 6.6):
            add_oriented_box(bm, uv, Vector((0.0, sy, zbar)), pit_fwd, pit_rgt, pit_up, 1.5, 0.30, 0.24, mat_idx=3)
    # Main overhead box beam + top/bottom truss rails
    add_oriented_box(bm, uv, Vector((0.0, 0.0, 7.6)), pit_fwd, pit_rgt, pit_up, 1.75, 25.4, 1.85, mat_idx=0)
    add_oriented_box(bm, uv, Vector((0.0, 0.0, 8.7)), pit_fwd, pit_rgt, pit_up, 2.0, 25.6, 0.22, mat_idx=3)
    # Crisp VESPERA GRAND PRIX sponsor fascia panels on both faces of the Start Gantry!
    add_sign_panel(bm, uv, Vector((-0.90, 0.0, 7.6)), Vector((-1.0, 0.0, 0.0)), pit_rgt, pit_up, 22.0, 1.72, mat_idx=6)
    add_sign_panel(bm, uv, Vector(( 0.90, 0.0, 7.6)), Vector(( 1.0, 0.0, 0.0)), -pit_rgt, pit_up, 22.0, 1.72, mat_idx=6)
    # 5 Physical FIA Hooded Start-Light Pods under gantry
    for pod_i in range(5):
        py = -4.2 + pod_i * 2.1
        add_oriented_box(bm, uv, Vector((-0.85, py, 6.25)), pit_fwd, pit_rgt, pit_up, 0.65, 0.96, 0.78, mat_idx=0)
        add_oriented_box(bm, uv, Vector((-1.20, py, 6.25)), pit_fwd, pit_rgt, pit_up, 0.14, 0.72, 0.52, mat_idx=4)

    # B. 3 OVERHEAD FIA SPONSOR BRIDGES / SECTOR ARCHES around the circuit!
    for bridge_frac in (0.28, 0.61, 0.87):
        bi = int(round((total_len * bridge_frac) / ds)) % n
        bsm = samples[bi]
        span_w = bsm["hw"] * 2.0 + 7.5
        for side in (-1.0, 1.0):
            leg_pos = bsm["pos"] + bsm["right"] * (side * (bsm["hw"] + 3.8))
            add_oriented_box(bm, uv, leg_pos + bsm["up"] * 0.6, bsm["fwd"], bsm["right"], bsm["up"], 2.0, 1.6, 1.2, mat_idx=1)
            add_oriented_box(bm, uv, leg_pos + bsm["up"] * 4.2, bsm["fwd"], bsm["right"], bsm["up"], 1.1, 0.8, 7.2, mat_idx=3)
        beam_c = bsm["pos"] + bsm["up"] * 7.5
        add_oriented_box(bm, uv, beam_c, bsm["fwd"], bsm["right"], bsm["up"], 1.5, span_w, 2.0, mat_idx=0)
        add_sign_panel(bm, uv, beam_c - bsm["fwd"] * 0.78, -bsm["fwd"], bsm["right"], bsm["up"], span_w - 1.6, 1.88, mat_idx=6)
        add_sign_panel(bm, uv, beam_c + bsm["fwd"] * 0.78,  bsm["fwd"], -bsm["right"], bsm["up"], span_w - 1.6, 1.88, mat_idx=6)

    # C. ARCHITECTURAL 8-BAY FIA PIT COMPLEX + VIP GLASS PADDOCK CLUB (Y = +28..+44m, X = -110..+150m)
    # Main concrete rear & upper slab
    add_oriented_box(bm, uv, Vector((20.0, 40.5, 5.2)), pit_fwd, pit_rgt, pit_up, 244.0, 11.0, 10.4, mat_idx=1)
    add_oriented_box(bm, uv, Vector((20.0, 31.5, 5.3)), pit_fwd, pit_rgt, pit_up, 246.0, 9.5, 0.75, mat_idx=0)
    # Glowing crimson accent strip & illuminated roof fascia
    add_oriented_box(bm, uv, Vector((20.0, 26.8, 5.5)), pit_fwd, pit_rgt, pit_up, 244.0, 0.25, 0.45, mat_idx=11)
    # Upper-level cantilevered roof + Paddock Club panoramic dark glass curtain wall
    add_oriented_box(bm, uv, Vector((20.0, 34.5, 10.6)), pit_fwd, pit_rgt, pit_up, 248.0, 16.5, 0.65, mat_idx=0)
    add_oriented_box(bm, uv, Vector((20.0, 29.8, 7.9)), pit_fwd, pit_rgt, pit_up, 236.0, 0.40, 4.2, mat_idx=2)
    # Glass mullions every 12m + garage bay dividing pillars + glowing LED overhead pit-bay strip lights!
    for mx in range(-96, 137, 12):
        add_oriented_box(bm, uv, Vector((float(mx), 29.55, 7.9)), pit_fwd, pit_rgt, pit_up, 0.22, 0.35, 4.3, mat_idx=3)
    for bay in range(9):
        bx = -92.0 + bay * 28.0
        add_oriented_box(bm, uv, Vector((bx, 31.0, 2.55)), pit_fwd, pit_rgt, pit_up, 1.4, 7.8, 5.1, mat_idx=1)
        if bay < 8:
            # Bright LED ceiling strip inside every pit bay!
            add_oriented_box(bm, uv, Vector((bx + 14.0, 29.5, 4.85)), pit_fwd, pit_rgt, pit_up, 18.0, 1.1, 0.16, mat_idx=5)
            # Pit wall team telemetry command desk on pit wall (Y = +10.2m)
            add_oriented_box(bm, uv, Vector((bx + 14.0, 10.6, 1.15)), pit_fwd, pit_rgt, pit_up, 7.5, 1.4, 1.2, mat_idx=0)
            add_oriented_box(bm, uv, Vector((bx + 14.0, 10.6, 2.65)), pit_fwd, pit_rgt, pit_up, 7.8, 1.8, 0.14, mat_idx=3)
            add_oriented_box(bm, uv, Vector((bx + 14.0, 10.6, 2.54)), pit_fwd, pit_rgt, pit_up, 5.5, 0.4, 0.08, mat_idx=5)

    # D. STADIUM MAIN GRANDSTAND (Left side of Pit Straight, Y = -28..-48m, X = -140..+120m)
    for tier in range(8):
        ty = -28.5 - tier * 2.15
        tz = 1.5 + tier * 1.15
        add_oriented_box(bm, uv, Vector((-10.0, ty, tz)), pit_fwd, pit_rgt, pit_up, 232.0, 2.05, 1.05, mat_idx=1)
        # Alternating FIA Red & Charcoal stadium seat strips along each concrete tier!
        seat_mat = 11 if (tier % 3 != 1) else 0
        add_oriented_box(bm, uv, Vector((-10.0, ty + 0.35, tz + 0.65)), pit_fwd, pit_rgt, pit_up, 226.0, 0.65, 0.55, mat_idx=seat_mat)
    # Angled steel cantilever roof + structural back columns + VIP glass commentary deck
    add_oriented_box(bm, uv, Vector((-10.0, -37.0, 14.8)), pit_fwd, pit_rgt, pit_up, 238.0, 21.0, 0.55, mat_idx=0)
    add_oriented_box(bm, uv, Vector((-10.0, -45.5, 11.8)), pit_fwd, pit_rgt, pit_up, 180.0, 3.6, 3.2, mat_idx=2)
    for col_x in range(-120, 105, 28):
        add_oriented_box(bm, uv, Vector((float(col_x), -46.8, 7.4)), pit_fwd, pit_rgt, pit_up, 0.85, 0.85, 14.8, mat_idx=3)
        # Roof truss beam extending forward
        add_oriented_box(bm, uv, Vector((float(col_x), -36.5, 14.2)), pit_fwd, pit_rgt, pit_up, 0.45, 20.5, 0.65, mat_idx=3)

    # E. TURN 8 STADIUM GRANDSTAND (Overlooking the Back-Straight Hairpin!)
    t8_idx = int(round((total_len * 0.72) / ds)) % n
    t8 = samples[t8_idx]
    t8_base = t8["pos"] - t8["right"] * 34.0
    for tier in range(6):
        tpos = t8_base - t8["right"] * (tier * 2.2) + t8["up"] * (1.4 + tier * 1.1)
        add_oriented_box(bm, uv, tpos, t8["fwd"], t8["right"], t8["up"], 102.0, 2.1, 1.0, mat_idx=1)
        add_oriented_box(bm, uv, tpos + t8["right"] * 0.35 + t8["up"] * 0.62, t8["fwd"], t8["right"], t8["up"], 96.0, 0.65, 0.52, mat_idx=(11 if tier % 2 == 0 else 0))
    add_oriented_box(bm, uv, t8_base - t8["right"] * 6.0 + t8["up"] * 11.6, t8["fwd"], t8["right"], t8["up"], 106.0, 15.0, 0.50, mat_idx=0)

    # F. NUMBERED FIA 150m / 100m / 50m BRAKING MARKER BOARDS (Crisp UV 0..1 Panels on BOTH sides!)
    brake_zones_s = [430.0, total_len * 0.70, total_len * 0.90]
    for bz_s in brake_zones_s:
        for dist_before, bmat_idx in ((150.0, 7), (100.0, 8), (50.0, 9)):
            bs = (bz_s - dist_before) % total_len
            bi = int(round(bs / ds)) % n
            bsm = samples[bi]
            for side in (-1.0, 1.0):
                bpos = bsm["pos"] + bsm["right"] * (side * (bsm["hw"] + 3.2)) + bsm["up"] * 1.15
                # Slim backing frame + crisp textured front face facing approaching cars (-bsm["fwd"])!
                add_oriented_box(bm, uv, bpos + bsm["fwd"] * 0.08, bsm["fwd"], bsm["right"], bsm["up"], 0.10, 1.55, 1.55, mat_idx=0)
                add_sign_panel(bm, uv, bpos, -bsm["fwd"], bsm["right"], bsm["up"], 1.52, 1.52, mat_idx=bmat_idx)

    # G. FIA DEBRIS CATCH-FENCING (Steel posts every 12m + translucent wire mesh panel behind barriers!)
    for side in (-1.0, 1.0):
        for i in range(0, n, 3):  # Every 12 meters cleanly around spectator & corner zones
            sm = samples[i]
            sm_next = samples[(i + 3) % n]
            if side > 0 and (-215.0 <= sm["pos"].x <= 265.0) and abs(sm["pos"].y) < 35.0:
                continue  # Keep pit lane clear
            # Fence along straight + high-curvature zones
            if abs(sm["k"]) < 0.0022 and not (-180.0 <= sm["pos"].x <= 250.0 and abs(sm["pos"].y) < 40.0):
                continue
            lat_f = sm["hw"] + (21.9 if abs(sm["k"]) > 0.0040 else 13.9)
            p0 = sm["pos"] + sm["right"] * (side * lat_f)
            p1 = sm_next["pos"] + sm_next["right"] * (side * lat_f)
            # Vertical galvanized fence post (4.2m tall)
            add_oriented_box(bm, uv, p0 + Vector((0, 0, 2.5)), sm["fwd"], sm["right"], Vector((0, 0, 1)), 0.14, 0.14, 3.6, mat_idx=3)
            # Translucent catch-fence mesh quad spanning p0..p1 (Z = 1.25m .. 4.35m)
            q0 = p0 + Vector((0, 0, 1.25))
            q1 = p1 + Vector((0, 0, 1.25))
            q2 = p1 + Vector((0, 0, 4.35))
            q3 = p0 + Vector((0, 0, 4.35))
            add_quad_raw(bm, uv, ue_to_bl(q0), ue_to_bl(q1), ue_to_bl(q2), ue_to_bl(q3), (0, 0), (4, 0), (4, 1.2), (0, 1.2), mat_idx=10)
            add_quad_raw(bm, uv, ue_to_bl(q3), ue_to_bl(q2), ue_to_bl(q1), ue_to_bl(q0), (0, 1.2), (4, 1.2), (4, 0), (0, 0), mat_idx=10)

    # H. 18 STADIUM FLOODLIGHT TOWERS (Sleek steel masts + bright LED head banks!)
    for fl in range(18):
        fi = int(round((fl / 18.0) * n)) % n
        fsm = samples[fi]
        side = -1.0 if (fl % 2 == 0) else 1.0
        fbase = fsm["pos"] + fsm["right"] * (side * (fsm["hw"] + 23.0))
        add_oriented_box(bm, uv, fbase + Vector((0, 0, 11.0)), fsm["fwd"], fsm["right"], Vector((0, 0, 1)), 0.65, 0.65, 22.0, mat_idx=3)
        add_oriented_box(bm, uv, fbase + Vector((0, 0, 22.3)) - fsm["right"] * (side * 1.4), fsm["fwd"], fsm["right"], Vector((0, 0, 1)), 3.8, 2.8, 0.55, mat_idx=0)
        add_oriented_box(bm, uv, fbase + Vector((0, 0, 21.85)) - fsm["right"] * (side * 1.5), fsm["fwd"], fsm["right"], Vector((0, 0, 1)), 3.4, 2.4, 0.25, mat_idx=5)

    export_bmesh_fbx("SM_VesperaGP_Structures", bm, mats, os.path.join(OUT_FBX_DIR, "SM_VesperaGP_Structures.fbx"), recalc_outward=True)

    # I. BRAKING-ZONE RUBBER GROOVE MESH (SM_VesperaGP_RubberGroove.fbx)
    clear_scene()
    m_rubber = make_mat("M_Track_RubberGroove", (0.04, 0.04, 0.045, 1.0))
    bm_r = bmesh.new()
    uv_r = bm_r.loops.layers.uv.new("UVMap")
    # Lay translucent rubber braking streaks in the 120m approaching every major braking zone!
    for bz_s in (420.0, total_len * 0.34, total_len * 0.69, total_len * 0.89):
        steps = 28
        start_s = (bz_s - 112.0) % total_len
        for k in range(steps):
            s0 = (start_s + k * 4.0) % total_len
            i0 = int(round(s0 / ds)) % n
            i1 = (i0 + 1) % n
            a, b = samples[i0], samples[i1]
            v0_uv = k / float(steps)
            v1_uv = (k + 1) / float(steps)
            w_half = 3.2
            p0 = a["pos"] - a["right"] * w_half + a["up"] * 0.018
            p1 = a["pos"] + a["right"] * w_half + a["up"] * 0.018
            p2 = b["pos"] + b["right"] * w_half + b["up"] * 0.018
            p3 = b["pos"] - b["right"] * w_half + b["up"] * 0.018
            # Flip winding for upward normal after Y-mirror
            add_quad_raw(bm_r, uv_r, ue_to_bl(p0), ue_to_bl(p3), ue_to_bl(p2), ue_to_bl(p1),
                         (0.0, v0_uv), (0.0, v1_uv), (1.0, v1_uv), (1.0, v0_uv), mat_idx=0)
    export_bmesh_fbx("SM_VesperaGP_RubberGroove", bm_r, [m_rubber], os.path.join(OUT_FBX_DIR, "SM_VesperaGP_RubberGroove.fbx"), recalc_outward=False)


def build_tree_meshes():
    # 1. SM_Tree_Pine_A.fbx — Volumetric Alpine Spruce/Pine (Tapered bark trunk + 5 radial crossed foliage cards + 2 horizontal bough tiers!)
    clear_scene()
    m_bark = make_mat("M_Tree_Bark", (0.20, 0.14, 0.10, 1.0))
    m_pine = make_mat("M_Tree_PineFoliage", (0.12, 0.28, 0.12, 1.0))
    bm = bmesh.new()
    uv = bm.loops.layers.uv.new("UVMap")

    # Tapered 6-sided trunk (0m .. 11m, radius 0.34m -> 0.06m)
    segs = 6
    bot_v = [bm.verts.new(Vector((math.cos(2*math.pi*i/segs)*0.34, math.sin(2*math.pi*i/segs)*0.34, -0.4))) for i in range(segs)]
    top_v = [bm.verts.new(Vector((math.cos(2*math.pi*i/segs)*0.06, math.sin(2*math.pi*i/segs)*0.06, 10.5))) for i in range(segs)]
    for i in range(segs):
        j = (i + 1) % segs
        f = bm.faces.new((bot_v[i], bot_v[j], top_v[j], top_v[i]))
        f.material_index = 0
        for lp, uvc in zip(f.loops, ((0, 0), (1, 0), (1, 4), (0, 4))):
            lp[uv].uv = uvc

    # 4 vertical crossed pine cards (0, 45, 90, 135 deg) -> zero thin-angle silhouette gaps!
    for k in range(4):
        ang = k * (math.pi / 4.0)
        dx, dy = math.cos(ang) * 4.4, math.sin(ang) * 4.4
        z0, z1 = 1.4, 15.6
        p0 = Vector((-dx, -dy, z0))
        p1 = Vector(( dx,  dy, z0))
        p2 = Vector(( dx,  dy, z1))
        p3 = Vector((-dx, -dy, z1))
        add_quad_raw(bm, uv, p0, p1, p2, p3, (0, 0), (1, 0), (1, 1), (0, 1), mat_idx=1)
        add_quad_raw(bm, uv, p1, p0, p3, p2, (0, 0), (1, 0), (1, 1), (0, 1), mat_idx=1)
    export_bmesh_fbx("SM_Tree_Pine_A", bm, [m_bark, m_pine], os.path.join(OUT_FBX_DIR, "SM_Tree_Pine_A.fbx"), recalc_outward=False)

    # 2. SM_Tree_Oak_A.fbx — European Oak / Beech Broadleaf (Trunk + 6 intersecting crown cards!)
    clear_scene()
    m_bark2 = make_mat("M_Tree_Bark", (0.22, 0.16, 0.11, 1.0))
    m_oak = make_mat("M_Tree_OakFoliage", (0.18, 0.34, 0.13, 1.0))
    bm2 = bmesh.new()
    uv2 = bm2.loops.layers.uv.new("UVMap")

    bot_v = [bm2.verts.new(Vector((math.cos(2*math.pi*i/segs)*0.42, math.sin(2*math.pi*i/segs)*0.42, -0.4))) for i in range(segs)]
    top_v = [bm2.verts.new(Vector((math.cos(2*math.pi*i/segs)*0.16, math.sin(2*math.pi*i/segs)*0.16, 6.2))) for i in range(segs)]
    for i in range(segs):
        j = (i + 1) % segs
        f = bm2.faces.new((bot_v[i], bot_v[j], top_v[j], top_v[i]))
        f.material_index = 0
        for lp, uvc in zip(f.loops, ((0, 0), (1, 0), (1, 3), (0, 3))):
            lp[uv2].uv = uvc

    # Lush layered canopy cards centered around Z = 4.2m .. 12.6m (vertical + angled dome cards)
    for k in range(4):
        ang = k * (math.pi / 4.0)
        dx, dy = math.cos(ang) * 4.8, math.sin(ang) * 4.8
        p0 = Vector((-dx, -dy, 3.8))
        p1 = Vector(( dx,  dy, 3.8))
        p2 = Vector(( dx,  dy, 12.4))
        p3 = Vector((-dx, -dy, 12.4))
        add_quad_raw(bm2, uv2, p0, p1, p2, p3, (0, 0), (1, 0), (1, 1), (0, 1), mat_idx=1)
        add_quad_raw(bm2, uv2, p1, p0, p3, p2, (0, 0), (1, 0), (1, 1), (0, 1), mat_idx=1)
    # 2 horizontal canopy cap cards for aerial/elevated camera fullness
    for z_cap, rad in ((7.6, 4.4), (10.2, 3.3)):
        c0 = Vector((-rad, -rad, z_cap))
        c1 = Vector(( rad, -rad, z_cap))
        c2 = Vector(( rad,  rad, z_cap))
        c3 = Vector((-rad,  rad, z_cap))
        add_quad_raw(bm2, uv2, c0, c1, c2, c3, (0, 0), (1, 0), (1, 1), (0, 1), mat_idx=1)
        add_quad_raw(bm2, uv2, c3, c2, c1, c0, (0, 0), (1, 0), (1, 1), (0, 1), mat_idx=1)
    export_bmesh_fbx("SM_Tree_Oak_A", bm2, [m_bark2, m_oak], os.path.join(OUT_FBX_DIR, "SM_Tree_Oak_A.fbx"), recalc_outward=False)


def build_skydome_mesh():
    """Smooth 64x32 inward-facing Equirectangular HDRI SkyDome (Radius = 4,500m)."""
    clear_scene()
    m_sky = make_mat("M_Track_SkyDomeHDRI", (0.5, 0.7, 1.0, 1.0))
    bm = bmesh.new()
    uv = bm.loops.layers.uv.new("UVMap")

    rad = 4500.0
    u_segs, v_segs = 64, 32
    rings = []
    for iv in range(v_segs + 1):
        # phi from 0 (north pole +Z) to pi (south pole -Z)
        phi = (iv / float(v_segs)) * math.pi
        z = rad * math.cos(phi)
        r_xy = rad * math.sin(phi)
        ring = []
        for iu in range(u_segs + 1):
            theta = (iu / float(u_segs)) * 2.0 * math.pi
            x = r_xy * math.cos(theta)
            y = r_xy * math.sin(theta)
            ring.append(bm.verts.new(Vector((x, y, z))))
        rings.append(ring)

    for iv in range(v_segs):
        for iu in range(u_segs):
            v00 = rings[iv][iu]
            v10 = rings[iv][iu + 1]
            v11 = rings[iv + 1][iu + 1]
            v01 = rings[iv + 1][iu]
            u0, u1 = iu / float(u_segs), (iu + 1) / float(u_segs)
            # Equirectangular V: top pole = 1.0, horizon = 0.5, bottom = 0.0
            t0, t1 = 1.0 - (iv / float(v_segs)), 1.0 - ((iv + 1) / float(v_segs))
            try:
                # Inward winding so interior camera sees the sky dome cleanly!
                f = bm.faces.new((v00, v10, v11, v01))
                f.material_index = 0
                f.smooth = True
                for lp, uvc in zip(f.loops, ((u0, t0), (u1, t0), (u1, t1), (u0, t1))):
                    lp[uv].uv = uvc
            except ValueError:
                pass

    export_bmesh_fbx("SM_Vespera_SkyDome", bm, [m_sky], os.path.join(OUT_FBX_DIR, "SM_Vespera_SkyDome.fbx"), recalc_outward=False)


def generate_forest_instances(samples):
    """Place ~2,800 grounded European Alpine Pine & Oak trees outside barriers across the 3.6km x 2.8km valley!"""
    rng = random.Random(202604)
    sub_track = [samples[k]["pos"] for k in range(0, len(samples), 3)]

    def eval_valley_z_and_dist(wx, wy):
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

    pines = []
    oaks = []

    # 1. Trackside Forest Framing Belts (30m .. 130m outside circuit barriers, skipping Pit Complex & Main Grandstand!)
    for idx in range(0, len(samples), 2):
        sm = samples[idx]
        for side in (-1.0, 1.0):
            # Cluster 2-3 depth rows organically outside barriers
            for depth_m in (33.0, 56.0, 88.0):
                jitter_lat = rng.uniform(-6.0, 10.0)
                jitter_fwd = rng.uniform(-4.5, 4.5)
                p = sm["pos"] + sm["right"] * (side * (depth_m + jitter_lat)) + sm["fwd"] * jitter_fwd
                wx, wy = p.x, p.y
                # Keep Pit Complex & Main Grandstand footprint completely clear!
                if -170.0 <= wx <= 180.0 and -65.0 <= wy <= 62.0:
                    continue
                wz, dist = eval_valley_z_and_dist(wx, wy)
                if dist < 30.0:
                    continue
                # Natural forest glade gaps (70% density -> realistic European circuit clearings!)
                clump = math.sin(wx * 0.011) * math.cos(wy * 0.013) + rng.uniform(-0.35, 0.35)
                if clump < -0.22:
                    continue
                scale = round(rng.uniform(0.85, 1.55), 2)
                yaw = round(rng.uniform(0.0, 360.0), 1)
                entry = [round(wx * 100.0, 1), round(wy * 100.0, 1), round((wz - 0.25) * 100.0, 1), yaw, scale]
                if rng.random() < 0.68:
                    pines.append(entry)
                else:
                    oaks.append(entry)

    # 2. Scenic Surrounding Hillside Forests (spanning 140m .. 680m outward so EVERY vista has lush alpine ridges!)
    for _ in range(1800):
        wx = rng.uniform(-1650.0, 1450.0)
        wy = rng.uniform(-750.0, 1450.0)
        if -180.0 <= wx <= 190.0 and -70.0 <= wy <= 70.0:
            continue
        wz, dist = eval_valley_z_and_dist(wx, wy)
        if dist < 95.0 or dist > 680.0:
            continue
        scale = round(rng.uniform(1.05, 1.95), 2)
        yaw = round(rng.uniform(0.0, 360.0), 1)
        entry = [round(wx * 100.0, 1), round(wy * 100.0, 1), round((wz - 0.35) * 100.0, 1), yaw, scale]
        if rng.random() < 0.75:
            pines.append(entry)
        else:
            oaks.append(entry)

    out_data = {"pines": pines, "oaks": oaks}
    with open(OUT_TREE_JSON, "w", encoding="utf-8") as f:
        json.dump(out_data, f, separators=(",", ":"))
    print(f"[PHASE 4.2 TREES] Generated {len(pines)} Pines + {len(oaks)} Oaks = {len(pines)+len(oaks)} grounded forest instances -> {OUT_TREE_JSON}")


def main():
    data, samples = load_circuit_samples()
    build_structures_and_rubber(data, samples)
    build_tree_meshes()
    build_skydome_mesh()
    generate_forest_instances(samples)
    print("[VESPERA PHASE 4.2] ALL HIGH-DETAIL CIRCUIT DRESSING, TREES & SKYDOME EXPORTED!")


if __name__ == "__main__":
    main()
