"""
Project Vespera — Phase 5 Stage 5: Interactive 3D Factory Setup Pad & Direct-Mount Axle-Hub Dynamometer (Blender 4.4.3).
Builds precision-engineered motorsport garage equipment centered at origin (0,0,0) so UE5 spawns it cleanly inside
Pit Bay 0 (X=-7800cm, Y=+3040cm, Z=0cm, Yaw=-90 deg facing Pit Lane for seamless Garage -> Pit Lane -> Track rollout!):
  1. SM_Vespera_SetupScalePad.fbx   (Sealed epoxy factory floor slab + 4 flush billet-aluminum electronic load-cell scale pads
                                     + safety striping + pit-wall corner-weight display console & workbench!)
  2. SM_Vespera_LaserAlignment.fbx  (4 anodized billet alignment stands + crisp glowing red optical laser ride-height & camber/toe beams!)
  3. SM_Vespera_AxleDynoPods.fbx    (Twin Dynapack-style Direct-Mount Axle-Hub Dynamometer pods + armored hydraulic umbilicals + dyno cooling fan!)
"""
import math
import os
import bpy
import bmesh
from mathutils import Vector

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


def add_box(bm, uv, center_ue, lx, ly, lz, mat_idx=0):
    hx, hy, hz = lx * 0.5, ly * 0.5, lz * 0.5
    pts = [
        center_ue + Vector((sx * hx, sy * hy, sz * hz))
        for sx in (-1.0, 1.0)
        for sy in (-1.0, 1.0)
        for sz in (-1.0, 1.0)
    ]
    verts = [bm.verts.new(ue_to_bl(c)) for c in pts]
    for fidx in ((0, 2, 3, 1), (4, 5, 7, 6), (0, 1, 5, 4), (2, 6, 7, 3), (0, 4, 6, 2), (1, 3, 7, 5)):
        try:
            f = bm.faces.new(tuple(verts[k] for k in fidx))
            f.material_index = mat_idx
            for lp, uvc in zip(f.loops, ((0, 0), (1, 0), (1, 1), (0, 1))):
                lp[uv].uv = uvc
        except ValueError:
            pass


def add_cyl_y(bm, uv, center_ue, radius, length_y, segs, mat_idx=0):
    """Cylinder aligned along Y-axis (wheel hub / axle shaft axis!)."""
    c_bl = ue_to_bl(center_ue)
    left = [bm.verts.new(c_bl + Vector((math.cos(2*math.pi*i/segs)*radius, -length_y*0.5, math.sin(2*math.pi*i/segs)*radius))) for i in range(segs)]
    right = [bm.verts.new(c_bl + Vector((math.cos(2*math.pi*i/segs)*radius,  length_y*0.5, math.sin(2*math.pi*i/segs)*radius))) for i in range(segs)]
    for i in range(segs):
        j = (i + 1) % segs
        f = bm.faces.new((left[i], left[j], right[j], right[i]))
        f.material_index = mat_idx
        f.smooth = True
        for lp, uvc in zip(f.loops, ((0, 0), (1, 0), (1, 1), (0, 1))):
            lp[uv].uv = uvc
    for cap in (tuple(reversed(left)), tuple(right)):
        fc = bm.faces.new(cap)
        fc.material_index = mat_idx
        for lp in fc.loops:
            lp[uv].uv = (0.5, 0.5)


def export_fbx(name, bm, mats):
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
    out_path = os.path.join(OUT_FBX_DIR, f"{name}.fbx")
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
    print(f"[STAGE5 FBX] {name}.fbx | tris={tris} | mats={[m.name for m in mesh.materials]}")


def build_setup_scale_pad():
    """Flush 4-Corner Billet Aluminum Electronic Load-Cell Scale Pad + Epoxy Factory Floor + Telemetry Console."""
    clear_scene()
    mats = [
        make_mat("M_Dyno_EpoxyFloor",  (0.18, 0.19, 0.21, 1.0)),  # 0: Satin grey motorsport epoxy floor
        make_mat("M_Dyno_BilletAlum",  (0.76, 0.78, 0.82, 1.0)),  # 1: CNC brushed billet aluminum scale pads
        make_mat("M_Dyno_SafetyRed",   (0.84, 0.07, 0.08, 1.0)),  # 2: Crimson motorsport trim & safety border
        make_mat("M_Dyno_DarkCarbon",  (0.05, 0.055, 0.065, 1.0)),# 3: Matte black frame & pedestal
        make_mat("M_Dyno_ScreenGlow",  (0.08, 0.65, 0.95, 1.0)),  # 4: Glowing corner-weight & setup console screen
    ]
    bm = bmesh.new()
    uv = bm.loops.layers.uv.new("UVMap")

    # 1. Full Pit Bay 0 solid sealed satin factory epoxy foundation slab (13.6m along bay X x 6.4m bay depth Y, sealed down -0.55m!)
    add_box(bm, uv, Vector((0.0, 0.0, -0.265)), 13.6, 6.4, 0.56, mat_idx=0)
    # Crisp crimson outer setup-pad border strips framing the 6.8m x 5.2m scale zone
    add_box(bm, uv, Vector((0.0, -2.54, 0.019)), 6.8, 0.10, 0.008, mat_idx=2)
    add_box(bm, uv, Vector((0.0,  2.54, 0.019)), 6.8, 0.10, 0.008, mat_idx=2)
    add_box(bm, uv, Vector((-3.34, 0.0, 0.019)), 0.10, 5.2, 0.008, mat_idx=2)
    add_box(bm, uv, Vector(( 3.34, 0.0, 0.019)), 0.10, 5.2, 0.008, mat_idx=2)

    # 2. Four CNC Billet Aluminum Flush Electronic Weight Scale Pads aligned to BMW/Porsche/F1 wheelbases!
    # Front axle X=+1.42m, Rear axle X=-1.36m, Track Y=+-0.80m
    for wx in (1.42, -1.36):
        for wy in (-0.82, 0.82):
            add_box(bm, uv, Vector((wx, wy, 0.024)), 0.72, 0.56, 0.022, mat_idx=3)  # Black recessed tray
            add_box(bm, uv, Vector((wx, wy, 0.032)), 0.64, 0.48, 0.014, mat_idx=1)  # Brushed aluminum load plate
            # Red wheel-stop alignment lip at outer edge
            add_box(bm, uv, Vector((wx, wy + (0.26 if wy > 0 else -0.26), 0.042)), 0.64, 0.03, 0.018, mat_idx=2)

    # 3. Rolling Factory Corner-Weight & Telemetry Pedestal Console (Back-wall hero position: X=+2.35m, Y=+2.20m, glowing screen facing camera!)
    add_box(bm, uv, Vector((2.35, 2.20, 0.58)), 0.55, 0.65, 1.16, mat_idx=3)
    add_box(bm, uv, Vector((2.35, 2.20, 1.18)), 0.62, 0.72, 0.06, mat_idx=2)
    # Telemetry display hood + glowing blue readout screen facing -Y cleanly toward viewer!
    add_box(bm, uv, Vector((2.35, 2.20, 1.48)), 0.78, 0.16, 0.48, mat_idx=3)
    add_box(bm, uv, Vector((2.35, 2.11, 1.48)), 0.70, 0.03, 0.40, mat_idx=4)

    # 4. Precision Overhead Factory Light Rig Bars flanking the setup bay (soft studio rim highlights on bodywork!)
    for sy in (-2.5, 2.5):
        add_box(bm, uv, Vector((0.0, sy, 4.15)), 5.8, 0.24, 0.12, mat_idx=3)
        add_box(bm, uv, Vector((0.0, sy, 4.06)), 5.4, 0.16, 0.04, mat_idx=4)

    export_fbx("SM_Vespera_SetupScalePad", bm, mats)


def build_laser_alignment_stands():
    """Toggleable Billet Aluminum Hub Alignment Stands + Razor-Sharp Glowing Red Optical Laser Beams!"""
    clear_scene()
    mats = [
        make_mat("M_Dyno_BilletAlum", (0.76, 0.78, 0.82, 1.0)),  # 0: CNC billet aluminum optical stand
        make_mat("M_Dyno_DarkCarbon", (0.05, 0.055, 0.065, 1.0)),# 1: Laser emitter housing
        make_mat("M_Dyno_LaserBeam",  (1.00, 0.02, 0.02, 1.0)),  # 2: Glowing crimson optical laser line!
    ]
    bm = bmesh.new()
    uv = bm.loops.layers.uv.new("UVMap")

    # 4 Precision Billet Laser Emitter Towers positioned cleanly outside all 4 wheel hubs (Y=+-1.48m)
    for wx in (1.42, -1.36):
        for wy in (-1.48, 1.48):
            add_box(bm, uv, Vector((wx, wy, 0.04)), 0.36, 0.36, 0.08, mat_idx=1)  # Weighted base plate
            add_box(bm, uv, Vector((wx, wy, 0.42)), 0.07, 0.07, 0.76, mat_idx=0)  # CNC vertical mast
            add_box(bm, uv, Vector((wx, wy, 0.38)), 0.14, 0.18, 0.12, mat_idx=1)  # Optical emitter head
            # Horizontal crimson laser beam projecting straight onto the wheel hub center!
            inward_y = wy * 0.76
            add_box(bm, uv, Vector((wx, inward_y, 0.38)), 0.008, 0.68, 0.008, mat_idx=2)

    # Full-length side optical string-box laser rails (Left & Right at Y=+-1.32m, Z=0.38m) for toe/camber reference!
    for wy in (-1.32, 1.32):
        add_box(bm, uv, Vector((0.03, wy, 0.38)), 3.50, 0.008, 0.008, mat_idx=2)

    # Front splitter optical ride-height laser sweep across front nose (X=+2.48m, Z=0.09m)!
    add_box(bm, uv, Vector((2.48, 0.0, 0.09)), 0.008, 2.35, 0.008, mat_idx=2)
    add_box(bm, uv, Vector((2.48, -1.25, 0.14)), 0.14, 0.14, 0.28, mat_idx=0)
    add_box(bm, uv, Vector((2.48,  1.25, 0.14)), 0.14, 0.14, 0.28, mat_idx=0)

    export_fbx("SM_Vespera_LaserAlignment", bm, mats)


def build_axle_hub_dyno_pods():
    """Twin Dynapack-Style Direct-Mount Rear Axle-Hub Dynamometer Pods + Hydraulic Umbilicals + Cooling Fan!"""
    clear_scene()
    mats = [
        make_mat("M_Dyno_SafetyRed",   (0.82, 0.06, 0.07, 1.0)),  # 0: Heavy industrial red dyno casing
        make_mat("M_Dyno_BilletAlum",  (0.75, 0.78, 0.82, 1.0)),  # 1: CNC hub coupling flange & shaft
        make_mat("M_Dyno_DarkCarbon",  (0.05, 0.055, 0.065, 1.0)),# 2: Steel wheeled chassis & hoses
        make_mat("M_Dyno_ScreenGlow",  (0.95, 0.58, 0.08, 1.0)),  # 3: Dyno load cell LED readout strip
    ]
    bm = bmesh.new()
    uv = bm.loops.layers.uv.new("UVMap")

    # Twin Direct-Mount Axle-Hub Dynamometer Units flanking rear hubs (X=-1.36m, Y=+-1.48m)
    for side in (-1.0, 1.0):
        py = side * 1.48
        # Heavy wheeled steel base frame
        add_box(bm, uv, Vector((-1.36, py, 0.12)), 0.88, 0.72, 0.16, mat_idx=2)
        # Main industrial crimson hydraulic retarder cabinet
        add_box(bm, uv, Vector((-1.36, py, 0.54)), 0.72, 0.60, 0.68, mat_idx=0)
        # Glowing amber load-cell readout strip on top
        add_box(bm, uv, Vector((-1.36, py, 0.90)), 0.42, 0.12, 0.06, mat_idx=3)
        # Direct-mount CNC billet drive shaft + hub flange extending straight into rear axle hub!
        add_cyl_y(bm, uv, Vector((-1.36, side * 1.06, 0.38)), 0.11, 0.42, 18, mat_idx=1)
        add_cyl_y(bm, uv, Vector((-1.36, side * 0.88, 0.38)), 0.18, 0.06, 18, mat_idx=2)
        # Armored hydraulic umbilical cable trailing rearward to pit wall manifold
        add_box(bm, uv, Vector((-2.35, side * 1.52, 0.06)), 1.65, 0.10, 0.08, mat_idx=2)

    # High-Velocity Front Radiator Wind-Tunnel Dyno Cooling Fan (X=+2.95m, Y=0.0m, blowing into front grille!)
    add_box(bm, uv, Vector((2.95, 0.0, 0.52)), 0.48, 1.15, 0.96, mat_idx=2)
    add_box(bm, uv, Vector((2.95, 0.0, 0.52)), 0.54, 1.02, 0.82, mat_idx=0)
    add_box(bm, uv, Vector((2.68, 0.0, 0.52)), 0.04, 0.92, 0.72, mat_idx=1)

    export_fbx("SM_Vespera_AxleDynoPods", bm, mats)


def main():
    build_setup_scale_pad()
    build_laser_alignment_stands()
    build_axle_hub_dyno_pods()
    print("[STAGE5 BLENDER] All Interactive Factory Setup Pad & Axle-Hub Dyno meshes exported!")


if __name__ == "__main__":
    main()
