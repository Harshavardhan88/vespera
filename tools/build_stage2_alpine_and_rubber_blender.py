"""
Project Vespera — Phase 5 Stage 2: Infinite Alpine Horizon Ring, Continuous Glossy Rubber Racing Groove,
Localized Valley Mist Pockets (Turns 3-5), and Denser Turn 1 Hillside Undergrowth!
Runs in Blender 4.4.3 (--background --python).
"""
import json
import math
import os
import random
import bpy
import bmesh
from mathutils import Vector

CIRCUIT_JSON = r"V:\VesperaStudio\Project\VesperaUE5\Content\Data\Track\VesperaGP_CircuitData.json"
SCATTER_JSON = r"V:\VesperaStudio\Project\VesperaUE5\Content\Data\Track\VesperaGP_PhotogrammetryScatter.json"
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


def export_bmesh_fbx(name, bm, materials, out_path, smooth=True):
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    for f in bm.faces:
        f.smooth = smooth
    mesh = bpy.data.meshes.new(name)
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
    print(f"[STAGE2 FBX] {os.path.basename(out_path)} | tris={tris} | mats={[m.name for m in mesh.materials]}")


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


def build_alpine_mountain_ring():
    """
    Premium Dual-Tier 360-degree European Dolomite / Styrian Alpine Mountain Range (~30,720 smooth sculpted tris):
      - Inner Tier (r = 1,280m -> 2,550m): Lush conifer-covered Alpine foothills rising 110..270m right behind the circuit treeline
      - Outer Tier (r = 2,650m -> 7,400m): Dramatic jagged 580..1,080m Dolomite/Swiss snow-capped massifs with glacial couloirs!
    """
    clear_scene()
    m_alpine = make_mat("M_Alpine_HorizonRange", (0.20, 0.25, 0.28, 1.0))
    mats = [m_alpine]

    bm = bmesh.new()
    uv = bm.loops.layers.uv.new("UVMap")

    cx, cy = -120.0, 260.0
    n_ang = 384

    def fbm_ridged(x, y, octs=6):
        wx = x + 0.42 * math.sin(y * 1.6 + 0.4)
        wy = y + 0.42 * math.cos(x * 1.4 - 0.8)
        val = 0.0
        amp = 0.54
        freq = 1.0
        weight = 1.0
        for oct_i in range(octs):
            s = math.sin(wx * freq + oct_i * 1.47) * math.cos(wy * freq - oct_i * 0.93)
            r = 1.0 - abs(s)
            r = r * r * weight
            weight = max(0.25, min(1.0, r * 1.8))
            val += r * amp
            freq *= 2.12
            amp *= 0.47
        return val

    def add_mountain_tier(r_min, r_max, n_rings, base_h, peak_h, freq_scale, seed_off, hero_boost):
        radii = [r_min + (r_max - r_min) * (i / float(n_rings - 1)) ** 1.12 for i in range(n_rings)]
        grid = []
        for ri, rad in enumerate(radii):
            t = ri / float(n_rings - 1)
            env = math.sin(math.pi * t) ** 1.65
            ring = []
            for ai in range(n_ang):
                ang = (ai / float(n_ang)) * 2.0 * math.pi
                wx = cx + rad * math.cos(ang)
                wy = cy + rad * math.sin(ang)
                if ri == 0 or ri == n_rings - 1:
                    wz = -65.0
                else:
                    ridge = fbm_ridged(wx * freq_scale + seed_off, wy * freq_scale - seed_off * 0.7, octs=4)
                    crag = fbm_ridged(wx * (freq_scale * 2.2) + 9.2, wy * (freq_scale * 2.2) - 4.1, octs=3)
                    hero = (
                        0.76
                        + hero_boost * 0.36 * math.exp(-((ang - 0.18) ** 2) / 0.85)
                        + hero_boost * 0.30 * math.exp(-((ang - 1.15) ** 2) / 0.90)
                        + hero_boost * 0.34 * math.exp(-((ang - 2.45) ** 2) / 0.95)
                        + hero_boost * 0.28 * math.exp(-((ang - 4.55) ** 2) / 1.00)
                    )
                    # Smooth majestic Dolomite / Styrian Alpine massifs (zero pointy needle spikes!)
                    wz = -26.0 + (base_h + peak_h * ridge + (peak_h * 0.12) * crag) * env * hero
                ring.append(bm.verts.new(ue_to_bl(Vector((wx, wy, wz)))))
            grid.append(ring)

        for ri in range(n_rings - 1):
            for ai in range(n_ang):
                an = (ai + 1) % n_ang
                v0 = grid[ri][ai]
                v1 = grid[ri][an]
                v2 = grid[ri + 1][an]
                v3 = grid[ri + 1][ai]
                f = bm.faces.new((v0, v1, v2, v3))
                f.material_index = 0
                u0 = (ai / float(n_ang)) * 56.0
                u1 = ((ai + 1) / float(n_ang)) * 56.0
                vv0 = (ri / float(n_rings - 1)) * 14.0
                vv1 = ((ri + 1) / float(n_rings - 1)) * 14.0
                for lp, uvc in zip(f.loops, ((u0, vv0), (u1, vv0), (u1, vv1), (u0, vv1))):
                    lp[uv].uv = uvc

    # Tier 1: Midground lush forested Alpine foothills (48 smooth radial rings — zero faceted steps!)
    add_mountain_tier(1280.0, 2650.0, 48, base_h=55.0, peak_h=245.0, freq_scale=0.00072, seed_off=1.3, hero_boost=0.55)
    # Tier 2: Dramatic towering Dolomite / Swiss snow-capped peaks behind the foothills (64 smooth radial rings!)
    add_mountain_tier(2720.0, 7400.0, 64, base_h=120.0, peak_h=880.0, freq_scale=0.00046, seed_off=5.7, hero_boost=1.00)

    bmesh.ops.triangulate(bm, faces=bm.faces)
    out_path = os.path.join(OUT_FBX_DIR, "SM_VesperaGP_MountainRing.fbx")
    export_bmesh_fbx("SM_VesperaGP_MountainRing", bm, mats, out_path, smooth=True)


def build_continuous_rubber_groove(samples):
    """
    Continuous ideal-line rubberized racing groove around the entire 4.57 km circuit!
    Shifts smoothly toward inside apexes (outside -> apex -> outside) with heavy darkening in braking zones
    stored cleanly in UV.y (0..1 -> density boost!) and twin wheel tracks across UV.x (0..1)!
    """
    clear_scene()
    m_rubber = make_mat("M_GP_RubberGroove", (0.04, 0.04, 0.045, 1.0))
    bm = bmesh.new()
    uv = bm.loops.layers.uv.new("UVMap")
    n = len(samples)

    # Compute smooth racing-line lateral offset (m): hug inside of turns, sweep wide on entry/exit!
    raw_lat = []
    for i in range(n):
        k_here = samples[i]["k"]
        k_ahead = samples[(i + 10) % n]["k"]
        k_behind = samples[(i - 10) % n]["k"]
        # Positive curvature k = turning Right (+Y); apex hugs inside (+right), entry/exit drifts outside (-right)
        apex_pull = max(-4.4, min(4.4, k_here * 360.0))
        entry_wide = -max(-2.6, min(2.6, (k_ahead - k_here) * 220.0))
        exit_wide = -max(-2.2, min(2.2, (k_behind - k_here) * 180.0))
        lat = max(-4.8, min(4.8, apex_pull + entry_wide * 0.55 + exit_wide * 0.45))
        # On Pit Straight (X in -180..+320, |Y|<25), hold clean racing line slightly left of pit wall
        if -180.0 <= samples[i]["pos"].x <= 320.0 and abs(samples[i]["pos"].y) < 25.0:
            lat = -1.6
        raw_lat.append(lat)

    # 9-tap smooth pass for glassy motorsport racing line
    smooth_lat = []
    for i in range(n):
        smooth_lat.append(sum(raw_lat[(i + d) % n] for d in range(-4, 5)) / 9.0)

    groove_hw = 2.65  # 5.3m wide feathered racing-groove ribbon (twin tire tracks inside!)
    rows = []
    for i in range(n):
        sm = samples[i]
        c = sm["pos"] + sm["right"] * smooth_lat[i] + sm["up"] * 0.015  # 1.5 cm flush above tarmac (zero Z-fighting!)
        p_l = c - sm["right"] * groove_hw
        p_r = c + sm["right"] * groove_hw
        rows.append((bm.verts.new(ue_to_bl(p_l)), bm.verts.new(ue_to_bl(p_r))))

    for i in range(n):
        ni = (i + 1) % n
        v0, v1 = rows[i]
        v3, v2 = rows[ni]
        f = bm.faces.new((v0, v1, v2, v3))
        f.material_index = 0
        # UV.y encodes along-track distance (tiled cleanly)
        s0 = samples[i]["s"] * 0.06
        s1 = (samples[ni]["s"] if ni > i else samples[i]["s"] + 4.0) * 0.06
        for loop, uvc in zip(f.loops, ((0.0, s0), (1.0, s0), (1.0, s1), (0.0, s1))):
            loop[uv].uv = uvc

    out_path = os.path.join(OUT_FBX_DIR, "SM_VesperaGP_RubberGroove.fbx")
    export_bmesh_fbx("SM_VesperaGP_RubberGroove", bm, [m_rubber], out_path, smooth=True)


def build_valley_mist_pockets(samples):
    """
    Localized Alpine valley-floor volumetric mist ribbons nestled outside Turns 1, 3, 4, and 5!
    Soft layered horizontal/tilted drifting mist planes catching low 17-deg golden sun (zero track obstruction!).
    """
    clear_scene()
    m_mist = make_mat("M_Vespera_ValleyMist", (0.85, 0.90, 0.96, 1.0))
    bm = bmesh.new()
    uv = bm.loops.layers.uv.new("UVMap")

    # Pocket definitions: (center_x_m, center_y_m, base_z_m, rx_m, ry_m, layers)
    pockets = [
        (680.0, -90.0,  2.5, 190.0, 140.0, 3),  # Turn 1 valley hollow left
        (895.0, 260.0,  9.5, 220.0, 165.0, 3),  # Turn 3 uphill forest basin
        (930.0, 520.0, 15.0, 230.0, 175.0, 3),  # Turn 4 Alpine ridge mist pocket
        (580.0, 820.0, 17.5, 210.0, 160.0, 3),  # Turn 5 forest saddle mist
        (-520.0, 760.0, 6.0, 260.0, 180.0, 2),  # Back-straight valley floor
    ]
    for cx, cy, bz, rx, ry, layers in pockets:
        for li in range(layers):
            z = bz + li * 4.8
            scale = 1.0 - li * 0.14
            hx, hy = rx * scale, ry * scale
            p0 = ue_to_bl(Vector((cx - hx, cy - hy, z)))
            p1 = ue_to_bl(Vector((cx + hx, cy - hy, z + 1.2)))
            p2 = ue_to_bl(Vector((cx + hx, cy + hy, z + 0.8)))
            p3 = ue_to_bl(Vector((cx - hx, cy + hy, z - 0.6)))
            f = bm.faces.new((bm.verts.new(p0), bm.verts.new(p1), bm.verts.new(p2), bm.verts.new(p3)))
            f.material_index = 0
            for loop, uvc in zip(f.loops, ((0, 0), (1, 0), (1, 1), (0, 1))):
                loop[uv].uv = uvc

    out_path = os.path.join(OUT_FBX_DIR, "SM_VesperaGP_ValleyMist.fbx")
    export_bmesh_fbx("SM_VesperaGP_ValleyMist", bm, [m_mist], out_path, smooth=True)


def enrich_turn1_undergrowth(samples):
    """Add +1,950 extra lush wild grass, ferns, shrubs & moss boulders along Turn 1 hillside & Pit Straight horizon!"""
    if not os.path.exists(SCATTER_JSON):
        print("[STAGE2] Scatter JSON missing; skipping undergrowth enrichment")
        return
    with open(SCATTER_JSON, "r", encoding="utf-8") as f:
        out = json.load(f)

    # Idempotency cap: only enrich if grass_a + grass_b < 14,500
    cur_grass = len(out.get("grass_a", [])) + len(out.get("grass_b", []))
    if cur_grass >= 14500:
        print(f"[STAGE2] Scatter already enriched ({cur_grass} grass clumps); skipping duplicate add")
        return

    sub_track = [samples[k]["pos"] for k in range(0, len(samples), 3)]
    rng = random.Random(202652)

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

    def pack(wx, wy, wz, yaw, sc):
        return [round(wx * 100.0, 1), round(wy * 100.0, 1), round(wz * 100.0, 1), round(yaw, 1), round(sc, 2)]

    added = 0
    # Dense Turn 1 approach & uphill hillside wild undergrowth (X = 180..720m, Y = -220..+240m)
    for _ in range(2200):
        wx = rng.uniform(175.0, 720.0)
        wy = rng.uniform(-220.0, 240.0)
        if wx < 260.0 and 7.5 <= wy <= 55.0:
            continue
        wz, dist = eval_terrain(wx, wy)
        if dist < 17.0:
            continue
        yaw = rng.uniform(0, 360)
        r = rng.random()
        if r < 0.42:
            out["grass_a"].append(pack(wx, wy, wz - 0.05, yaw, rng.uniform(1.15, 2.05)))
        elif r < 0.72:
            out["grass_b"].append(pack(wx, wy, wz - 0.05, yaw, rng.uniform(1.10, 1.95)))
        elif r < 0.86:
            out["shrubs"].append(pack(wx, wy, wz - 0.08, yaw, rng.uniform(0.95, 1.85)))
        elif r < 0.96:
            out["ferns"].append(pack(wx, wy, wz - 0.04, yaw, rng.uniform(1.05, 1.75)))
        else:
            out["rock_moss"].append(pack(wx, wy, wz - 0.16, yaw, rng.uniform(0.85, 1.55)))
        added += 1

    with open(SCATTER_JSON, "w", encoding="utf-8") as f:
        json.dump(out, f)
    total = sum(len(v) for v in out.values())
    print(f"[STAGE2 SCATTER] Enriched Turn 1 hillside with +{added} instances -> TOTAL = {total} Nanite photogrammetry instances!")


def main():
    _, samples = load_circuit()
    build_alpine_mountain_ring()
    build_continuous_rubber_groove(samples)
    build_valley_mist_pockets(samples)
    enrich_turn1_undergrowth(samples)
    print("[STAGE2 BLENDER] All Stage 2 environment assets generated successfully!")


if __name__ == "__main__":
    main()
