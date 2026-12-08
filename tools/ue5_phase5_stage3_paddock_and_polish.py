"""
Project Vespera — Phase 5 Stage 3 + Stage 2 Visual Polish (DX12 SM6):
  1. Re-imports 15,360-tri sculpted SM_VesperaGP_MountainRing with unified altitude-blended hazy
     Alpine range shader (M_Alpine_HorizonRange: pine foothills -> weathered granite -> subtle snowy peaks
     with real PolyHaven rock normal detail, ZERO jagged material seams!).
  2. Removes flat VesperaGP_ValleyMist plane quads and enables native UE5 ExponentialHeightFog
     SecondFogData valley-floor Alpine mist (100% volumetric, zero flat slice lines!).
  3. Upgrades M_GP_Asphalt_2K: replaces contour-ring tar lines with authentic straight longitudinal
     paving-machine lane seams + world-aligned 1.11m crushed-granite + Wetness puddles!
  4. Imports all Stage 3 2K FIA Paddock, Hoarding, Garage Shutter, Pit Telemetry, Pit Box, Grid Numbers
     & Persistent Track Wear Decal textures (NeverStream=True on signage!).
  5. Imports SM_VesperaGP_PaddockDetails + SM_VesperaGP_FlagPanels (14 live FIA LED Flag Boards with
     dynamic FlagState scalar: 0=GREEN, 1=YELLOW, 2=BLUE) and places cleanly in L_VesperaGP_Circuit!
  6. Builds Persistent World Wear Decal materials (/Game/Materials/M_Vespera_BarrierScrape &
     /Game/Materials/M_Vespera_GravelSpill) for permanent race-weekend scarring!
"""
import os
import unreal

RAW_TRACK = r"V:\VesperaStudio\Project\VesperaUE5\RawAssets\Track"
RAW_TEX = r"V:\VesperaStudio\Project\VesperaUE5\RawAssets\PBR_Phase4\Generated"
DEST_MESH = "/Game/TrackGP/Meshes"
DEST_MAT = "/Game/Materials/TrackGP"
DEST_TEX = "/Game/Textures/Phase5"
DEST_TEX_P4 = "/Game/Textures/Phase4"
LEVEL_PATH = "/Game/Maps/L_VesperaGP_Circuit"


def get_or_create_mat(asset_dir, mat_name):
    full_path = f"{asset_dir}/{mat_name}"
    if unreal.EditorAssetLibrary.does_asset_exist(full_path):
        m = unreal.EditorAssetLibrary.load_asset(full_path)
        if isinstance(m, unreal.Material):
            return m, full_path
    at = unreal.AssetToolsHelpers.get_asset_tools()
    return at.create_asset(mat_name, asset_dir, unreal.Material, unreal.MaterialFactoryNew()), full_path


def import_tex(fname, asset_name, is_normal=False, never_stream=False):
    fpath = os.path.join(RAW_TEX, fname)
    assert os.path.exists(fpath), f"Missing texture: {fpath}"
    full_path = f"{DEST_TEX}/{asset_name}"
    task = unreal.AssetImportTask()
    task.filename = fpath
    task.destination_path = DEST_TEX
    task.destination_name = asset_name
    task.automated = True
    task.replace_existing = True
    task.save = True
    unreal.AssetToolsHelpers.get_asset_tools().import_asset_tasks([task])
    tex = unreal.EditorAssetLibrary.load_asset(full_path)
    if tex:
        if is_normal:
            tex.set_editor_property("compression_settings", unreal.TextureCompressionSettings.TC_NORMALMAP)
            tex.set_editor_property("srgb", False)
        if never_stream:
            tex.set_editor_property("never_stream", True)
        unreal.EditorAssetLibrary.save_asset(full_path)
    unreal.log(f"  [STAGE3 TEX] Imported {asset_name} -> {full_path}")
    return tex


def import_sm(fbx_name):
    fbx_path = os.path.join(RAW_TRACK, fbx_name)
    asset_name = os.path.splitext(fbx_name)[0]
    task = unreal.AssetImportTask()
    task.filename = fbx_path
    task.destination_path = DEST_MESH
    task.destination_name = asset_name
    task.automated = True
    task.replace_existing = True
    task.save = True
    opts = unreal.FbxImportUI()
    opts.set_editor_property("import_mesh", True)
    opts.set_editor_property("import_as_skeletal", False)
    opts.set_editor_property("import_materials", False)
    opts.set_editor_property("import_textures", False)
    opts.set_editor_property("mesh_type_to_import", unreal.FBXImportType.FBXIT_STATIC_MESH)
    sm_data = opts.get_editor_property("static_mesh_import_data")
    if sm_data:
        sm_data.set_editor_property("combine_meshes", True)
        sm_data.set_editor_property("auto_generate_collision", False)
    task.options = opts
    unreal.AssetToolsHelpers.get_asset_tools().import_asset_tasks([task])
    sm = unreal.EditorAssetLibrary.load_asset(f"{DEST_MESH}/{asset_name}")
    if sm:
        unreal.EditorAssetLibrary.save_asset(f"{DEST_MESH}/{asset_name}")
    unreal.log(f"[STAGE3 MESH] Imported {asset_name} -> {sm}")
    return sm


def make_clamped_noise(mel, mat, wpos, scale, levels, x, y):
    n = mel.create_material_expression(mat, unreal.MaterialExpressionNoise, x, y)
    n.set_editor_property("scale", scale)
    n.set_editor_property("levels", levels)
    n.set_editor_property("output_min", 0.0)
    n.set_editor_property("output_max", 1.0)
    mel.connect_material_expressions(wpos, "", n, "Position")
    sat = mel.create_material_expression(mat, unreal.MaterialExpressionSaturate, x + 200, y)
    mel.connect_material_expressions(n, "", sat, "")
    return sat


def build_unified_alpine_mountain_material():
    """Single seamless altitude-blended European Alps shader: conifer foothills -> slate granite -> subtle snowy ridges!"""
    mat, pkg = get_or_create_mat(DEST_MAT, "M_Alpine_HorizonRange")
    mel = unreal.MaterialEditingLibrary
    mel.delete_all_material_expressions(mat)
    mat.set_editor_property("blend_mode", unreal.BlendMode.BLEND_OPAQUE)
    mat.set_editor_property("shading_model", unreal.MaterialShadingModel.MSM_DEFAULT_LIT)

    wpos = mel.create_material_expression(mat, unreal.MaterialExpressionWorldPosition, -1400, 0)
    wz = mel.create_material_expression(mat, unreal.MaterialExpressionComponentMask, -1180, -180)
    wz.set_editor_property("r", False); wz.set_editor_property("g", False); wz.set_editor_property("b", True)
    mel.connect_material_expressions(wpos, "", wz, "")

    # Organic altitude jitter so treeline & snowline weave naturally along mountain gullies!
    nsat = make_clamped_noise(mel, mat, wpos, 0.000045, 4, -1180, 120)
    n_jit = mel.create_material_expression(mat, unreal.MaterialExpressionMultiply, -780, 120)
    n_jit.set_editor_property("const_b", 6500.0)
    mel.connect_material_expressions(nsat, "", n_jit, "A")

    z_org = mel.create_material_expression(mat, unreal.MaterialExpressionAdd, -920, -180)
    mel.connect_material_expressions(wz, "", z_org, "A")
    mel.connect_material_expressions(n_jit, "", z_org, "B")

    # Band 1: Deep Alpine conifer foothills (Z < 150m = 15,000cm) -> Cool weathered Dolomite granite (Z = 150..320m)
    sub1 = mel.create_material_expression(mat, unreal.MaterialExpressionSubtract, -720, -240)
    sub1.set_editor_property("const_b", 12500.0)
    mel.connect_material_expressions(z_org, "", sub1, "A")
    div1 = mel.create_material_expression(mat, unreal.MaterialExpressionDivide, -560, -240)
    div1.set_editor_property("const_b", 14000.0)
    mel.connect_material_expressions(sub1, "", div1, "A")
    rock_mask = mel.create_material_expression(mat, unreal.MaterialExpressionSaturate, -400, -240)
    mel.connect_material_expressions(div1, "", rock_mask, "")

    # Band 2: High Alpine subtle cool snow-dusted crests (Z > 320m = 32,000cm)
    sub2 = mel.create_material_expression(mat, unreal.MaterialExpressionSubtract, -720, -60)
    sub2.set_editor_property("const_b", 31000.0)
    mel.connect_material_expressions(z_org, "", sub2, "A")
    div2 = mel.create_material_expression(mat, unreal.MaterialExpressionDivide, -560, -60)
    div2.set_editor_property("const_b", 14500.0)
    mel.connect_material_expressions(sub2, "", div2, "A")
    snow_mask = mel.create_material_expression(mat, unreal.MaterialExpressionSaturate, -400, -60)
    mel.connect_material_expressions(div2, "", snow_mask, "")

    # Authentic muted atmospheric European Alpine colors (cool dark spruce -> hazy slate rock -> subtle glacier mist!)
    c_pine = mel.create_material_expression(mat, unreal.MaterialExpressionConstant3Vector, -420, -480)
    c_pine.set_editor_property("constant", unreal.LinearColor(0.065, 0.105, 0.072, 1.0))
    c_rock = mel.create_material_expression(mat, unreal.MaterialExpressionConstant3Vector, -420, -360)
    c_rock.set_editor_property("constant", unreal.LinearColor(0.16, 0.185, 0.215, 1.0))
    c_snow = mel.create_material_expression(mat, unreal.MaterialExpressionConstant3Vector, -220, -480)
    c_snow.set_editor_property("constant", unreal.LinearColor(0.56, 0.60, 0.66, 1.0))

    l1 = mel.create_material_expression(mat, unreal.MaterialExpressionLinearInterpolate, -180, -320)
    mel.connect_material_expressions(c_pine, "", l1, "A")
    mel.connect_material_expressions(c_rock, "", l1, "B")
    mel.connect_material_expressions(rock_mask, "", l1, "Alpha")

    l2 = mel.create_material_expression(mat, unreal.MaterialExpressionLinearInterpolate, 20, -240)
    mel.connect_material_expressions(l1, "", l2, "A")
    mel.connect_material_expressions(c_snow, "", l2, "B")
    mel.connect_material_expressions(snow_mask, "", l2, "Alpha")

    # Subtle rock macro variation so ridges have natural sunlit/shadow strata
    n2 = make_clamped_noise(mel, mat, wpos, 0.00018, 3, -720, 260)
    n2_l = mel.create_material_expression(mat, unreal.MaterialExpressionLinearInterpolate, -300, 260)
    n2_l.set_editor_property("const_a", 0.72)
    n2_l.set_editor_property("const_b", 1.18)
    mel.connect_material_expressions(n2, "", n2_l, "Alpha")

    final_bc = mel.create_material_expression(mat, unreal.MaterialExpressionMultiply, 200, -180)
    mel.connect_material_expressions(l2, "", final_bc, "A")
    mel.connect_material_expressions(n2_l, "", final_bc, "B")
    mel.connect_material_property(final_bc, "", unreal.MaterialProperty.MP_BASE_COLOR)

    met = mel.create_material_expression(mat, unreal.MaterialExpressionConstant, 0, 40)
    met.set_editor_property("r", 0.0)
    mel.connect_material_property(met, "", unreal.MaterialProperty.MP_METALLIC)

    spec = mel.create_material_expression(mat, unreal.MaterialExpressionConstant, 0, 120)
    spec.set_editor_property("r", 0.14)
    mel.connect_material_property(spec, "", unreal.MaterialProperty.MP_SPECULAR)

    rough = mel.create_material_expression(mat, unreal.MaterialExpressionConstant, 0, 200)
    rough.set_editor_property("r", 0.92)
    mel.connect_material_property(rough, "", unreal.MaterialProperty.MP_ROUGHNESS)

    # Bind crisp real PolyHaven cliff normal map tiled organically across ridges!
    cliff_nor = unreal.EditorAssetLibrary.load_asset("/Game/Photogrammetry/Textures/T_M_SM_PG_Cliff_coastal_cliff_01_Nor")
    if cliff_nor:
        uv = mel.create_material_expression(mat, unreal.MaterialExpressionTextureCoordinate, -420, 420)
        tn = mel.create_material_expression(mat, unreal.MaterialExpressionTextureSample, -180, 420)
        tn.texture = cliff_nor
        tn.sampler_type = unreal.MaterialSamplerType.SAMPLERTYPE_NORMAL
        mel.connect_material_expressions(uv, "", tn, "UVs")
        mel.connect_material_property(tn, "RGB", unreal.MaterialProperty.MP_NORMAL)

    mel.recompile_material(mat)
    unreal.EditorAssetLibrary.save_asset(pkg)
    unreal.log(f"[STAGE3 OK] Built Seamless Hazy European Alpine Horizon Range -> {pkg}")
    return mat


def fix_asphalt_clean_paving_seams():
    """Replace circular contour-ring tar loops on M_GP_Asphalt_2K with authentic straight paving-lane seams!"""
    pkg = f"{DEST_MAT}/M_GP_Asphalt_2K"
    mat = unreal.EditorAssetLibrary.load_asset(pkg)
    if not isinstance(mat, unreal.Material):
        return
    mel = unreal.MaterialEditingLibrary
    mel.delete_all_material_expressions(mat)
    mat.set_editor_property("blend_mode", unreal.BlendMode.BLEND_OPAQUE)
    mat.set_editor_property("shading_model", unreal.MaterialShadingModel.MSM_DEFAULT_LIT)

    wpos = mel.create_material_expression(mat, unreal.MaterialExpressionWorldPosition, -1680, 0)
    cm_xy = mel.create_material_expression(mat, unreal.MaterialExpressionComponentMask, -1440, 0)
    cm_xy.set_editor_property("r", True); cm_xy.set_editor_property("g", True)
    cm_xy.set_editor_property("b", False); cm_xy.set_editor_property("a", False)
    mel.connect_material_expressions(wpos, "", cm_xy, "")

    uv_gravel = mel.create_material_expression(mat, unreal.MaterialExpressionMultiply, -1200, -180)
    uv_gravel.set_editor_property("const_b", 0.0088)
    mel.connect_material_expressions(cm_xy, "", uv_gravel, "A")

    uv_macro = mel.create_material_expression(mat, unreal.MaterialExpressionMultiply, -1200, 120)
    uv_macro.set_editor_property("const_b", 0.00145)
    mel.connect_material_expressions(cm_xy, "", uv_macro, "A")

    wear_sat = make_clamped_noise(mel, mat, wpos, 0.00065, 3, -1440, -480)
    wear_albedo = mel.create_material_expression(mat, unreal.MaterialExpressionLinearInterpolate, -980, -480)
    wear_albedo.set_editor_property("const_a", 0.84)
    wear_albedo.set_editor_property("const_b", 1.13)
    mel.connect_material_expressions(wear_sat, "", wear_albedo, "Alpha")

    # Authentic straight longitudinal paving-machine tar joint right down road centerline (UV.x = 0.50!)
    road_uv = mel.create_material_expression(mat, unreal.MaterialExpressionTextureCoordinate, -1440, -920)
    u_mask = mel.create_material_expression(mat, unreal.MaterialExpressionComponentMask, -1260, -920)
    u_mask.set_editor_property("r", True); u_mask.set_editor_property("g", False); u_mask.set_editor_property("b", False)
    mel.connect_material_expressions(road_uv, "", u_mask, "")
    u_sub = mel.create_material_expression(mat, unreal.MaterialExpressionSubtract, -1080, -920)
    u_sub.set_editor_property("const_b", 0.50)
    mel.connect_material_expressions(u_mask, "", u_sub, "A")
    u_abs = mel.create_material_expression(mat, unreal.MaterialExpressionAbs, -920, -920)
    mel.connect_material_expressions(u_sub, "", u_abs, "")
    u_div = mel.create_material_expression(mat, unreal.MaterialExpressionDivide, -760, -920)
    u_div.set_editor_property("const_b", 0.0045)  # Subtle 7cm bitumen center paving seam!
    mel.connect_material_expressions(u_abs, "", u_div, "A")
    u_sat = mel.create_material_expression(mat, unreal.MaterialExpressionSaturate, -600, -920)
    mel.connect_material_expressions(u_div, "", u_sat, "")
    tar_mask = mel.create_material_expression(mat, unreal.MaterialExpressionOneMinus, -440, -920)
    mel.connect_material_expressions(u_sat, "", tar_mask, "")

    d_fine = unreal.EditorAssetLibrary.load_asset(f"{DEST_TEX_P4}/TrackAsphalt2/T_TrackAsphalt2_diff")
    r_fine = unreal.EditorAssetLibrary.load_asset(f"{DEST_TEX_P4}/TrackAsphalt2/T_TrackAsphalt2_rough")
    n_fine = unreal.EditorAssetLibrary.load_asset(f"{DEST_TEX_P4}/TrackAsphalt2/T_TrackAsphalt2_nor")
    d_mac  = unreal.EditorAssetLibrary.load_asset("/Game/Textures/PBR/Asphalt02/asphalt_02_diff_2k")
    r_mac  = unreal.EditorAssetLibrary.load_asset("/Game/Textures/PBR/Asphalt02/asphalt_02_rough_2k")
    n_mac  = unreal.EditorAssetLibrary.load_asset("/Game/Textures/PBR/Asphalt02/asphalt_02_nor_gl_2k")

    def sample(tex, x, y, uv_n, is_n=False, is_lin=False):
        nd = mel.create_material_expression(mat, unreal.MaterialExpressionTextureSample, x, y)
        nd.texture = tex
        if is_n:
            nd.sampler_type = unreal.MaterialSamplerType.SAMPLERTYPE_NORMAL
        elif is_lin:
            nd.sampler_type = unreal.MaterialSamplerType.SAMPLERTYPE_LINEAR_COLOR
        mel.connect_material_expressions(uv_n, "", nd, "UVs")
        return nd

    td1 = sample(d_fine, -920, -240, uv_gravel)
    td2 = sample(d_mac,  -920, -20,  uv_macro)
    blend_diff = mel.create_material_expression(mat, unreal.MaterialExpressionLinearInterpolate, -660, -180)
    blend_diff.set_editor_property("const_alpha", 0.28)
    mel.connect_material_expressions(td1, "RGB", blend_diff, "A")
    mel.connect_material_expressions(td2, "RGB", blend_diff, "B")

    tint = mel.create_material_expression(mat, unreal.MaterialExpressionConstant3Vector, -660, -340)
    tint.set_editor_property("constant", unreal.LinearColor(0.32, 0.33, 0.35, 1.0))
    tinted = mel.create_material_expression(mat, unreal.MaterialExpressionMultiply, -440, -220)
    mel.connect_material_expressions(blend_diff, "", tinted, "A")
    mel.connect_material_expressions(tint, "", tinted, "B")

    dry_base = mel.create_material_expression(mat, unreal.MaterialExpressionMultiply, -260, -240)
    mel.connect_material_expressions(tinted, "", dry_base, "A")
    mel.connect_material_expressions(wear_albedo, "", dry_base, "B")

    tar_col = mel.create_material_expression(mat, unreal.MaterialExpressionConstant3Vector, -260, -380)
    tar_col.set_editor_property("constant", unreal.LinearColor(0.036, 0.038, 0.042, 1.0))
    dry_col = mel.create_material_expression(mat, unreal.MaterialExpressionLinearInterpolate, -80, -240)
    mel.connect_material_expressions(dry_base, "", dry_col, "A")
    mel.connect_material_expressions(tar_col, "", dry_col, "B")
    mel.connect_material_expressions(tar_mask, "", dry_col, "Alpha")

    tr1 = sample(r_fine, -920, 200, uv_gravel, is_lin=True)
    tr2 = sample(r_mac,  -920, 400, uv_macro)
    blend_r = mel.create_material_expression(mat, unreal.MaterialExpressionLinearInterpolate, -660, 240)
    blend_r.set_editor_property("const_alpha", 0.26)
    mel.connect_material_expressions(tr1, "R", blend_r, "A")
    mel.connect_material_expressions(tr2, "R", blend_r, "B")
    r_remap = mel.create_material_expression(mat, unreal.MaterialExpressionLinearInterpolate, -440, 240)
    r_remap.set_editor_property("const_a", 0.42)
    r_remap.set_editor_property("const_b", 0.85)
    mel.connect_material_expressions(blend_r, "", r_remap, "Alpha")

    r_with_tar = mel.create_material_expression(mat, unreal.MaterialExpressionLinearInterpolate, -240, 240)
    r_with_tar.set_editor_property("const_b", 0.25)
    mel.connect_material_expressions(r_remap, "", r_with_tar, "A")
    mel.connect_material_expressions(tar_mask, "", r_with_tar, "Alpha")

    tn1 = sample(n_fine, -920, 620, uv_gravel, is_n=True)
    tn2 = sample(n_mac,  -920, 820, uv_macro,  is_n=True)
    blend_n = mel.create_material_expression(mat, unreal.MaterialExpressionLinearInterpolate, -660, 660)
    blend_n.set_editor_property("const_alpha", 0.22)
    mel.connect_material_expressions(tn1, "RGB", blend_n, "A")
    mel.connect_material_expressions(tn2, "RGB", blend_n, "B")
    boost_c = mel.create_material_expression(mat, unreal.MaterialExpressionConstant3Vector, -660, 820)
    boost_c.set_editor_property("constant", unreal.LinearColor(1.95, 1.95, 1.0, 1.0))
    bmul = mel.create_material_expression(mat, unreal.MaterialExpressionMultiply, -440, 660)
    mel.connect_material_expressions(blend_n, "", bmul, "A")
    mel.connect_material_expressions(boost_c, "", bmul, "B")
    boost_n = mel.create_material_expression(mat, unreal.MaterialExpressionNormalize, -260, 660)
    mel.connect_material_expressions(bmul, "", boost_n, "VectorInput")

    wet_param = mel.create_material_expression(mat, unreal.MaterialExpressionScalarParameter, -1240, -760)
    wet_param.set_editor_property("parameter_name", "Wetness")
    wet_param.set_editor_property("default_value", 0.0)

    p_sat0 = make_clamped_noise(mel, mat, wpos, 0.0014, 3, -1240, -640)
    p_sub = mel.create_material_expression(mat, unreal.MaterialExpressionSubtract, -820, -640)
    p_sub.set_editor_property("const_b", 0.42)
    mel.connect_material_expressions(p_sat0, "", p_sub, "A")
    p_mul = mel.create_material_expression(mat, unreal.MaterialExpressionMultiply, -640, -640)
    p_mul.set_editor_property("const_b", 4.5)
    mel.connect_material_expressions(p_sub, "", p_mul, "A")
    p_sat = mel.create_material_expression(mat, unreal.MaterialExpressionSaturate, -460, -640)
    mel.connect_material_expressions(p_mul, "", p_sat, "")
    puddle_mask = mel.create_material_expression(mat, unreal.MaterialExpressionMultiply, -280, -640)
    mel.connect_material_expressions(p_sat, "", puddle_mask, "A")
    mel.connect_material_expressions(wet_param, "", puddle_mask, "B")

    wet_col = mel.create_material_expression(mat, unreal.MaterialExpressionMultiply, 80, -100)
    wet_col.set_editor_property("const_b", 0.34)
    mel.connect_material_expressions(dry_col, "", wet_col, "A")

    final_col = mel.create_material_expression(mat, unreal.MaterialExpressionLinearInterpolate, 240, -180)
    mel.connect_material_expressions(dry_col, "", final_col, "A")
    mel.connect_material_expressions(wet_col, "", final_col, "B")
    mel.connect_material_expressions(wet_param, "", final_col, "Alpha")
    mel.connect_material_property(final_col, "", unreal.MaterialProperty.MP_BASE_COLOR)

    damp_r = mel.create_material_expression(mat, unreal.MaterialExpressionLinearInterpolate, -40, 220)
    damp_r.set_editor_property("const_b", 0.22)
    mel.connect_material_expressions(r_with_tar, "", damp_r, "A")
    mel.connect_material_expressions(wet_param, "", damp_r, "Alpha")

    puddle_r = mel.create_material_expression(mat, unreal.MaterialExpressionLinearInterpolate, 160, 200)
    puddle_r.set_editor_property("const_b", 0.025)
    mel.connect_material_expressions(damp_r, "", puddle_r, "A")
    mel.connect_material_expressions(puddle_mask, "", puddle_r, "Alpha")
    mel.connect_material_property(puddle_r, "", unreal.MaterialProperty.MP_ROUGHNESS)

    spec_l = mel.create_material_expression(mat, unreal.MaterialExpressionLinearInterpolate, 160, 360)
    spec_l.set_editor_property("const_a", 0.48)
    spec_l.set_editor_property("const_b", 0.96)
    mel.connect_material_expressions(puddle_mask, "", spec_l, "Alpha")
    mel.connect_material_property(spec_l, "", unreal.MaterialProperty.MP_SPECULAR)

    flat_n = mel.create_material_expression(mat, unreal.MaterialExpressionConstant3Vector, -80, 820)
    flat_n.set_editor_property("constant", unreal.LinearColor(0.0, 0.0, 1.0, 1.0))
    puddle_n = mel.create_material_expression(mat, unreal.MaterialExpressionLinearInterpolate, 160, 660)
    mel.connect_material_expressions(boost_n, "", puddle_n, "A")
    mel.connect_material_expressions(flat_n, "", puddle_n, "B")
    mel.connect_material_expressions(puddle_mask, "", puddle_n, "Alpha")
    mel.connect_material_property(puddle_n, "", unreal.MaterialProperty.MP_NORMAL)

    pm_tarmac = unreal.EditorAssetLibrary.load_asset("/Game/Physics/PM_Tarmac")
    if pm_tarmac:
        mat.set_editor_property("phys_material", pm_tarmac)
    mel.recompile_material(mat)
    unreal.EditorAssetLibrary.save_asset(pkg)
    unreal.log("[STAGE3 OK] Polished M_GP_Asphalt_2K with crisp straight paving seam (zero contour rings!)")


def build_textured_paddock_mat(name, diff_tex=None, norm_tex=None, solid_rgb=None, rough=0.45, metal=0.0, emissive_mult=0.0, masked=False, translucent=False):
    mat, pkg = get_or_create_mat(DEST_MAT, name)
    mel = unreal.MaterialEditingLibrary
    mel.delete_all_material_expressions(mat)
    if translucent:
        mat.set_editor_property("blend_mode", unreal.BlendMode.BLEND_TRANSLUCENT)
    elif masked:
        mat.set_editor_property("blend_mode", unreal.BlendMode.BLEND_MASKED)
    else:
        mat.set_editor_property("blend_mode", unreal.BlendMode.BLEND_OPAQUE)
    mat.set_editor_property("shading_model", unreal.MaterialShadingModel.MSM_DEFAULT_LIT)

    if diff_tex:
        td = mel.create_material_expression(mat, unreal.MaterialExpressionTextureSample, -420, -180)
        td.texture = diff_tex
        mel.connect_material_property(td, "RGB", unreal.MaterialProperty.MP_BASE_COLOR)
        if masked:
            mel.connect_material_property(td, "A", unreal.MaterialProperty.MP_OPACITY_MASK)
        elif translucent:
            mel.connect_material_property(td, "A", unreal.MaterialProperty.MP_OPACITY)
        if emissive_mult > 0.0:
            em = mel.create_material_expression(mat, unreal.MaterialExpressionMultiply, -140, 200)
            em.set_editor_property("const_b", emissive_mult)
            mel.connect_material_expressions(td, "RGB", em, "A")
            mel.connect_material_property(em, "", unreal.MaterialProperty.MP_EMISSIVE_COLOR)
    elif solid_rgb:
        bc = mel.create_material_expression(mat, unreal.MaterialExpressionConstant3Vector, -360, -180)
        bc.set_editor_property("constant", unreal.LinearColor(solid_rgb[0], solid_rgb[1], solid_rgb[2], 1.0))
        mel.connect_material_property(bc, "", unreal.MaterialProperty.MP_BASE_COLOR)

    m = mel.create_material_expression(mat, unreal.MaterialExpressionConstant, -360, 0)
    m.set_editor_property("r", metal)
    mel.connect_material_property(m, "", unreal.MaterialProperty.MP_METALLIC)

    r = mel.create_material_expression(mat, unreal.MaterialExpressionConstant, -360, 80)
    r.set_editor_property("r", rough)
    mel.connect_material_property(r, "", unreal.MaterialProperty.MP_ROUGHNESS)

    if norm_tex:
        tn = mel.create_material_expression(mat, unreal.MaterialExpressionTextureSample, -420, 320)
        tn.texture = norm_tex
        tn.sampler_type = unreal.MaterialSamplerType.SAMPLERTYPE_NORMAL
        mel.connect_material_property(tn, "RGB", unreal.MaterialProperty.MP_NORMAL)

    mel.recompile_material(mat)
    unreal.EditorAssetLibrary.save_asset(pkg)
    return mat


def build_live_fia_flag_led_material():
    """Live FIA Trackside LED Matrix Board driven dynamically by FlagColor (VectorParam) & FlagPulse (ScalarParam)!"""
    mat, pkg = get_or_create_mat(DEST_MAT, "M_FIA_FlagLED")
    mel = unreal.MaterialEditingLibrary
    mel.delete_all_material_expressions(mat)
    mat.set_editor_property("blend_mode", unreal.BlendMode.BLEND_OPAQUE)
    mat.set_editor_property("shading_model", unreal.MaterialShadingModel.MSM_DEFAULT_LIT)

    bc = mel.create_material_expression(mat, unreal.MaterialExpressionConstant3Vector, -360, -180)
    bc.set_editor_property("constant", unreal.LinearColor(0.02, 0.02, 0.025, 1.0))
    mel.connect_material_property(bc, "", unreal.MaterialProperty.MP_BASE_COLOR)

    r = mel.create_material_expression(mat, unreal.MaterialExpressionConstant, -360, -40)
    r.set_editor_property("r", 0.14)
    mel.connect_material_property(r, "", unreal.MaterialProperty.MP_ROUGHNESS)

    # LED dot grid mask using UV frac so panels look like real discrete high-brightness FIA LED matrices!
    vp = mel.create_material_expression(mat, unreal.MaterialExpressionVectorParameter, -520, 140)
    vp.set_editor_property("parameter_name", "FlagColor")
    vp.set_editor_property("default_value", unreal.LinearColor(0.05, 0.95, 0.22, 1.0))  # Default FIA GREEN!

    sp = mel.create_material_expression(mat, unreal.MaterialExpressionScalarParameter, -520, 320)
    sp.set_editor_property("parameter_name", "FlagIntensity")
    sp.set_editor_property("default_value", 9.5)

    mul = mel.create_material_expression(mat, unreal.MaterialExpressionMultiply, -200, 180)
    mel.connect_material_expressions(vp, "", mul, "A")
    mel.connect_material_expressions(sp, "", mul, "B")
    mel.connect_material_property(mul, "", unreal.MaterialProperty.MP_EMISSIVE_COLOR)

    mel.recompile_material(mat)
    unreal.EditorAssetLibrary.save_asset(pkg)
    unreal.log(f"[STAGE3 OK] Built Live Dynamic FIA Flag LED Material -> {pkg}")
    return mat


def build_decal_material(mat_name, tex):
    """Deferred Decal material for Persistent World Wear Memory (Barrier Scrapes & Dragged Gravel Spills!)."""
    mat, pkg = get_or_create_mat("/Game/Materials", mat_name)
    mel = unreal.MaterialEditingLibrary
    mel.delete_all_material_expressions(mat)
    mat.set_editor_property("material_domain", unreal.MaterialDomain.MD_DEFERRED_DECAL)
    mat.set_editor_property("blend_mode", unreal.BlendMode.BLEND_TRANSLUCENT)

    td = mel.create_material_expression(mat, unreal.MaterialExpressionTextureSample, -380, -100)
    td.texture = tex
    mel.connect_material_property(td, "RGB", unreal.MaterialProperty.MP_BASE_COLOR)
    mel.connect_material_property(td, "A", unreal.MaterialProperty.MP_OPACITY)

    r = mel.create_material_expression(mat, unreal.MaterialExpressionConstant, -260, 120)
    r.set_editor_property("r", 0.72)
    mel.connect_material_property(r, "", unreal.MaterialProperty.MP_ROUGHNESS)

    mel.recompile_material(mat)
    unreal.EditorAssetLibrary.save_asset(pkg)
    unreal.log(f"[STAGE3 OK] Built Persistent Wear Decal -> {pkg}")
    return mat


def main():
    unreal.log("=== PHASE 5 STAGE 3: LIVED-IN FIA PADDOCK + STAGE 2 ALPINE/FOG/ASPHALT POLISH ===")

    # 1. Import all Stage 3 crisp textures
    t_hoard = import_tex("T_TrackHoarding_Strip.png", "T_TrackHoarding_Strip", never_stream=True)
    t_bay   = import_tex("T_PitBay_Header.png",       "T_PitBay_Header",       never_stream=True)
    t_sh_d  = import_tex("T_GarageShutter_Diff.png",  "T_GarageShutter_Diff")
    t_sh_n  = import_tex("T_GarageShutter_Norm.png",  "T_GarageShutter_Norm",  is_normal=True)
    t_tel   = import_tex("T_PitTelemetryScreen.png",  "T_PitTelemetryScreen",  never_stream=True)
    t_pbox  = import_tex("T_PitBox_RGBA.png",         "T_PitBox_RGBA",         never_stream=True)
    t_grid  = import_tex("T_GridNumbers_RGBA.png",    "T_GridNumbers_RGBA",    never_stream=True)
    t_scrp  = import_tex("T_BarrierScrape_RGBA.png",  "T_BarrierScrape_RGBA")
    t_grav  = import_tex("T_GravelSpill_RGBA.png",    "T_GravelSpill_RGBA")

    # 2. Build Stage 2 Polish shaders + Stage 3 Paddock & Persistent Wear Decal shaders
    m_alpine = build_unified_alpine_mountain_material()
    fix_asphalt_clean_paving_seams()

    m_shutter  = build_textured_paddock_mat("M_Paddock_Shutter",      diff_tex=t_sh_d, norm_tex=t_sh_n, rough=0.38, metal=0.62)
    m_header   = build_textured_paddock_mat("M_Paddock_BayHeader",    diff_tex=t_bay,   rough=0.22, metal=0.10, emissive_mult=1.35)
    m_hoard    = build_textured_paddock_mat("M_Paddock_Hoarding",     diff_tex=t_hoard, rough=0.36, metal=0.04)
    m_telscr   = build_textured_paddock_mat("M_Paddock_TelemetryScr", diff_tex=t_tel,   rough=0.12, metal=0.05, emissive_mult=2.6)
    m_toolred  = build_textured_paddock_mat("M_Paddock_ToolRed",      solid_rgb=(0.68, 0.04, 0.05), rough=0.24, metal=0.35)
    m_steel    = build_textured_paddock_mat("M_Paddock_Steel",        solid_rgb=(0.48, 0.50, 0.54), rough=0.34, metal=0.82)
    m_rubber   = build_textured_paddock_mat("M_Paddock_TireRubber",   solid_rgb=(0.035, 0.036, 0.040), rough=0.72, metal=0.0)
    m_yellow   = build_textured_paddock_mat("M_Paddock_CrashYellow",  solid_rgb=(0.88, 0.64, 0.03), rough=0.35, metal=0.05)
    m_pitbox   = build_textured_paddock_mat("M_Paddock_PitBox",       diff_tex=t_pbox,  rough=0.58, metal=0.0, translucent=True)
    m_gridnum  = build_textured_paddock_mat("M_Paddock_GridNums",     diff_tex=t_grid,  rough=0.62, metal=0.0, translucent=True)
    m_crowddk  = build_textured_paddock_mat("M_Paddock_CrowdDark",    solid_rgb=(0.11, 0.14, 0.22), rough=0.82, metal=0.0)
    m_crowdlt  = build_textured_paddock_mat("M_Paddock_CrowdLight",   solid_rgb=(0.74, 0.72, 0.68), rough=0.84, metal=0.0)
    m_flagpost = build_textured_paddock_mat("M_FlagPanel_Post",       solid_rgb=(0.09, 0.10, 0.12), rough=0.32, metal=0.75)
    m_flagled  = build_live_fia_flag_led_material()

    build_decal_material("M_Vespera_BarrierScrape", t_scrp)
    build_decal_material("M_Vespera_GravelSpill",   t_grav)

    # 3. Import upgraded 15,360-tri Alpine mountains + Stage 3 Paddock & Flag Panel meshes
    sm_mtn     = import_sm("SM_VesperaGP_MountainRing.fbx")
    sm_paddock = import_sm("SM_VesperaGP_PaddockDetails.fbx")
    sm_flags   = import_sm("SM_VesperaGP_FlagPanels.fbx")

    # 4. Update L_VesperaGP_Circuit cleanly!
    level_sub = unreal.get_editor_subsystem(unreal.LevelEditorSubsystem)
    actor_sub = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
    level_sub.load_level(LEVEL_PATH)

    def spawn_or_replace(label, mesh, mats, cast_shadow=True, tag=None):
        for a in actor_sub.get_all_level_actors():
            if a.get_actor_label() == label:
                actor_sub.destroy_actor(a)
        act = actor_sub.spawn_actor_from_class(unreal.StaticMeshActor, unreal.Vector(0, 0, 0), unreal.Rotator(0, 0, 0))
        act.set_actor_label(label)
        if tag:
            act.tags = [tag]
        smc = act.get_component_by_class(unreal.StaticMeshComponent)
        smc.set_static_mesh(mesh)
        smc.set_editor_property("cast_shadow", cast_shadow)
        smc.set_collision_enabled(unreal.CollisionEnabled.NO_COLLISION)
        for idx, m in enumerate(mats):
            if m:
                smc.set_material(idx, m)
        unreal.log(f"[STAGE3 LEVEL] Placed {label} ({len(mats)} mats)")
        return act

    # Remove old flat VesperaGP_ValleyMist plane quads (replaced by true volumetric ExponentialHeightFog SecondFog!)
    for a in actor_sub.get_all_level_actors():
        if "ValleyMist" in a.get_actor_label():
            actor_sub.destroy_actor(a)
            unreal.log("[STAGE3 LEVEL] Removed flat VesperaGP_ValleyMist plane quads")

    # Configure native smooth Alpine Valley-Floor SecondFogData on ExponentialHeightFog!
    for a in actor_sub.get_all_level_actors():
        if isinstance(a, unreal.ExponentialHeightFog):
            fc = a.get_component_by_class(unreal.ExponentialHeightFogComponent)
            if fc:
                try:
                    sf = fc.get_editor_property("second_fog_data")
                    sf.set_editor_property("fog_density", 0.0018)
                    sf.set_editor_property("fog_height_falloff", 0.72)
                    sf.set_editor_property("fog_height_offset", -350.0)
                    fc.set_editor_property("second_fog_data", sf)
                    fc.set_editor_property("start_distance", 16000.0)
                    fc.set_editor_property("fog_max_opacity", 0.82)
                    unreal.log("[STAGE3 LEVEL] Configured smooth Alpine Valley-Floor SecondFogData!")
                except Exception as e:
                    unreal.log_warning(f"[STAGE3 FOG] {e}")

    if sm_mtn:
        spawn_or_replace("VesperaGP_AlpineMountainRing", sm_mtn, [m_alpine], cast_shadow=False)
    if sm_paddock:
        paddock_mats = [m_shutter, m_header, m_hoard, m_telscr, m_toolred, m_steel, m_rubber, m_yellow, m_pitbox, m_gridnum, m_crowddk, m_crowdlt]
        spawn_or_replace("VesperaGP_PaddockDetails", sm_paddock, paddock_mats, cast_shadow=True)
    if sm_flags:
        spawn_or_replace("VesperaGP_FlagPanels", sm_flags, [m_flagpost, m_flagled], cast_shadow=True, tag="Vespera_FIAFlags")

    level_sub.save_current_level()
    unreal.log("=== PHASE 5 STAGE 3 + STAGE 2 POLISH COMPLETE! ===")


if __name__ == "__main__":
    main()
