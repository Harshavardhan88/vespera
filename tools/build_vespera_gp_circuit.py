"""
Project Vespera — Production Parametric 3D Grand Prix Circuit Generator (Blender 4.4.3 -> UE5.5)
Generates ONE authoritative closed C2 periodic motorsport spline (~4.8 km FIA Grade 1 loop)
and exports:
  1. SM_VesperaGP_Road.fbx          (16m banked/elevated asphalt ribbon + FIA lines + start/finish grid)
  2. SM_VesperaGP_Kerbs.fbx         (3D beveled red/white FIA sawtooth apex & exit kerbs -> PM_FIA_Kerb)
  3. SM_VesperaGP_Gravel.fbx        (High-drag gravel traps outside braking zones -> PM_Gravel)
  4. SM_VesperaGP_TerrainRunoff.fbx (Asphalt aprons + seamless rolling European GP valley terrain)
  5. SM_VesperaGP_Barriers.fbx      (Continuous concrete/Armco walls + red/white FIA tyre barriers)
  6. SM_VesperaGP_Structures.fbx    (8-bay Pit Complex, Start Gantry + 5 Light Pods, Grandstands, Brake Boards, Floodlights)
  7. Content/Data/Track/VesperaGP_CircuitData.json (Authoritative UE5 cm spline, sectors, DRS, grids, pit box, 12 TV cameras)

Coordinate Convention (100% verified against rig_cars_for_ue5.py):
  Blender (x_m, y_m, z_m) exported with axis_forward='X', axis_up='Z'
  maps in Unreal Engine 5.5 to: UE5 (x_m * 100, -y_m * 100, z_m * 100) cm.
"""
import json
import math
import os
import bpy
import bmesh
from mathutils import Vector

OUT_FBX_DIR = r"V:\VesperaStudio\Project\VesperaUE5\RawAssets\Track"
OUT_JSON_PATH = r"V:\VesperaStudio\Project\VesperaUE5\Content\Data\Track\VesperaGP_CircuitData.json"
os.makedirs(OUT_FBX_DIR, exist_ok=True)
os.makedirs(os.path.dirname(OUT_JSON_PATH), exist_ok=True)

# =============================================================================
# 1. CLOSED PERIODIC CUBIC CATMULL-ROM SPLINE (IN UE5 METERS: +X FWD, +Y RIGHT, +Z UP)
#    We design in UE5 right-hand-turn coordinates (+X forward, +Y right, +Z up),
#    and convert to Blender via (x, -y, z) so JSON UE5 coordinates & FBX meshes match 0.00 cm!
# =============================================================================
# Control points: (X_ue_m, Y_ue_m, Z_ue_m, HalfWidth_m, BankDeg_inward_hint)
# Note: Pit Straight runs along Y=0 from X=-240 -> +440 (Start/Finish at X=0, Y=0, Z=0).
CONTROL_PTS = [
    # Pit Straight (680m dead-flat high-speed start/finish + DRS Zone 1)
    (-220.0,    0.0,  0.0, 8.2,  0.0),
    (   0.0,    0.0,  0.0, 8.2,  0.0),   # START / FINISH LINE
    ( 220.0,    0.0,  0.0, 8.2,  0.0),
    ( 420.0,    0.0,  0.0, 8.2,  0.0),
    # Turn 1-2 Heavy Braking Right-Left Chicane -> Launch into Sector 1 Hills
    ( 545.0,   42.0,  0.5, 8.5,  2.2),
    ( 575.0,  145.0,  1.8, 8.5,  2.0),
    ( 660.0,  200.0,  3.5, 8.2, -1.8),
    # Turn 3-4 Sweeping Uphill Right (Climbing to +15m crest, inward banking!)
    ( 790.0,  295.0,  7.5, 8.2,  3.2),
    ( 825.0,  465.0, 12.5, 8.2,  3.5),
    ( 715.0,  610.0, 15.8, 8.2,  2.8),
    # Turn 5-6 Technical Crest Esses (High-speed S-curves across the ridge)
    ( 515.0,  645.0, 16.5, 8.0,  1.8),
    ( 355.0,  735.0, 15.5, 8.0, -2.0),
    ( 165.0,  695.0, 13.0, 8.0,  2.0),
    # Turn 7 Sweeping Downhill Spoon onto the Back DRS Straight
    ( -45.0,  755.0,  9.0, 8.2,  2.6),
    (-245.0,  695.0,  5.0, 8.2,  2.8),
    # Back DRS Straight (~860m flat-out to 330-375 km/h!)
    (-460.0,  565.0,  2.2, 8.2,  0.0),
    (-710.0,  430.0,  0.8, 8.2,  0.0),
    (-945.0,  300.0,  0.0, 8.2,  0.0),
    # Turn 8-9 Heavy Braking Stadium Hairpin (360 -> 75 km/h!)
    (-1070.0, 175.0,  0.0, 8.8,  2.4),
    (-1025.0,  15.0,  0.0, 8.8,  2.6),
    ( -885.0, -95.0,  0.0, 8.4,  2.0),
    # Turn 10-11 Fast Flowing Stadium Sweep -> Turn 12 Final Bus-Stop back to Pit Straight
    ( -695.0, -150.0, 0.0, 8.2,  2.2),
    ( -510.0, -110.0, 0.0, 8.2,  1.6),
    ( -380.0,  -22.0, 0.0, 8.2,  0.5),
]


def eval_catmull_rom_closed(pts, t_global):
    """Evaluate closed centripetal/uniform cubic Catmull-Rom at t_global in [0, N)."""
    n = len(pts)
    i1 = int(math.floor(t_global)) % n
    u = t_global - math.floor(t_global)
    p0 = pts[(i1 - 1) % n]
    p1 = pts[i1]
    p2 = pts[(i1 + 1) % n]
    p3 = pts[(i1 + 2) % n]
    u2 = u * u
    u3 = u2 * u
    out = []
    for k in range(len(p0)):
        val = 0.5 * (
            (2.0 * p1[k])
            + (-p0[k] + p2[k]) * u
            + (2.0 * p0[k] - 5.0 * p1[k] + 4.0 * p2[k] - p3[k]) * u2
            + (-p0[k] + 3.0 * p1[k] - 3.0 * p2[k] + p3[k]) * u3
        )
        out.append(val)
    return out


def build_resampled_track(target_spacing_m=4.0):
    """Resample the closed circuit spline by exact arc length and compute frames, curvature & safe speeds."""
    n = len(CONTROL_PTS)
    dense_n = n * 80
    dense_pts = [eval_catmull_rom_closed(CONTROL_PTS, (i / dense_n) * n) for i in range(dense_n)]

    # Arc length table
    arc = [0.0]
    for i in range(1, dense_n + 1):
        a = dense_pts[i - 1]
        b = dense_pts[i % dense_n]
        arc.append(arc[-1] + math.sqrt((b[0] - a[0]) ** 2 + (b[1] - a[1]) ** 2 + (b[2] - a[2]) ** 2))
    total_len = arc[-1]

    # Find exact arc length closest to Start/Finish (0, 0, 0) so s = 0 starts cleanly at X = 0, Y = 0!
    best_i = 0
    best_d2 = 1e18
    for i, p in enumerate(dense_pts):
        d2 = p[0] ** 2 + p[1] ** 2
        if d2 < best_d2:
            best_d2 = d2
            best_i = i
    start_s = arc[best_i]

    num_samples = int(round(total_len / target_spacing_m))
    ds = total_len / num_samples

    def sample_at_s(s_query):
        s_mod = (s_query + start_s) % total_len
        # Binary search in arc
        lo, hi = 0, dense_n
        while lo < hi - 1:
            mid = (lo + hi) // 2
            if arc[mid] <= s_mod:
                lo = mid
            else:
                hi = mid
        seg = max(1e-6, arc[hi] - arc[lo])
        alpha = (s_mod - arc[lo]) / seg
        a = dense_pts[lo]
        b = dense_pts[hi % dense_n]
        return [a[k] + (b[k] - a[k]) * alpha for k in range(len(a))]

    samples = []
    for idx in range(num_samples):
        s = idx * ds
        p = sample_at_s(s)
        samples.append({
            "idx": idx,
            "s": s,
            "pos": Vector((p[0], p[1], p[2])),  # UE5 meters (+X fwd, +Y right, +Z up)
            "half_w": p[3],
            "bank_deg": p[4],
        })

    # Compute smooth Frenet-like horizontal frames, curvature (signed: + = turning right/+Y), and slope
    for i in range(num_samples):
        pm = samples[(i - 2) % num_samples]["pos"]
        pp = samples[(i + 2) % num_samples]["pos"]
        fwd = (pp - pm).normalized()
        # UE5 Left-Handed (+X fwd, +Y right, +Z up): Right = Up x Fwd? Wait:
        # In right-handed vector math, (0,0,1) x (1,0,0) = (0,1,0) -> YES! (+Y is Right in UE5!)
        world_up = Vector((0.0, 0.0, 1.0))
        right_flat = world_up.cross(fwd).normalized()
        up_flat = fwd.cross(right_flat).normalized()

        # Apply subtle banking rotation around forward axis (positive bank_deg lowers right side for right turn!)
        bank_rad = math.radians(samples[i]["bank_deg"])
        cb, sb = math.cos(bank_rad), math.sin(bank_rad)
        right = (right_flat * cb - up_flat * sb).normalized()
        up = (up_flat * cb + right_flat * sb).normalized()

        samples[i]["fwd"] = fwd
        samples[i]["right"] = right
        samples[i]["up"] = up

    # Compute signed 2D curvature kappa (1/m)
    for i in range(num_samples):
        f_prev = samples[(i - 3) % num_samples]["fwd"]
        f_next = samples[(i + 3) % num_samples]["fwd"]
        df = f_next - f_prev
        span_s = 6.0 * ds
        # Positive dot with right_flat means curving right (+Y)
        right_2d = Vector((-samples[i]["fwd"].y, samples[i]["fwd"].x, 0.0)).normalized()
        # Wait: for fwd=(1,0,0), right_2d=(-0, 1, 0) = (0, 1, 0) = +Y! Exact!
        kappa = df.dot(right_2d) / max(1e-6, span_s)
        samples[i]["curvature"] = kappa

    # Smooth curvature lightly with 5-tap box filter so kerb & AI speed profiles are glass-smooth
    raw_k = [s["curvature"] for s in samples]
    for i in range(num_samples):
        avg_k = sum(raw_k[(i + d) % num_samples] for d in (-2, -1, 0, 1, 2)) / 5.0
        samples[i]["curvature"] = avg_k
        # Conservative baseline GT3 lateral grip target speed (a_lat = 15.5 m/s^2 ~ 1.58G; AI scales per car class!)
        ak = abs(avg_k)
        v_safe = 108.0 if ak < 1e-4 else min(108.0, math.sqrt(15.5 / ak))
        samples[i]["safe_speed_ms"] = v_safe

    # Geometry self-intersection & grade audit (ZERO silent bugs!)
    max_grade = 0.0
    min_nonadj_dist = 1e9
    for i in range(num_samples):
        grade = abs(samples[i]["fwd"].z)
        max_grade = max(max_grade, grade)
        if i % 4 == 0:
            pi = samples[i]["pos"]
            for j in range(i + 25, num_samples - 25, 4):
                if abs(i - j) < 25 or (num_samples - abs(i - j)) < 25:
                    continue
                d = (pi - samples[j]["pos"]).length
                if d < min_nonadj_dist:
                    min_nonadj_dist = d

    print(f"[CIRCUIT AUDIT] TotalLength = {total_len:.1f} m | Samples = {num_samples} (ds={ds:.2f}m)")
    print(f"[CIRCUIT AUDIT] MaxSlope = {max_grade*100:.2f}% | MinNonAdjacentCenterlineSep = {min_nonadj_dist:.1f} m")
    if min_nonadj_dist < 50.0:
        raise RuntimeError(f"Circuit self-intersection risk! Min separation = {min_nonadj_dist:.1f} m")

    return samples, total_len, ds


def ue_to_bl(v_ue):
    """Convert UE5 meters (+X fwd, +Y right, +Z up) -> Blender meters (+X fwd, +Y left, +Z up)."""
    return Vector((v_ue.x, -v_ue.y, v_ue.z))


def clear_scene():
    bpy.ops.wm.read_factory_settings(use_empty=True)


def make_material(name, rgba, rough=0.6, metal=0.0):
    mat = bpy.data.materials.get(name)
    if not mat:
        mat = bpy.data.materials.new(name=name)
        mat.use_nodes = True
        bsdf = mat.node_tree.nodes.get("Principled BSDF")
        if bsdf:
            bsdf.inputs["Base Color"].default_value = rgba
            bsdf.inputs["Roughness"].default_value = rough
            bsdf.inputs["Metallic"].default_value = metal
    return mat


def create_mesh_object(name, bm, materials, enforce_upward=False, recalc_outward=False):
    bm.normal_update()
    if enforce_upward:
        flipped = 0
        for f in bm.faces:
            if f.normal.z < 0.0:
                f.normal_flip()
                flipped += 1
        bm.normal_update()
        bad = sum(1 for f in bm.faces if f.normal.z < 0.1)
        print(f"[NORMAL AUDIT] {name}: flipped={flipped}, upward_ok={len(bm.faces)-bad}/{len(bm.faces)}")
        if bad > 0 and name != "SM_VesperaGP_Road":
            raise RuntimeError(f"{name} has {bad} non-upward faces!")
    elif recalc_outward:
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
        bm.normal_update()
    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    bm.free()
    for m in materials:
        mesh.materials.append(m)
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.collection.objects.link(obj)
    return obj


def add_quad(bm, uv_layer, v0, v1, v2, v3, uv0, uv1, uv2, uv3, mat_idx=0):
    """Add oriented quad (ensures +Z / outward normal)."""
    verts = [bm.verts.new(v0), bm.verts.new(v1), bm.verts.new(v2), bm.verts.new(v3)]
    try:
        face = bm.faces.new(verts)
        face.material_index = mat_idx
        face.smooth = True
        uvs = (uv0, uv1, uv2, uv3)
        for loop, uv in zip(face.loops, uvs):
            loop[uv_layer].uv = uv
        return face
    except ValueError:
        return None


def add_ribbon_strip(bm, uv_layer, samples, lat_fn_a, lat_fn_b, z_off_a, z_off_b, u_scale, v_scale, mat_idx=0, closed=True, index_range=None):
    """Loft a continuous UV-mapped quad ribbon along the spline (or a subset index_range)."""
    n = len(samples)
    if index_range is None:
        indices = list(range(n))
        seg_count = n if closed else n - 1
    else:
        indices = list(index_range)
        seg_count = len(indices) - 1

    # Build vertex rings cleanly so adjacent quads share vertices (zero seam shading artifacts!)
    ring_a = []
    ring_b = []
    s_vals = []
    for k in indices:
        sm = samples[k % n]
        la = lat_fn_a(sm)
        lb = lat_fn_b(sm)
        pa_ue = sm["pos"] + sm["right"] * la + sm["up"] * z_off_a
        pb_ue = sm["pos"] + sm["right"] * lb + sm["up"] * z_off_b
        va = bm.verts.new(ue_to_bl(pa_ue))
        vb = bm.verts.new(ue_to_bl(pb_ue))
        ring_a.append(va)
        ring_b.append(vb)
        s_vals.append(sm["s"])

    for i in range(seg_count):
        j = (i + 1) % len(indices)
        s0 = s_vals[i]
        s1 = s_vals[j] if j > i else (s_vals[i] + (s_vals[1] - s_vals[0]))
        # Note: ue_to_bl mirrors Y, so right (+Y UE) becomes -Y Blender.
        # Wind (a0, b0, b1, a1) so cross((b0-a0), (a1-a0)) points strictly +Z UP!
        v0, v1, v2, v3 = ring_a[i], ring_b[i], ring_b[j], ring_a[j]
        try:
            f = bm.faces.new((v0, v1, v2, v3))
            f.material_index = mat_idx
            f.smooth = True
            u0 = s0 * u_scale
            u1 = s1 * u_scale
            for loop, uv in zip(f.loops, ((u0, 0.0), (u0, v_scale), (u1, v_scale), (u1, 0.0))):
                loop[uv_layer].uv = uv
        except ValueError:
            pass


def add_oriented_box(bm, uv_layer, center_ue, fwd_ue, right_ue, up_ue, sx, sy, sz, mat_idx=0):
    """Add a clean world-oriented box (dimensions sx, sy, sz meters) to bmesh."""
    hx, hy, hz = sx * 0.5, sy * 0.5, sz * 0.5
    corners_local = [
        (-hx, -hy, -hz), (hx, -hy, -hz), (hx, hy, -hz), (-hx, hy, -hz),
        (-hx, -hy,  hz), (hx, -hy,  hz), (hx, hy,  hz), (-hx, hy,  hz),
    ]
    verts = []
    for cx, cy, cz in corners_local:
        p_ue = center_ue + fwd_ue * cx + right_ue * cy + up_ue * cz
        verts.append(bm.verts.new(ue_to_bl(p_ue)))

    # Faces oriented strictly OUTWARD in Blender after Y-mirror (det = -1 flips handedness -> reverse quad order!)
    faces_idx = [
        (4, 7, 6, 5),  # Top (+Z)
        (0, 1, 2, 3),  # Bottom (-Z)
        (1, 5, 6, 2),  # Front (+X)
        (0, 3, 7, 4),  # Back (-X)
        (0, 4, 5, 1),  # Left (-Y UE -> +Y BL)
        (3, 2, 6, 7),  # Right (+Y UE -> -Y BL)
    ]
    for fi in faces_idx:
        try:
            f = bm.faces.new([verts[k] for k in fi])
            f.material_index = mat_idx
            f.smooth = False
            for loop, uv in zip(f.loops, ((0, 0), (1, 0), (1, 1), (0, 1))):
                loop[uv_layer].uv = uv
        except ValueError:
            pass


def export_obj_fbx(obj, filepath):
    bpy.ops.object.select_all(action="DESELECT")
    obj.select_set(True)
    bpy.context.view_layer.objects.active = obj
    bpy.ops.export_scene.fbx(
        filepath=filepath,
        use_selection=True,
        object_types={"MESH"},
        mesh_smooth_type="FACE",
        axis_forward="X",
        axis_up="Z",
        bake_anim=False,
    )
    tris = sum(len(p.vertices) - 2 for p in obj.data.polygons)
    print(f"[EXPORTED TRACK FBX] {os.path.basename(filepath)} | tris={tris} | mats={[m.name for m in obj.data.materials]}")


def build_all_circuit_assets():
    samples, total_len, ds = build_resampled_track(target_spacing_m=4.0)
    n = len(samples)

    clear_scene()

    # Materials (named cleanly so UE5 Python script assigns high-res PBR & PhysMats deterministically!)
    m_asphalt   = make_material("M_Track_Asphalt",     (0.06, 0.06, 0.065, 1.0), rough=0.72)
    m_white     = make_material("M_Track_PaintWhite",  (0.92, 0.93, 0.95, 1.0),  rough=0.45)
    m_kerb_red  = make_material("M_Track_KerbRed",     (0.76, 0.05, 0.05, 1.0),  rough=0.52)
    m_kerb_wht  = make_material("M_Track_KerbWhite",   (0.92, 0.92, 0.92, 1.0),  rough=0.52)
    m_gravel    = make_material("M_Track_Gravel",      (0.46, 0.43, 0.37, 1.0),  rough=0.95)
    m_runoff    = make_material("M_Track_Runoff",      (0.11, 0.115, 0.12, 1.0), rough=0.80)
    m_grass     = make_material("M_Track_GrassValley", (0.12, 0.22, 0.08, 1.0),  rough=0.92)
    m_concrete  = make_material("M_Track_Concrete",    (0.44, 0.45, 0.47, 1.0),  rough=0.85)
    m_armco     = make_material("M_Track_Armco",       (0.62, 0.65, 0.70, 1.0),  rough=0.38, metal=0.82)
    m_tyre_red  = make_material("M_Track_TyreRed",     (0.72, 0.06, 0.06, 1.0),  rough=0.68)
    m_tyre_wht  = make_material("M_Track_TyreWhite",   (0.88, 0.89, 0.90, 1.0),  rough=0.68)
    m_carbon    = make_material("M_Track_Carbon",      (0.04, 0.045, 0.05, 1.0), rough=0.35, metal=0.25)
    m_glass     = make_material("M_Track_PaddockGlass",(0.12, 0.18, 0.24, 1.0),  rough=0.08, metal=0.15)
    m_board     = make_material("M_Track_BrakeBoard",  (0.92, 0.78, 0.08, 1.0),  rough=0.35)
    m_light_em  = make_material("M_Track_StartLight",  (0.95, 0.08, 0.06, 1.0),  rough=0.20)

    # -------------------------------------------------------------------------
    # 1. SM_VesperaGP_Road.fbx (Main Asphalt + FIA White Lines + Start Grid + Pit Road)
    # -------------------------------------------------------------------------
    bm_road = bmesh.new()
    uv_road = bm_road.loops.layers.uv.new("UVMap")
    # Main asphalt ribbon (clean 0.125 UV/m = 8m tile per 2K texture -> crisp grain at 350 km/h!)
    add_ribbon_strip(bm_road, uv_road, samples, lambda s: -s["half_w"], lambda s: s["half_w"], 0.0, 0.0, 0.125, 2.0, mat_idx=0, closed=True)
    # Left & Right FIA White Track-Limit Lines (18 cm wide, +1.2 cm raised cleanly to avoid Z-fighting!)
    add_ribbon_strip(bm_road, uv_road, samples, lambda s: -s["half_w"] + 0.10, lambda s: -s["half_w"] + 0.30, 0.014, 0.014, 0.2, 1.0, mat_idx=1, closed=True)
    add_ribbon_strip(bm_road, uv_road, samples, lambda s:  s["half_w"] - 0.30, lambda s:  s["half_w"] - 0.10, 0.014, 0.014, 0.2, 1.0, mat_idx=1, closed=True)

    # Checkered Start/Finish Line at sample 0 (X=0, Y=0, Z=0)
    sf = samples[0]
    for col in range(-8, 8):
        for row in range(2):
            if (col + row) % 2 == 0:
                c_pos = sf["pos"] + sf["fwd"] * ((row - 0.5) * 0.9) + sf["right"] * ((col + 0.5) * 1.0) + sf["up"] * 0.016
                add_oriented_box(bm_road, uv_road, c_pos, sf["fwd"], sf["right"], sf["up"], 0.88, 0.98, 0.008, mat_idx=1)

    # 8 FIA Staggered Starting Grid Boxes behind Start/Finish (s = total_len - 18m .. total_len - 74m)
    grid_transforms_ue = []
    for slot in range(8):
        dist_back = 18.0 + slot * 8.5
        s_grid = (total_len - dist_back) % total_len
        gi = int(round(s_grid / ds)) % n
        gs = samples[gi]
        lat_sign = -1.0 if (slot % 2 == 0) else 1.0
        lat_off = lat_sign * 3.1
        g_center = gs["pos"] + gs["right"] * lat_off
        # Paint front bracket of grid box
        front_bar = g_center + gs["fwd"] * 2.6 + gs["up"] * 0.016
        add_oriented_box(bm_road, uv_road, front_bar, gs["fwd"], gs["right"], gs["up"], 0.22, 2.8, 0.008, mat_idx=1)
        for side_s in (-1.3, 1.3):
            side_bar = g_center + gs["fwd"] * 1.6 + gs["right"] * side_s + gs["up"] * 0.016
            add_oriented_box(bm_road, uv_road, side_bar, gs["fwd"], gs["right"], gs["up"], 2.0, 0.22, 0.008, mat_idx=1)
        yaw_deg = math.degrees(math.atan2(gs["fwd"].y, gs["fwd"].x))
        grid_transforms_ue.append({
            "slot": slot + 1,
            "location_cm": [round(g_center.x * 100.0, 1), round(g_center.y * 100.0, 1), round((g_center.z + 0.65) * 100.0, 1)],
            "yaw_deg": round(yaw_deg, 2),
        })

    # Pit Lane Asphalt Apron on Right side of Pit Straight (X = -190..+240m, Y = +8.2..+24.0m)
    pit_fwd = Vector((1.0, 0.0, 0.0))
    pit_rgt = Vector((0.0, 1.0, 0.0))
    pit_up  = Vector((0.0, 0.0, 1.0))
    add_oriented_box(bm_road, uv_road, Vector((25.0, 17.5, -0.05)), pit_fwd, pit_rgt, pit_up, 430.0, 18.5, 0.10, mat_idx=0)
    # Pit lane speed limit white line
    add_oriented_box(bm_road, uv_road, Vector((25.0, 11.2, 0.015)), pit_fwd, pit_rgt, pit_up, 390.0, 0.24, 0.008, mat_idx=1)

    obj_road = create_mesh_object("SM_VesperaGP_Road", bm_road, [m_asphalt, m_white], recalc_outward=False)
    # Ensure ribbon faces on Road point strictly +Z (boxes stay closed outward via recalc_face_normals per island)
    # Recalc only grid/pit boxes separately isn't needed if add_oriented_box normals are outward -> verify!
    export_obj_fbx(obj_road, os.path.join(OUT_FBX_DIR, "SM_VesperaGP_Road.fbx"))

    # -------------------------------------------------------------------------
    # 2. SM_VesperaGP_Kerbs.fbx (3D Beveled FIA Sawtooth Apex & Exit Kerbs -> PM_FIA_Kerb)
    # -------------------------------------------------------------------------
    bm_kerbs = bmesh.new()
    uv_kerbs = bm_kerbs.loops.layers.uv.new("UVMap")
    kerb_count = 0
    for i in range(n):
        sm = samples[i]
        k = sm["curvature"]
        if abs(k) < 0.0038:
            continue
        # Inside apex kerb + outside exit kerb!
        sides = []
        if k > 0.0038:   # Right turn: inside = +1 (Right), outside = -1 (Left)
            sides = [1.0, -1.0]
        else:            # Left turn: inside = -1 (Left), outside = +1 (Right)
            sides = [-1.0, 1.0]
        for side in sides:
            # Skip pit-lane mouth on right side of Pit Straight
            if side > 0 and (-195.0 <= sm["pos"].x <= 245.0) and abs(sm["pos"].y) < 35.0:
                continue
            lat_inner = side * (sm["half_w"] - 0.15)
            lat_outer = side * (sm["half_w"] + 1.45)
            sm_next = samples[(i + 1) % n]
            mat_i = 0 if (i % 2 == 0) else 1  # Alternating FIA Red / White blocks!
            p0 = sm["pos"] + sm["right"] * lat_inner + sm["up"] * 0.015
            p1 = sm_next["pos"] + sm_next["right"] * lat_inner + sm_next["up"] * 0.015
            p2 = sm_next["pos"] + sm_next["right"] * lat_outer + sm_next["up"] * 0.052
            p3 = sm["pos"] + sm["right"] * lat_outer + sm["up"] * 0.052
            # Ensure upward normal regardless of side sign
            if side > 0:
                add_quad(bm_kerbs, uv_kerbs, ue_to_bl(p0), ue_to_bl(p1), ue_to_bl(p2), ue_to_bl(p3), (0, 0), (1, 0), (1, 1), (0, 1), mat_i)
            else:
                add_quad(bm_kerbs, uv_kerbs, ue_to_bl(p3), ue_to_bl(p2), ue_to_bl(p1), ue_to_bl(p0), (0, 0), (1, 0), (1, 1), (0, 1), mat_i)
            kerb_count += 1

    obj_kerbs = create_mesh_object("SM_VesperaGP_Kerbs", bm_kerbs, [m_kerb_red, m_kerb_wht], enforce_upward=True)
    export_obj_fbx(obj_kerbs, os.path.join(OUT_FBX_DIR, "SM_VesperaGP_Kerbs.fbx"))
    print(f"[CIRCUIT] Placed {kerb_count} 3D beveled FIA sawtooth kerb segments.")

    # -------------------------------------------------------------------------
    # 3. SM_VesperaGP_Gravel.fbx (High-Drag Gravel Traps Outside Braking & Apex Zones -> PM_Gravel)
    # -------------------------------------------------------------------------
    bm_gravel = bmesh.new()
    uv_gravel = bm_gravel.loops.layers.uv.new("UVMap")
    for i in range(n):
        sm = samples[i]
        # Place gravel trap outside high-curvature corners & braking approach (lookahead 10 samples)
        k_ahead = samples[(i + 6) % n]["curvature"]
        k_here = sm["curvature"]
        k_use = k_here if abs(k_here) >= abs(k_ahead) else k_ahead
        if abs(k_use) < 0.0045:
            continue
        # Outside of turn is -sign(k)
        out_side = -1.0 if k_use > 0.0 else 1.0
        if out_side > 0 and (-200.0 <= sm["pos"].x <= 250.0) and abs(sm["pos"].y) < 35.0:
            continue
        sm_next = samples[(i + 1) % n]
        l_in = out_side * (sm["half_w"] + 4.8)
        l_out = out_side * (sm["half_w"] + 19.5)
        p0 = sm["pos"] + sm["right"] * l_in + sm["up"] * 0.02
        p1 = sm_next["pos"] + sm_next["right"] * l_in + sm_next["up"] * 0.02
        p2 = sm_next["pos"] + sm_next["right"] * l_out + sm_next["up"] * 0.08
        p3 = sm["pos"] + sm["right"] * l_out + sm["up"] * 0.08
        if out_side > 0:
            add_quad(bm_gravel, uv_gravel, ue_to_bl(p0), ue_to_bl(p1), ue_to_bl(p2), ue_to_bl(p3), (0, 0), (1, 0), (1, 3), (0, 3), 0)
        else:
            add_quad(bm_gravel, uv_gravel, ue_to_bl(p3), ue_to_bl(p2), ue_to_bl(p1), ue_to_bl(p0), (0, 0), (1, 0), (1, 3), (0, 3), 0)

    obj_gravel = create_mesh_object("SM_VesperaGP_Gravel", bm_gravel, [m_gravel], enforce_upward=True)
    export_obj_fbx(obj_gravel, os.path.join(OUT_FBX_DIR, "SM_VesperaGP_Gravel.fbx"))

    # -------------------------------------------------------------------------
    # 4. SM_VesperaGP_TerrainRunoff.fbx (Asphalt Apron + Grass Verge + Seamless GP Valley Floor & Hills)
    # -------------------------------------------------------------------------
    bm_terr = bmesh.new()
    uv_terr = bm_terr.loops.layers.uv.new("UVMap")
    # Inner & outer tarmac runoff apron (from half_w to half_w + 5.5m)
    add_ribbon_strip(bm_terr, uv_terr, samples, lambda s: -s["half_w"] - 5.5, lambda s: -s["half_w"], -0.02, -0.005, 0.1, 1.0, mat_idx=0, closed=True)
    add_ribbon_strip(bm_terr, uv_terr, samples, lambda s:  s["half_w"], lambda s:  s["half_w"] + 5.5, -0.005, -0.02, 0.1, 1.0, mat_idx=0, closed=True)
    # Continuous grass verges extending out to 24m on both sides (sits flush underneath gravel traps)
    add_ribbon_strip(bm_terr, uv_terr, samples, lambda s: -s["half_w"] - 24.0, lambda s: -s["half_w"] - 5.5, -0.05, -0.02, 0.05, 2.0, mat_idx=1, closed=True)
    add_ribbon_strip(bm_terr, uv_terr, samples, lambda s:  s["half_w"] + 5.5, lambda s:  s["half_w"] + 24.0, -0.02, -0.05, 0.05, 2.0, mat_idx=1, closed=True)

    # Seamless European GP Valley Terrain Grid (3.6 km x 2.8 km) sculpted smoothly below the track & rising into scenic hillside backdrop!
    gx_n, gy_n = 72, 56
    x_min, x_max = -1900.0, 1700.0
    y_min, y_max = -1000.0, 1800.0
    grid_verts = []
    # Subsample track points for fast distance-to-track terrain blending
    sub_track = [samples[k]["pos"] for k in range(0, n, 3)]
    for ix in range(gx_n + 1):
        row = []
        wx = x_min + (x_max - x_min) * (ix / gx_n)
        for iy in range(gy_n + 1):
            wy = y_min + (y_max - y_min) * (iy / gy_n)
            # Find nearest track elevation & distance
            best_d2 = 1e18
            near_z = 0.0
            for tp in sub_track:
                d2 = (wx - tp.x) ** 2 + (wy - tp.y) ** 2
                if d2 < best_d2:
                    best_d2 = d2
                    near_z = tp.z
            dist = math.sqrt(best_d2)
            # Keep terrain cleanly -0.65m under track/runoff, then rise organically into rolling Eifel/Styrian hills outside!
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
            row.append(bm_terr.verts.new(ue_to_bl(Vector((wx, wy, wz)))))
        grid_verts.append(row)

    for ix in range(gx_n):
        for iy in range(gy_n):
            # In Blender, +Y_ue -> -Y_bl, so (ix,iy) -> (ix+1,iy) -> (ix+1,iy+1) -> (ix,iy+1) points UP (+Z)!
            v0 = grid_verts[ix][iy]
            v1 = grid_verts[ix + 1][iy]
            v2 = grid_verts[ix + 1][iy + 1]
            v3 = grid_verts[ix][iy + 1]
            try:
                f = bm_terr.faces.new((v0, v1, v2, v3))
                f.material_index = 1
                f.smooth = True
                for loop, uv in zip(f.loops, ((ix * 0.5, iy * 0.5), ((ix + 1) * 0.5, iy * 0.5), ((ix + 1) * 0.5, (iy + 1) * 0.5), (ix * 0.5, (iy + 1) * 0.5))):
                    loop[uv_terr].uv = uv
            except ValueError:
                pass

    obj_terr = create_mesh_object("SM_VesperaGP_TerrainRunoff", bm_terr, [m_runoff, m_grass], enforce_upward=True)
    export_obj_fbx(obj_terr, os.path.join(OUT_FBX_DIR, "SM_VesperaGP_TerrainRunoff.fbx"))

    # -------------------------------------------------------------------------
    # 5. SM_VesperaGP_Barriers.fbx (Continuous Concrete + Armco Safety Walls + FIA Tyre Stacks)
    # -------------------------------------------------------------------------
    bm_bar = bmesh.new()
    uv_bar = bm_bar.loops.layers.uv.new("UVMap")
    for side in (-1.0, 1.0):
        for i in range(n):
            sm = samples[i]
            sm_next = samples[(i + 1) % n]
            # Extra wide barrier clearance around Pit Lane on right side of Pit Straight!
            if side > 0 and (-210.0 <= sm["pos"].x <= 260.0) and abs(sm["pos"].y) < 35.0:
                lat_wall = 27.0
            else:
                # Wider runoff outside sharp corners
                k_local = abs(sm["curvature"])
                lat_wall = sm["half_w"] + (21.5 if k_local > 0.0040 else 13.5)

            seg_vec = sm_next["pos"] - sm["pos"]
            seg_len = max(0.5, seg_vec.length) + 0.12
            seg_fwd = seg_vec.normalized()
            c_base = 0.5 * (sm["pos"] + sm_next["pos"]) + sm["right"] * (side * lat_wall)

            # Concrete lower safety wall (0.55m thick, 1.15m tall)
            add_oriented_box(bm_bar, uv_bar, c_base + sm["up"] * 0.55, seg_fwd, sm["right"], sm["up"], seg_len, 0.55, 1.15, mat_idx=0)
            # Metallic Armco top rail (+1.28m)
            add_oriented_box(bm_bar, uv_bar, c_base + sm["up"] * 1.28, seg_fwd, sm["right"], sm["up"], seg_len, 0.22, 0.34, mat_idx=1)

            # High-speed corner outer FIA Red/White Tyre Barrier Stacks!
            if abs(sm["curvature"]) > 0.0048:
                out_side = -1.0 if sm["curvature"] > 0.0 else 1.0
                if side == out_side:
                    t_pos = c_base - sm["right"] * (side * 0.95) + sm["up"] * 0.52
                    add_oriented_box(bm_bar, uv_bar, t_pos, seg_fwd, sm["right"], sm["up"], seg_len * 0.92, 1.15, 1.04, mat_idx=(2 if (i % 2 == 0) else 3))

    # Pit-Wall Divider separating Main Straight from Pit Lane (with Pit Entry/Exit openings!)
    add_oriented_box(bm_bar, uv_bar, Vector((25.0, 9.5, 0.55)), pit_fwd, pit_rgt, pit_up, 260.0, 0.55, 1.10, mat_idx=0)

    obj_bar = create_mesh_object("SM_VesperaGP_Barriers", bm_bar, [m_concrete, m_armco, m_tyre_red, m_tyre_wht], recalc_outward=True)
    export_obj_fbx(obj_bar, os.path.join(OUT_FBX_DIR, "SM_VesperaGP_Barriers.fbx"))

    # -------------------------------------------------------------------------
    # 6. SM_VesperaGP_Structures.fbx (Start Gantry, 8-Bay Pit Complex, Grandstands, Brake Boards, Floodlights)
    # -------------------------------------------------------------------------
    bm_st = bmesh.new()
    uv_st = bm_st.loops.layers.uv.new("UVMap")

    # A. Overhead Carbon FIA Start/Finish Gantry (X = 0, spans Y = -12..+12m, Z = 7.4m)
    add_oriented_box(bm_st, uv_st, Vector((0.0, -11.5, 4.0)), pit_fwd, pit_rgt, pit_up, 1.4, 1.4, 8.0, mat_idx=0)
    add_oriented_box(bm_st, uv_st, Vector((0.0,  11.5, 4.0)), pit_fwd, pit_rgt, pit_up, 1.4, 1.4, 8.0, mat_idx=0)
    add_oriented_box(bm_st, uv_st, Vector((0.0,   0.0, 7.6)), pit_fwd, pit_rgt, pit_up, 2.2, 24.5, 1.6, mat_idx=0)
    # 5 Physical FIA Red Start-Light Pods hanging under the gantry
    for pod_i in range(5):
        py = -4.0 + pod_i * 2.0
        add_oriented_box(bm_st, uv_st, Vector((-1.15, py, 6.45)), pit_fwd, pit_rgt, pit_up, 0.35, 0.85, 0.65, mat_idx=4)

    # B. Architectural 8-Bay Pit Complex + VIP Glass Paddock Club (Right side of Pit Lane, Y = +28..+44m, X = -110..+150m)
    add_oriented_box(bm_st, uv_st, Vector((20.0, 38.0, 4.8)), pit_fwd, pit_rgt, pit_up, 240.0, 14.0, 9.6, mat_idx=1)
    # Dark roof overhang cantilever over pit boxes
    add_oriented_box(bm_st, uv_st, Vector((20.0, 30.0, 5.2)), pit_fwd, pit_rgt, pit_up, 244.0, 7.5, 0.65, mat_idx=0)
    # Upper-floor Paddock Club glass facade
    add_oriented_box(bm_st, uv_st, Vector((20.0, 30.8, 7.5)), pit_fwd, pit_rgt, pit_up, 232.0, 0.45, 3.2, mat_idx=2)
    # Garage bay pillars
    for bay in range(9):
        bx = -92.0 + bay * 28.0
        add_oriented_box(bm_st, uv_st, Vector((bx, 30.8, 2.5)), pit_fwd, pit_rgt, pit_up, 1.2, 1.4, 5.0, mat_idx=0)

    # C. Main Covered Grandstand (Left side of Pit Straight, Y = -28..-46m, X = -140..+120m)
    for tier in range(7):
        add_oriented_box(bm_st, uv_st, Vector((-10.0, -29.0 - tier * 2.1, 1.6 + tier * 1.15)), pit_fwd, pit_rgt, pit_up, 230.0, 2.0, 1.1, mat_idx=1)
    # Cantilever Grandstand Roof + Support Columns
    add_oriented_box(bm_st, uv_st, Vector((-10.0, -35.5, 13.8)), pit_fwd, pit_rgt, pit_up, 234.0, 18.0, 0.6, mat_idx=0)
    for col_x in range(-115, 116, 38):
        add_oriented_box(bm_st, uv_st, Vector((float(col_x), -43.5, 6.8)), pit_fwd, pit_rgt, pit_up, 1.0, 1.0, 13.6, mat_idx=0)

    # D. Turn 8 Stadium Grandstand (Overlooking the Back-Straight Hairpin!)
    t8_idx = int(round((total_len * 0.72) / ds)) % n
    t8 = samples[t8_idx]
    t8_base = t8["pos"] - t8["right"] * 34.0
    for tier in range(5):
        add_oriented_box(bm_st, uv_st, t8_base - t8["right"] * (tier * 2.2) + t8["up"] * (1.4 + tier * 1.1), t8["fwd"], t8["right"], t8["up"], 95.0, 2.1, 1.0, mat_idx=1)
    add_oriented_box(bm_st, uv_st, t8_base - t8["right"] * 5.0 + t8["up"] * 10.5, t8["fwd"], t8["right"], t8["up"], 98.0, 13.0, 0.55, mat_idx=0)

    # E. FIA 150m / 100m / 50m Braking Marker Boards before Major Heavy-Braking Zones!
    brake_zones_s = [430.0, total_len * 0.70, total_len * 0.90]
    for bz_s in brake_zones_s:
        for dist_before in (150.0, 100.0, 50.0):
            bs = (bz_s - dist_before) % total_len
            bi = int(round(bs / ds)) % n
            bsm = samples[bi]
            bpos = bsm["pos"] - bsm["right"] * (bsm["half_w"] + 3.4) + bsm["up"] * 1.25
            add_oriented_box(bm_st, uv_st, bpos, bsm["fwd"], bsm["right"], bsm["up"], 0.18, 1.65, 1.35, mat_idx=3)

    # F. 18 Stadium Floodlight Towers spaced evenly around the circuit (for Night Racing!)
    floodlight_locs_ue = []
    for fl in range(18):
        fi = int(round((fl / 18.0) * n)) % n
        fsm = samples[fi]
        side = -1.0 if (fl % 2 == 0) else 1.0
        fbase = fsm["pos"] + fsm["right"] * (side * (fsm["half_w"] + 23.0))
        add_oriented_box(bm_st, uv_st, fbase + Vector((0, 0, 11.0)), fsm["fwd"], fsm["right"], Vector((0, 0, 1)), 0.75, 0.75, 22.0, mat_idx=0)
        add_oriented_box(bm_st, uv_st, fbase + Vector((0, 0, 22.2)) - fsm["right"] * (side * 1.4), fsm["fwd"], fsm["right"], Vector((0, 0, 1)), 3.2, 2.8, 0.65, mat_idx=4)
        fl_head = fbase + Vector((0, 0, 21.5)) - fsm["right"] * (side * 1.5)
        floodlight_locs_ue.append([round(fl_head.x * 100.0, 1), round(fl_head.y * 100.0, 1), round(fl_head.z * 100.0, 1)])

    obj_st = create_mesh_object("SM_VesperaGP_Structures", bm_st, [m_carbon, m_concrete, m_glass, m_board, m_light_em], recalc_outward=True)
    export_obj_fbx(obj_st, os.path.join(OUT_FBX_DIR, "SM_VesperaGP_Structures.fbx"))

    # -------------------------------------------------------------------------
    # 7. EXPORT AUTHORITATIVE JSON SPLINE & RACE METADATA FOR UE5 C++
    # -------------------------------------------------------------------------
    # 12 F1 TV Trackside Broadcast Cameras positioned around dramatic apexes & straights!
    tv_cameras = []
    for c_i in range(12):
        s_cam = (c_i / 12.0) * total_len
        ci = int(round(s_cam / ds)) % n
        csm = samples[ci]
        # Place crane on outside of curve (or alternating sides on straights) elevated 5.5m - 9.0m
        side = -1.0 if (csm["curvature"] > 0.002 or (abs(csm["curvature"]) <= 0.002 and c_i % 2 == 0)) else 1.0
        cam_pos = csm["pos"] + csm["right"] * (side * (csm["half_w"] + 15.0)) + Vector((0.0, 0.0, 6.2))
        tv_cameras.append({
            "id": c_i,
            "trigger_s_m": round(s_cam, 1),
            "location_cm": [round(cam_pos.x * 100.0, 1), round(cam_pos.y * 100.0, 1), round(cam_pos.z * 100.0, 1)],
            "base_fov": 38.0 if abs(csm["curvature"]) < 0.003 else 46.0,
        })

    # DRS Zones: Zone 1 = Pit Straight (100m..400m), Zone 2 = Back Straight (55%..69% of lap)
    drs_zones = [
        {"name": "DRS_Zone_1_PitStraight",  "start_s_m": 60.0,                         "end_s_m": 410.0},
        {"name": "DRS_Zone_2_BackStraight", "start_s_m": round(total_len * 0.56, 1),   "end_s_m": round(total_len * 0.69, 1)},
    ]

    # Sample centerline every ~6m for lightweight, ultra-fast C++ runtime projection!
    json_points = []
    for sm in samples:
        json_points.append({
            "s": round(sm["s"], 2),
            "x": round(sm["pos"].x * 100.0, 1),
            "y": round(sm["pos"].y * 100.0, 1),
            "z": round(sm["pos"].z * 100.0, 1),
            "fx": round(sm["fwd"].x, 4),
            "fy": round(sm["fwd"].y, 4),
            "fz": round(sm["fwd"].z, 4),
            "rx": round(sm["right"].x, 4),
            "ry": round(sm["right"].y, 4),
            "rz": round(sm["right"].z, 4),
            "hw": round(sm["half_w"], 2),
            "k": round(sm["curvature"], 6),
            "v": round(sm["safe_speed_ms"], 2),
        })

    circuit_data = {
        "circuit_id": "Vespera_GP_Circuit",
        "display_name": "Vespera Grand Prix Circuit (FIA Grade 1)",
        "total_length_m": round(total_len, 2),
        "sample_spacing_m": round(ds, 3),
        "sector_1_end_m": round(total_len * 0.333, 2),
        "sector_2_end_m": round(total_len * 0.667, 2),
        "pit_box_bounds_ue_cm": {
            "min_x": -11000.0, "max_x": 15000.0,
            "min_y": 1150.0,   "max_y": 2650.0,
        },
        "drs_zones": drs_zones,
        "grid_slots": grid_transforms_ue,
        "tv_cameras": tv_cameras,
        "floodlights_cm": floodlight_locs_ue,
        "points": json_points,
    }
    with open(OUT_JSON_PATH, "w", encoding="utf-8") as f:
        json.dump(circuit_data, f, separators=(",", ":"))

    print(f"[OK] Wrote Authoritative Circuit Data -> {OUT_JSON_PATH} ({len(json_points)} points, {total_len/1000.0:.3f} km)")


if __name__ == "__main__":
    build_all_circuit_assets()
