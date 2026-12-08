"""
Project Vespera — Phase 5 Stage 3: Lived-In FIA Paddock, Trackside Dressing & Crowd Geometry (Blender 4.4.3).
Generates modular additive meshes exported cleanly to RawAssets/Track/:
  1. SM_VesperaGP_PaddockDetails.fbx:
       - Recessed corrugated pit garage doors (Bay 1 OPEN for Stage 5 Factory Setup Pad & Axle-Hub Dyno!)
       - Illuminated Team Bay Header signs across all 8 bays
       - Stacked racing slick tire racks, rolling red tool chests, nitrogen carts & overhead air-gun pit booms
       - Glowing multi-monitor pit-wall telemetry screens
       - Painted red/white FIA pit-lane service boxes & stenciled P1..P8 grid box numbers
       - Continuous FIA trackside sponsor hoardings along key straight/corner barriers
       - 6 elevated FIA Marshal Observation Towers around the circuit
       - Yellow/black FIA Crash-Attenuator Barrels around Start Gantry plinths & pit entry nose
       - Grandstand safety handrails, concrete stairways & varied race-day spectator crowd tiers!
  2. SM_VesperaGP_FlagPanels.fbx:
       - 14 high-visibility FIA Digital LED Trackside Flag Panels mounted cleanly on trackside posts
         (controlled live by AVesperaRaceGameState -> GREEN / YELLOW / BLUE!).
"""
import json
import math
import os
import random
import bpy
import bmesh
from mathutils import Vector

CIRCUIT_JSON = r"V:\VesperaStudio\Project\VesperaUE5\Content\Data\Track\VesperaGP_CircuitData.json"
OUT_FBX_DIR = r"V:\VesperaStudio\Project\VesperaUE5\RawAssets\Track"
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
        for lp, uvc in zip(f.loops, (uv0, uv1, uv2, uv3)):
            lp[uv_layer].uv = uvc
        return f
    except ValueError:
        return None


def add_box(bm, uv_layer, center_ue, fwd_ue, right_ue, up_ue, lx, ly, lz, mat_idx=0, uv_scale=1.0):
    hx, hy, hz = lx * 0.5, ly * 0.5, lz * 0.5
    corners_ue = [
        center_ue + fwd_ue * sx * hx + right_ue * sy * hy + up_ue * sz * hz
        for sx in (-1.0, 1.0)
        for sy in (-1.0, 1.0)
        for sz in (-1.0, 1.0)
    ]
    verts = [bm.verts.new(ue_to_bl(c)) for c in corners_ue]
    for fidx in ((0, 2, 3, 1), (4, 5, 7, 6), (0, 1, 5, 4), (2, 6, 7, 3), (0, 4, 6, 2), (1, 3, 7, 5)):
        try:
            f = bm.faces.new(tuple(verts[k] for k in fidx))
            f.material_index = mat_idx
            for lp, uvc in zip(f.loops, ((0, 0), (uv_scale, 0), (uv_scale, uv_scale), (0, uv_scale))):
                lp[uv_layer].uv = uvc
        except ValueError:
            pass


def add_panel(bm, uv_layer, center_ue, normal_ue, right_ue, up_ue, width, height, mat_idx, u0=0.0, u1=1.0, v0=0.0, v1=1.0, double_sided=True):
    hw, hh = width * 0.5, height * 0.5
    p_bl = center_ue - right_ue * hw - up_ue * hh + normal_ue * 0.03
    p_br = center_ue + right_ue * hw - up_ue * hh + normal_ue * 0.03
    p_tr = center_ue + right_ue * hw + up_ue * hh + normal_ue * 0.03
    p_tl = center_ue - right_ue * hw + up_ue * hh + normal_ue * 0.03
    add_quad_raw(bm, uv_layer, ue_to_bl(p_bl), ue_to_bl(p_br), ue_to_bl(p_tr), ue_to_bl(p_tl),
                 (u0, v0), (u1, v0), (u1, v1), (u0, v1), mat_idx)
    if double_sided:
        q_bl = center_ue + right_ue * hw - up_ue * hh - normal_ue * 0.03
        q_br = center_ue - right_ue * hw - up_ue * hh - normal_ue * 0.03
        q_tr = center_ue - right_ue * hw + up_ue * hh - normal_ue * 0.03
        q_tl = center_ue + right_ue * hw + up_ue * hh - normal_ue * 0.03
        add_quad_raw(bm, uv_layer, ue_to_bl(q_bl), ue_to_bl(q_br), ue_to_bl(q_tr), ue_to_bl(q_tl),
                     (u0, v0), (u1, v0), (u1, v1), (u0, v1), mat_idx)


def add_flat_decal_quad(bm, uv_layer, center_ue, fwd_ue, right_ue, len_x, wid_y, mat_idx, u0=0.0, u1=1.0, v0=0.0, v1=1.0):
    hx, hy = len_x * 0.5, wid_y * 0.5
    p0 = center_ue - fwd_ue * hx - right_ue * hy
    p1 = center_ue + fwd_ue * hx - right_ue * hy
    p2 = center_ue + fwd_ue * hx + right_ue * hy
    p3 = center_ue - fwd_ue * hx + right_ue * hy
    # Winding produces upward +Z normal after Y-mirror
    add_quad_raw(bm, uv_layer, ue_to_bl(p0), ue_to_bl(p3), ue_to_bl(p2), ue_to_bl(p1),
                 (u0, v0), (u0, v1), (u1, v1), (u1, v0), mat_idx)


def add_cylinder(bm, uv_layer, center_ue, radius, height, segs, mat_idx):
    c_bl = ue_to_bl(center_ue)
    bot = [bm.verts.new(c_bl + Vector((math.cos(2*math.pi*i/segs)*radius, math.sin(2*math.pi*i/segs)*radius, -height*0.5))) for i in range(segs)]
    top = [bm.verts.new(c_bl + Vector((math.cos(2*math.pi*i/segs)*radius, math.sin(2*math.pi*i/segs)*radius,  height*0.5))) for i in range(segs)]
    for i in range(segs):
        j = (i + 1) % segs
        f = bm.faces.new((bot[i], bot[j], top[j], top[i]))
        f.material_index = mat_idx
        f.smooth = True
        for lp, uvc in zip(f.loops, ((0, 0), (1, 0), (1, 1), (0, 1))):
            lp[uv_layer].uv = uvc
    ft = bm.faces.new(tuple(top))
    ft.material_index = mat_idx
    for lp in ft.loops:
        lp[uv_layer].uv = (0.5, 0.5)


def export_fbx(name, bm, mats, out_path):
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    bm.free()
    for m in mats:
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
    print(f"[STAGE3 FBX] {os.path.basename(out_path)} | tris={tris} | mats={[m.name for m in mesh.materials]}")


def load_circuit():
    with open(CIRCUIT_JSON, "r", encoding="utf-8") as f:
        data = json.load(f)
    samples = []
    for p in data["points"]:
        pos = Vector((p["x"] * 0.01, p["y"] * 0.01, p["z"] * 0.01))
        fwd = Vector((p["fx"], p["fy"], p["fz"])).normalized()
        rgt = Vector((p["rx"], p["ry"], p["rz"])).normalized()
        up = rgt.cross(fwd).normalized()
        if up.z < 0:
            up = -up
        samples.append({"s": p["s"], "pos": pos, "fwd": fwd, "right": rgt, "up": up, "hw": p["hw"], "k": p["k"]})
    return data, samples


def build_paddock_and_dressing(data, samples):
    clear_scene()
    n = len(samples)
    total_len = data["total_length_m"]
    ds = data["sample_spacing_m"]

    # Clean dedicated Stage 3 Material Slots (mapped 1:1 in ue5_phase5_stage3_paddock.py!)
    mats = [
        make_mat("M_Paddock_Shutter",      (0.32, 0.34, 0.38, 1.0)),  # 0: Corrugated metallic garage roller door
        make_mat("M_Paddock_BayHeader",    (0.10, 0.12, 0.16, 1.0)),  # 1: Illuminated team bay header signs
        make_mat("M_Paddock_Hoarding",     (0.12, 0.14, 0.22, 1.0)),  # 2: Trackside sponsor hoardings
        make_mat("M_Paddock_TelemetryScr", (0.10, 0.45, 0.85, 1.0)),  # 3: Glowing pit-wall telemetry monitors
        make_mat("M_Paddock_ToolRed",      (0.76, 0.06, 0.08, 1.0)),  # 4: Red tool cabinets, booms & crowd accents
        make_mat("M_Paddock_Steel",        (0.55, 0.58, 0.62, 1.0)),  # 5: Galvanized steel racks, handrails & towers
        make_mat("M_Paddock_TireRubber",   (0.05, 0.05, 0.055, 1.0)), # 6: Matte black stacked slick tires
        make_mat("M_Paddock_CrashYellow",  (0.92, 0.72, 0.05, 1.0)),  # 7: Yellow FIA crash-attenuator barrels
        make_mat("M_Paddock_PitBox",       (0.85, 0.12, 0.14, 1.0)),  # 8: Painted red/white FIA pit boxes
        make_mat("M_Paddock_GridNums",     (0.95, 0.95, 0.96, 1.0)),  # 9: Stenciled P1..P8 grid box numbers
        make_mat("M_Paddock_CrowdDark",    (0.14, 0.18, 0.28, 1.0)),  # 10: Spectators dark navy/charcoal jackets
        make_mat("M_Paddock_CrowdLight",   (0.82, 0.80, 0.76, 1.0)),  # 11: Spectators white/light team shirts
    ]

    bm = bmesh.new()
    uv = bm.loops.layers.uv.new("UVMap")
    fwd = Vector((1.0, 0.0, 0.0))
    rgt = Vector((0.0, 1.0, 0.0))
    up  = Vector((0.0, 0.0, 1.0))

    # =========================================================================
    # 1. LIVED-IN 8-BAY PIT COMPLEX (Garage Shutters, Team Headers, Tire Racks,
    #    Tool Carts, Overhead Pit Booms, Pit-Wall Telemetry Monitors & Pit Boxes!)
    # =========================================================================
    for bay in range(8):
        bx = -92.0 + bay * 28.0 + 14.0  # Center of bay along X (-78, -50, -22, +6, +34, +62, +90, +118)
        u0 = (bay % 4) * 0.25
        u1 = u0 + 0.25

        # A. Illuminated Team Bay Fascia Sign above every garage entrance (Y=26.65m, Z=5.35m)
        add_panel(bm, uv, Vector((bx, 26.55, 5.25)), Vector((0.0, -1.0, 0.0)), fwd, up, 23.0, 1.15, mat_idx=1, u0=u0, u1=u1, double_sided=False)

        # B. Recessed Corrugated Pit Garage Doors (Bay 2..7 partially open; Bay 0/1 wide open factory bays!)
        shutter_open_h = 4.65 if bay in (0, 1, 3) else (2.45 if bay % 2 == 0 else 1.15)
        shutter_h = 5.0 - shutter_open_h
        if shutter_h > 0.35:
            sz_center = shutter_open_h + shutter_h * 0.5
            add_box(bm, uv, Vector((bx, 34.4, sz_center)), fwd, rgt, up, 22.5, 0.18, shutter_h, mat_idx=0, uv_scale=2.0)

        # C. Pit Garage Interior Equipment (Stacked Slick Tire Racks, Red Tool Chests, Nitrogen Carts!)
        # Steel tire rack frame on left side of each bay
        add_box(bm, uv, Vector((bx - 8.2, 31.8, 1.3)), fwd, rgt, up, 3.6, 0.9, 2.5, mat_idx=5)
        for tz in (0.65, 1.45, 2.25):
            for tx in (-9.3, -8.5, -7.7, -6.9):
                add_cylinder(bm, uv, Vector((bx + tx, 31.8, tz)), 0.34, 0.34, 12, mat_idx=6)
        # Rolling red motorsport tool cabinet on right side of bay
        add_box(bm, uv, Vector((bx + 7.8, 31.6, 0.65)), fwd, rgt, up, 2.2, 0.85, 1.25, mat_idx=4)
        add_box(bm, uv, Vector((bx + 7.8, 31.6, 1.32)), fwd, rgt, up, 2.3, 0.92, 0.08, mat_idx=5)
        # Overhead articulated pneumatic wheel-gun gantry boom extending over the pit-stop box!
        add_box(bm, uv, Vector((bx, 25.4, 4.4)), fwd, rgt, up, 0.22, 4.2, 0.22, mat_idx=4)
        add_box(bm, uv, Vector((bx, 23.4, 3.2)), fwd, rgt, up, 0.12, 0.12, 2.4, mat_idx=5)

        # D. Painted Red/White FIA Pit-Stop Service Box directly on pit lane asphalt (Y=20.2m, Z=+0.018m)
        add_flat_decal_quad(bm, uv, Vector((bx, 20.2, 0.018)), fwd, rgt, 12.0, 5.2, mat_idx=8)

        # E. Glowing Pit-Wall Carbon Telemetry Monitors (on the existing pit-wall command desks at Y=10.6m!)
        add_panel(bm, uv, Vector((bx, 11.15, 1.98)), Vector((0.0, 1.0, 0.0)), fwd, up, 4.6, 0.72, mat_idx=3, double_sided=True)

    # =========================================================================
    # 2. PAINTED FIA STARTING GRID NUMBERS (P1..P8 cleanly aligned to Grid Slots!)
    # =========================================================================
    grid_slots = data.get("grid_slots", [])
    for idx, gs in enumerate(grid_slots[:8]):
        loc = gs.get("location_cm", [0.0, 0.0, 0.0])
        gx = loc[0] * 0.01
        gy = loc[1] * 0.01
        gz = 0.018
        u0 = idx / 8.0
        u1 = (idx + 1) / 8.0
        # Paint cleanly 3.6m ahead of car center inside each FIA starting box
        add_flat_decal_quad(bm, uv, Vector((gx + 3.6, gy, gz)), fwd, rgt, 2.2, 2.2, mat_idx=9, u0=u0, u1=u1)

    # =========================================================================
    # 3. YELLOW/BLACK FIA CRASH-ATTENUATOR BARRELS (Gantry Plinths & Pit Entry!)
    # =========================================================================
    barrel_clusters = [
        # Start Gantry left & right plinths
        (Vector((-2.6, -12.2, 0.55)), 3),
        (Vector((-2.6,  12.2, 0.55)), 3),
        # Pit wall start & end noses
        (Vector((-162.0, 10.6, 0.55)), 4),
        (Vector(( 210.0, 10.6, 0.55)), 3),
    ]
    for base_p, count in barrel_clusters:
        for k in range(count):
            bp = base_p + Vector((-k * 0.92, (k % 2 - 0.5) * 0.55, 0.0))
            add_cylinder(bm, uv, bp, 0.42, 1.08, 12, mat_idx=7)
            add_cylinder(bm, uv, bp + Vector((0, 0, 0.56)), 0.43, 0.06, 12, mat_idx=6)

    # =========================================================================
    # 4. CONTINUOUS TRACKSIDE FIA SPONSOR HOARDINGS ALONG KEY BARRIERS
    # =========================================================================
    for side in (-1.0, 1.0):
        for i in range(0, n, 4):  # 16m crisp hoarding panels
            sm = samples[i]
            sm_next = samples[(i + 4) % n]
            if side > 0 and (-210.0 <= sm["pos"].x <= 255.0) and abs(sm["pos"].y) < 35.0:
                continue  # Don't block pit lane opening!
            # Place on Pit Straight, Turn 1-4, Back Straight & Hairpin approaches!
            in_hero_zone = (
                (-220.0 <= sm["pos"].x <= 460.0 and abs(sm["pos"].y) < 40.0)
                or abs(sm["k"]) > 0.0028
            )
            if not in_hero_zone:
                continue
            lat_b = sm["hw"] + (21.3 if abs(sm["k"]) > 0.0040 else 13.3)
            p0 = sm["pos"] + sm["right"] * (side * lat_b) + Vector((0, 0, 0.12))
            p1 = sm_next["pos"] + sm_next["right"] * (side * lat_b) + Vector((0, 0, 0.12))
            mid = (p0 + p1) * 0.5 + Vector((0, 0, 0.62))
            seg_dir = (p1 - p0)
            seg_len = seg_dir.length
            if seg_len < 1.0 or seg_len > 28.0:
                continue
            seg_fwd = seg_dir.normalized()
            inward_n = (-sm["right"] * side).normalized()
            # Panel right vector aligned so text reads upright left-to-right from the racing line on BOTH sides!
            pan_right = -seg_fwd if side > 0 else seg_fwd
            add_panel(bm, uv, mid, inward_n, pan_right, up, seg_len - 0.15, 1.18, mat_idx=2, double_sided=False)

    # =========================================================================
    # 5. 6 ELEVATED FIA MARSHAL OBSERVATION TOWERS AROUND THE CIRCUIT
    # =========================================================================
    for frac in (0.10, 0.24, 0.42, 0.58, 0.74, 0.90):
        mi = int(round((total_len * frac) / ds)) % n
        msm = samples[mi]
        side = -1.0 if (frac < 0.5) else 1.0
        mpos = msm["pos"] + msm["right"] * (side * (msm["hw"] + 18.5))
        # 4 steel corner legs + elevated deck + roof canopy + safety railing
        for ox in (-1.2, 1.2):
            for oy in (-1.2, 1.2):
                add_box(bm, uv, mpos + msm["fwd"] * ox + msm["right"] * oy + Vector((0, 0, 2.2)), msm["fwd"], msm["right"], up, 0.16, 0.16, 4.4, mat_idx=5)
        add_box(bm, uv, mpos + Vector((0, 0, 4.45)), msm["fwd"], msm["right"], up, 3.0, 3.0, 0.22, mat_idx=5)
        add_box(bm, uv, mpos + Vector((0, 0, 5.15)), msm["fwd"], msm["right"], up, 2.9, 2.9, 1.15, mat_idx=4)
        add_box(bm, uv, mpos + Vector((0, 0, 7.05)), msm["fwd"], msm["right"], up, 3.5, 3.5, 0.18, mat_idx=5)

    # =========================================================================
    # 6. POPULATED GRANDSTAND CROWD & SAFETY HANDRAILS (Main & Turn 8 Stands!)
    # =========================================================================
    rng = random.Random(202653)
    # Main Grandstand (Y=-28.5..-43.5m, X=-120..+100m, 8 concrete tiers!)
    # Vertical concrete stairways & steel handrails every 36m
    for sx in range(-106, 95, 36):
        add_box(bm, uv, Vector((float(sx), -35.8, 6.2)), fwd, rgt, up, 1.8, 17.5, 0.25, mat_idx=5)
        add_box(bm, uv, Vector((float(sx) - 0.95, -35.8, 7.1)), fwd, rgt, up, 0.08, 17.5, 0.08, mat_idx=5)
    # Populated race-weekend spectators across tiers (varied team shirts: red, navy, white, yellow!)
    for tier in range(8):
        ty = -28.1 - tier * 2.15
        tz = 2.45 + tier * 1.15
        x_cur = -118.0
        while x_cur < 98.0:
            # Skip stair aisles cleanly
            if any(abs(x_cur - sx) < 1.6 for sx in range(-106, 95, 36)):
                x_cur += 1.4
                continue
            if rng.random() < 0.64:  # ~64% race-day attendance with natural social grouping!
                crowd_mat = rng.choice([10, 10, 11, 4, 10, 11])
                h_j = rng.uniform(0.68, 0.86)
                add_box(bm, uv, Vector((x_cur, ty, tz + h_j * 0.45)), fwd, rgt, up, 0.42, 0.34, h_j, mat_idx=crowd_mat)
                # Head silhouette
                add_box(bm, uv, Vector((x_cur, ty, tz + h_j + 0.12)), fwd, rgt, up, 0.20, 0.20, 0.22, mat_idx=11)
            x_cur += rng.uniform(0.75, 1.35)

    export_fbx("SM_VesperaGP_PaddockDetails", bm, mats, os.path.join(OUT_FBX_DIR, "SM_VesperaGP_PaddockDetails.fbx"))

    # =========================================================================
    # 7. 14 LIVE FIA DIGITAL LED TRACKSIDE FLAG PANELS (Separate Mesh for Live Dynamic Color Control!)
    # =========================================================================
    clear_scene()
    m_post = make_mat("M_FlagPanel_Post", (0.12, 0.13, 0.15, 1.0))  # 0
    m_led  = make_mat("M_FIA_FlagLED",    (0.08, 0.95, 0.22, 1.0))  # 1 (Driven live in UE5: GREEN/YELLOW/BLUE!)
    bm_f = bmesh.new()
    uv_f = bm_f.loops.layers.uv.new("UVMap")

    for k in range(14):
        fi = int(round((k / 14.0) * n)) % n
        fsm = samples[fi]
        side = -1.0 if (k % 2 == 0) else 1.0
        # Keep right side of pit straight clear
        if side > 0 and (-200.0 <= fsm["pos"].x <= 240.0) and abs(fsm["pos"].y) < 30.0:
            side = -1.0
        lat = fsm["hw"] + 4.4
        base = fsm["pos"] + fsm["right"] * (side * lat)
        # Galvanized mount pole + carbon bezel housing
        add_box(bm_f, uv_f, base + Vector((0, 0, 1.75)), fsm["fwd"], fsm["right"], up, 0.14, 0.14, 3.5, mat_idx=0)
        add_box(bm_f, uv_f, base + Vector((0, 0, 3.25)), fsm["fwd"], fsm["right"], up, 0.20, 1.55, 1.05, mat_idx=0)
        # Crisp LED matrix screen facing approaching drivers (-fsm["fwd"])!
        add_panel(bm_f, uv_f, base + Vector((0, 0, 3.25)) - fsm["fwd"] * 0.11, -fsm["fwd"], fsm["right"], up, 1.42, 0.92, mat_idx=1, double_sided=False)

    export_fbx("SM_VesperaGP_FlagPanels", bm_f, [m_post, m_led], os.path.join(OUT_FBX_DIR, "SM_VesperaGP_FlagPanels.fbx"))


def main():
    data, samples = load_circuit()
    build_paddock_and_dressing(data, samples)
    print("[STAGE3 BLENDER] Exported Lived-In FIA Paddock, Trackside Hoardings, Crowd & 14 Live LED Flag Panels!")


if __name__ == "__main__":
    main()
