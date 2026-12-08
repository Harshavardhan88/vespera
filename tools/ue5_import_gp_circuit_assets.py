"""
Project Vespera — M1 Step 2A: Import 4.57 km 3D Grand Prix Circuit FBX Meshes,
Create PM_Gravel + Dedicated GP PBR Materials (UV 1x1 2K Wet/Dry Asphalt, Gravel, Valley Grass,
Armco, Concrete, Paddock Glass), Assign Complex-As-Simple Collision, and Audit Bounds.
"""
import json
import os
import unreal

RAW_FBX_DIR = r"V:\VesperaStudio\Project\VesperaUE5\RawAssets\Track"
JSON_PATH = r"V:\VesperaStudio\Project\VesperaUE5\Content\Data\Track\VesperaGP_CircuitData.json"
DEST_TRACK_PATH = "/Game/Track/VesperaGP"
DEST_MAT_PATH = "/Game/Materials/TrackGP"


def get_or_create_phys_mat(name, friction=0.65, restitution=0.02):
    dest_dir = "/Game/Physics"
    full_path = f"{dest_dir}/{name}"
    if unreal.EditorAssetLibrary.does_asset_exist(full_path):
        pm = unreal.EditorAssetLibrary.load_asset(full_path)
    else:
        pm = unreal.AssetToolsHelpers.get_asset_tools().create_asset(
            name, dest_dir, unreal.PhysicalMaterial, unreal.PhysicalMaterialFactoryNew()
        )
    if pm:
        pm.set_editor_property("friction", friction)
        pm.set_editor_property("restitution", restitution)
        unreal.EditorAssetLibrary.save_asset(full_path)
        unreal.log(f"[VESPERA][GP] PhysicalMaterial ready -> {full_path} (friction={friction})")
    return pm


def create_solid_mat(name, r, g, b, rough=0.5, metallic=0.0, emissive=0.0, phys_mat=None):
    full_path = f"{DEST_MAT_PATH}/{name}"
    if unreal.EditorAssetLibrary.does_asset_exist(full_path):
        mat = unreal.EditorAssetLibrary.load_asset(full_path)
    else:
        mat = unreal.AssetToolsHelpers.get_asset_tools().create_asset(
            name, DEST_MAT_PATH, unreal.Material, unreal.MaterialFactoryNew()
        )
    mel = unreal.MaterialEditingLibrary
    mel.delete_all_material_expressions(mat)

    col = mel.create_material_expression(mat, unreal.MaterialExpressionConstant3Vector, -320, -140)
    col.set_editor_property("constant", unreal.LinearColor(r, g, b, 1.0))
    mel.connect_material_property(col, "", unreal.MaterialProperty.MP_BASE_COLOR)

    met = mel.create_material_expression(mat, unreal.MaterialExpressionConstant, -320, 40)
    met.set_editor_property("r", metallic)
    mel.connect_material_property(met, "", unreal.MaterialProperty.MP_METALLIC)

    rgh = mel.create_material_expression(mat, unreal.MaterialExpressionConstant, -320, 140)
    rgh.set_editor_property("r", rough)
    mel.connect_material_property(rgh, "", unreal.MaterialProperty.MP_ROUGHNESS)

    if emissive > 0.0:
        em = mel.create_material_expression(mat, unreal.MaterialExpressionMultiply, -90, 240)
        em.set_editor_property("const_b", emissive)
        mel.connect_material_expressions(col, "", em, "A")
        mel.connect_material_property(em, "", unreal.MaterialProperty.MP_EMISSIVE_COLOR)

    if phys_mat:
        mat.set_editor_property("phys_material", phys_mat)

    mel.recompile_material(mat)
    unreal.EditorAssetLibrary.save_asset(full_path)
    return mat


def create_gp_asphalt_material(name, pm_tarmac, dry_tint=0.52, wet_tint=0.22, uv_scale=1.0, enable_wet=True):
    full_path = f"{DEST_MAT_PATH}/{name}"
    if unreal.EditorAssetLibrary.does_asset_exist(full_path):
        mat = unreal.EditorAssetLibrary.load_asset(full_path)
    else:
        mat = unreal.AssetToolsHelpers.get_asset_tools().create_asset(
            name, DEST_MAT_PATH, unreal.Material, unreal.MaterialFactoryNew()
        )
    mel = unreal.MaterialEditingLibrary
    mel.delete_all_material_expressions(mat)

    tc = mel.create_material_expression(mat, unreal.MaterialExpressionTextureCoordinate, -820, 0)
    tc.set_editor_property("u_tiling", uv_scale)
    tc.set_editor_property("v_tiling", uv_scale)

    diff_tex = unreal.EditorAssetLibrary.load_asset("/Game/Textures/PBR/Asphalt02/asphalt_02_diff_2k")
    rough_tex = unreal.EditorAssetLibrary.load_asset("/Game/Textures/PBR/Asphalt02/asphalt_02_rough_2k")
    norm_tex = unreal.EditorAssetLibrary.load_asset("/Game/Textures/PBR/Asphalt02/asphalt_02_nor_gl_2k")

    if enable_wet:
        wet_param = mel.create_material_expression(mat, unreal.MaterialExpressionScalarParameter, -560, -400)
        wet_param.set_editor_property("parameter_name", "Wetness")
        wet_param.set_editor_property("default_value", 0.0)

        if diff_tex:
            td = mel.create_material_expression(mat, unreal.MaterialExpressionTextureSample, -540, -180)
            td.texture = diff_tex
            mel.connect_material_expressions(tc, "", td, "UVs")

            dry_c = mel.create_material_expression(mat, unreal.MaterialExpressionMultiply, -280, -220)
            dry_c.set_editor_property("const_b", dry_tint)
            mel.connect_material_expressions(td, "RGB", dry_c, "A")

            wet_c = mel.create_material_expression(mat, unreal.MaterialExpressionMultiply, -280, -100)
            wet_c.set_editor_property("const_b", wet_tint)
            mel.connect_material_expressions(td, "RGB", wet_c, "A")

            lc = mel.create_material_expression(mat, unreal.MaterialExpressionLinearInterpolate, -60, -180)
            mel.connect_material_expressions(dry_c, "", lc, "A")
            mel.connect_material_expressions(wet_c, "", lc, "B")
            mel.connect_material_expressions(wet_param, "", lc, "Alpha")
            mel.connect_material_property(lc, "", unreal.MaterialProperty.MP_BASE_COLOR)

        if rough_tex:
            tr = mel.create_material_expression(mat, unreal.MaterialExpressionTextureSample, -540, 80)
            tr.texture = rough_tex
            mel.connect_material_expressions(tc, "", tr, "UVs")

            lr = mel.create_material_expression(mat, unreal.MaterialExpressionLinearInterpolate, -60, 80)
            lr.set_editor_property("const_b", 0.07)
            mel.connect_material_expressions(tr, "R", lr, "A")
            mel.connect_material_expressions(wet_param, "", lr, "Alpha")
            mel.connect_material_property(lr, "", unreal.MaterialProperty.MP_ROUGHNESS)

        ls = mel.create_material_expression(mat, unreal.MaterialExpressionLinearInterpolate, -60, 210)
        ls.set_editor_property("const_a", 0.45)
        ls.set_editor_property("const_b", 0.88)
        mel.connect_material_expressions(wet_param, "", ls, "Alpha")
        mel.connect_material_property(ls, "", unreal.MaterialProperty.MP_SPECULAR)
    else:
        if diff_tex:
            td = mel.create_material_expression(mat, unreal.MaterialExpressionTextureSample, -420, -160)
            td.texture = diff_tex
            mel.connect_material_expressions(tc, "", td, "UVs")
            dc = mel.create_material_expression(mat, unreal.MaterialExpressionMultiply, -180, -160)
            dc.set_editor_property("const_b", dry_tint)
            mel.connect_material_expressions(td, "RGB", dc, "A")
            mel.connect_material_property(dc, "", unreal.MaterialProperty.MP_BASE_COLOR)
        if rough_tex:
            tr = mel.create_material_expression(mat, unreal.MaterialExpressionTextureSample, -420, 80)
            tr.texture = rough_tex
            mel.connect_material_expressions(tc, "", tr, "UVs")
            mel.connect_material_property(tr, "R", unreal.MaterialProperty.MP_ROUGHNESS)

    if norm_tex:
        tn = mel.create_material_expression(mat, unreal.MaterialExpressionTextureSample, -540, 340)
        tn.texture = norm_tex
        tn.sampler_type = unreal.MaterialSamplerType.SAMPLERTYPE_NORMAL
        mel.connect_material_expressions(tc, "", tn, "UVs")
        mel.connect_material_property(tn, "RGB", unreal.MaterialProperty.MP_NORMAL)

    if pm_tarmac:
        mat.set_editor_property("phys_material", pm_tarmac)

    mel.recompile_material(mat)
    unreal.EditorAssetLibrary.save_asset(full_path)
    return mat


def create_gp_concrete_material(name):
    full_path = f"{DEST_MAT_PATH}/{name}"
    if unreal.EditorAssetLibrary.does_asset_exist(full_path):
        mat = unreal.EditorAssetLibrary.load_asset(full_path)
    else:
        mat = unreal.AssetToolsHelpers.get_asset_tools().create_asset(
            name, DEST_MAT_PATH, unreal.Material, unreal.MaterialFactoryNew()
        )
    mel = unreal.MaterialEditingLibrary
    mel.delete_all_material_expressions(mat)

    tc = mel.create_material_expression(mat, unreal.MaterialExpressionTextureCoordinate, -640, 0)
    tc.set_editor_property("u_tiling", 0.5)
    tc.set_editor_property("v_tiling", 0.5)

    d_tex = unreal.EditorAssetLibrary.load_asset("/Game/Textures/PBR/ConcreteWall007/concrete_wall_007_diff_2k")
    r_tex = unreal.EditorAssetLibrary.load_asset("/Game/Textures/PBR/ConcreteWall007/concrete_wall_007_rough_2k")
    n_tex = unreal.EditorAssetLibrary.load_asset("/Game/Textures/PBR/ConcreteWall007/concrete_wall_007_nor_gl_2k")

    if d_tex:
        td = mel.create_material_expression(mat, unreal.MaterialExpressionTextureSample, -340, -160)
        td.texture = d_tex
        mel.connect_material_expressions(tc, "", td, "UVs")
        mul = mel.create_material_expression(mat, unreal.MaterialExpressionMultiply, -110, -160)
        mul.set_editor_property("const_b", 0.82)
        mel.connect_material_expressions(td, "RGB", mul, "A")
        mel.connect_material_property(mul, "", unreal.MaterialProperty.MP_BASE_COLOR)
    if r_tex:
        tr = mel.create_material_expression(mat, unreal.MaterialExpressionTextureSample, -340, 60)
        tr.texture = r_tex
        mel.connect_material_expressions(tc, "", tr, "UVs")
        mel.connect_material_property(tr, "R", unreal.MaterialProperty.MP_ROUGHNESS)
    if n_tex:
        tn = mel.create_material_expression(mat, unreal.MaterialExpressionTextureSample, -340, 260)
        tn.texture = n_tex
        tn.sampler_type = unreal.MaterialSamplerType.SAMPLERTYPE_NORMAL
        mel.connect_material_expressions(tc, "", tn, "UVs")
        mel.connect_material_property(tn, "RGB", unreal.MaterialProperty.MP_NORMAL)

    mel.recompile_material(mat)
    unreal.EditorAssetLibrary.save_asset(full_path)
    return mat


def import_track_fbx(fbx_name):
    src = os.path.join(RAW_FBX_DIR, f"{fbx_name}.fbx")
    assert os.path.exists(src), f"Missing track FBX: {src}"

    task = unreal.AssetImportTask()
    task.filename = src
    task.destination_path = DEST_TRACK_PATH
    task.destination_name = fbx_name
    task.replace_existing = True
    task.automated = True
    task.save = True

    opts = unreal.FbxImportUI()
    opts.import_mesh = True
    opts.import_as_skeletal = False
    opts.import_materials = False
    opts.import_textures = False
    opts.import_animations = False
    opts.mesh_type_to_import = unreal.FBXImportType.FBXIT_STATIC_MESH

    sm_data = opts.static_mesh_import_data
    sm_data.combine_meshes = True
    sm_data.auto_generate_collision = False
    sm_data.generate_lightmap_u_vs = False
    sm_data.convert_scene = True
    sm_data.convert_scene_unit = True
    sm_data.force_front_x_axis = False
    sm_data.normal_import_method = unreal.FBXNormalImportMethod.FBXNIM_IMPORT_NORMALS_AND_TANGENTS

    task.options = opts
    unreal.AssetToolsHelpers.get_asset_tools().import_asset_tasks([task])

    asset_path = f"{DEST_TRACK_PATH}/{fbx_name}"
    mesh = unreal.EditorAssetLibrary.load_asset(asset_path)
    assert mesh is not None, f"Failed to load imported static mesh: {asset_path}"
    return mesh, asset_path


def configure_mesh(mesh, asset_path, mat_map, use_complex_collision=True):
    # Remap every material slot deterministically by Blender material slot name
    static_mats = mesh.get_editor_property("static_materials")
    for idx, smat in enumerate(static_mats):
        slot_name = str(smat.get_editor_property("material_slot_name"))
        chosen = None
        for key, mat_obj in mat_map.items():
            if key.lower() in slot_name.lower():
                chosen = mat_obj
                break
        if chosen:
            mesh.set_material(idx, chosen)
            unreal.log(f"  [MAT] {os.path.basename(asset_path)} slot[{idx}] '{slot_name}' -> {chosen.get_name()}")
        else:
            unreal.log_warning(f"  [WARN] Unmatched slot '{slot_name}' on {asset_path}")

    # Assign CTF_USE_COMPLEX_AS_SIMPLE so 240Hz KinetiForge wheel SphereTraces follow exact banked/elevated asphalt & kerbs!
    body_setup = mesh.get_editor_property("body_setup")
    if body_setup and use_complex_collision:
        body_setup.set_editor_property("collision_trace_flag", unreal.CollisionTraceFlag.CTF_USE_COMPLEX_AS_SIMPLE)

    unreal.EditorAssetLibrary.save_asset(asset_path)

    bounds = mesh.get_bounding_box()
    unreal.log(
        f"[VESPERA][GP MESH] {os.path.basename(asset_path)} | "
        f"Min=({bounds.min.x:.0f},{bounds.min.y:.0f},{bounds.min.z:.0f}) "
        f"Max=({bounds.max.x:.0f},{bounds.max.y:.0f},{bounds.max.z:.0f}) | "
        f"ComplexAsSimple={use_complex_collision}"
    )
    return bounds


def main():
    unreal.log("=== [VESPERA][M1] IMPORTING 4.57 KM GP CIRCUIT FBX ASSETS + PBR MATERIALS ===")
    pm_tarmac = unreal.EditorAssetLibrary.load_asset("/Game/Physics/PM_Tarmac")
    pm_kerb = unreal.EditorAssetLibrary.load_asset("/Game/Physics/PM_FIA_Kerb")
    pm_gravel = get_or_create_phys_mat("PM_Gravel", friction=0.65, restitution=0.02)

    # Create dedicated GP PBR Materials
    m_gp_asphalt = create_gp_asphalt_material("M_GP_Asphalt_2K", pm_tarmac, dry_tint=0.50, wet_tint=0.20, uv_scale=1.0, enable_wet=True)
    m_gp_runoff = create_gp_asphalt_material("M_GP_Runoff_2K", pm_tarmac, dry_tint=0.72, wet_tint=0.40, uv_scale=1.0, enable_wet=False)
    m_gp_concrete = create_gp_concrete_material("M_GP_Concrete_2K")
    m_gp_gravel = create_solid_mat("M_GP_Gravel", 0.44, 0.40, 0.33, rough=0.95, metallic=0.0, phys_mat=pm_gravel)
    m_gp_grass = create_solid_mat("M_GP_GrassValley", 0.11, 0.21, 0.075, rough=0.90, metallic=0.0)
    m_gp_armco = create_solid_mat("M_GP_Armco", 0.62, 0.65, 0.70, rough=0.36, metallic=0.86)
    m_gp_glass = create_solid_mat("M_GP_PaddockGlass", 0.08, 0.14, 0.21, rough=0.06, metallic=0.22)
    m_gp_board = create_solid_mat("M_GP_BrakeBoard", 0.94, 0.78, 0.08, rough=0.35, metallic=0.0)

    # Reuse existing proven motorsport materials
    m_white = unreal.EditorAssetLibrary.load_asset("/Game/Materials/M_VesperaTrackWhite")
    m_kerb_red = unreal.EditorAssetLibrary.load_asset("/Game/Materials/M_VesperaFIA_Red")
    m_kerb_white = unreal.EditorAssetLibrary.load_asset("/Game/Materials/M_VesperaFIA_White")
    m_tyre_red = unreal.EditorAssetLibrary.load_asset("/Game/Materials/M_VesperaBarrier_Red")
    m_carbon = unreal.EditorAssetLibrary.load_asset("/Game/Materials/M_VesperaCarbonSlate")
    m_start_led = unreal.EditorAssetLibrary.load_asset("/Game/Materials/M_VesperaGantryRedLED")

    # Ensure FIA Kerb materials carry PM_FIA_Kerb
    if pm_kerb:
        for km in (m_kerb_red, m_kerb_white):
            if km:
                km.set_editor_property("phys_material", pm_kerb)

    mat_map = {
        "M_Track_Asphalt": m_gp_asphalt,
        "M_Track_PaintWhite": m_white,
        "M_Track_KerbRed": m_kerb_red,
        "M_Track_KerbWhite": m_kerb_white,
        "M_Track_Gravel": m_gp_gravel,
        "M_Track_Runoff": m_gp_runoff,
        "M_Track_GrassValley": m_gp_grass,
        "M_Track_Concrete": m_gp_concrete,
        "M_Track_Armco": m_gp_armco,
        "M_Track_TyreRed": m_tyre_red,
        "M_Track_TyreWhite": m_white,
        "M_Track_Carbon": m_carbon,
        "M_Track_PaddockGlass": m_gp_glass,
        "M_Track_BrakeBoard": m_gp_board,
        "M_Track_StartLight": m_start_led,
    }

    fbx_specs = [
        ("SM_VesperaGP_Road", True),
        ("SM_VesperaGP_Kerbs", True),
        ("SM_VesperaGP_Gravel", True),
        ("SM_VesperaGP_TerrainRunoff", True),
        ("SM_VesperaGP_Barriers", True),
        ("SM_VesperaGP_Structures", True),
    ]

    road_bounds = None
    for fbx_name, use_complex in fbx_specs:
        mesh, asset_path = import_track_fbx(fbx_name)
        b = configure_mesh(mesh, asset_path, mat_map, use_complex_collision=use_complex)
        if fbx_name == "SM_VesperaGP_Road":
            road_bounds = b

    # Verify coordinate parity between imported SM_VesperaGP_Road and VesperaGP_CircuitData.json!
    with open(JSON_PATH, "r", encoding="utf-8") as f:
        cdata = json.load(f)
    pts = cdata["points"]
    jx_min = min(p["x"] for p in pts)
    jx_max = max(p["x"] for p in pts)
    jy_min = min(p["y"] for p in pts)
    jy_max = max(p["y"] for p in pts)
    unreal.log(
        f"[VESPERA][PARITY CHECK] JSON XY=[{jx_min:.0f}..{jx_max:.0f}, {jy_min:.0f}..{jy_max:.0f}] | "
        f"Mesh XY=[{road_bounds.min.x:.0f}..{road_bounds.max.x:.0f}, {road_bounds.min.y:.0f}..{road_bounds.max.y:.0f}]"
    )
    assert abs(road_bounds.min.x - jx_min) < 2500.0, "X min coordinate parity mismatch!"
    assert abs(road_bounds.max.x - jx_max) < 2500.0, "X max coordinate parity mismatch!"
    assert abs(road_bounds.min.y - jy_min) < 2500.0, "Y min coordinate parity mismatch!"
    assert abs(road_bounds.max.y - jy_max) < 2500.0, "Y max coordinate parity mismatch!"
    unreal.log("[VESPERA][M1] ALL 6 TRACK FBX MESHES IMPORTED, COLLISION-CONFIGURED & PARITY-VERIFIED!")


if __name__ == "__main__":
    main()
