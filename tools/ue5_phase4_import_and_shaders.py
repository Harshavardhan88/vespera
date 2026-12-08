"""
Project Vespera — Phase 4.3 & 4.4 Next-Gen PBR Texture/HDRI Importer, Multi-Layer Circuit Shaders,
Botanical Foliage Shaders, 4K HDRI SkyDome & Dual-Lobe ClearCoat Automotive Shader Overhaul.
"""
import json
import os
import unreal

RAW_PBR_ROOT = r"V:\VesperaStudio\Project\VesperaUE5\RawAssets\PBR_Phase4"
RAW_TRACK_DIR = r"V:\VesperaStudio\Project\VesperaUE5\RawAssets\Track"
MANIFEST_PATH = os.path.join(RAW_PBR_ROOT, "phase4_assets_manifest.json")
GEN_TEX_DIR = os.path.join(RAW_PBR_ROOT, "Generated")

DEST_TEX = "/Game/Textures/Phase4"
DEST_HDRI = "/Game/Textures/Phase4/HDRI"
DEST_MAT = "/Game/Materials/TrackGP"
DEST_TRACK = "/Game/Track/VesperaGP"


def import_texture(file_path, dest_dir, asset_name, is_normal=False, is_linear=False):
    assert os.path.exists(file_path), f"Missing texture file: {file_path}"
    full_path = f"{dest_dir}/{asset_name}"
    task = unreal.AssetImportTask()
    task.filename = file_path
    task.destination_path = dest_dir
    task.destination_name = asset_name
    task.replace_existing = True
    task.automated = True
    task.save = True
    unreal.AssetToolsHelpers.get_asset_tools().import_asset_tasks([task])

    tex = unreal.EditorAssetLibrary.load_asset(full_path)
    assert tex is not None, f"Failed to load imported texture: {full_path}"
    if is_normal:
        tex.set_editor_property("compression_settings", unreal.TextureCompressionSettings.TC_NORMALMAP)
        tex.set_editor_property("srgb", False)
    elif is_linear:
        tex.set_editor_property("srgb", False)
    unreal.EditorAssetLibrary.save_asset(full_path)
    return tex


def get_or_create_mat(dest_dir, name):
    full_path = f"{dest_dir}/{name}"
    if unreal.EditorAssetLibrary.does_asset_exist(full_path):
        mat = unreal.EditorAssetLibrary.load_asset(full_path)
    else:
        mat = unreal.AssetToolsHelpers.get_asset_tools().create_asset(
            name, dest_dir, unreal.Material, unreal.MaterialFactoryNew()
        )
    return mat, full_path


def make_tex_sample(mel, mat, tex, x, y, tc_node=None, is_normal=False, is_linear=False):
    node = mel.create_material_expression(mat, unreal.MaterialExpressionTextureSample, x, y)
    node.texture = tex
    if is_normal:
        node.sampler_type = unreal.MaterialSamplerType.SAMPLERTYPE_NORMAL
    elif is_linear:
        node.sampler_type = unreal.MaterialSamplerType.SAMPLERTYPE_LINEAR_COLOR
    if tc_node is not None:
        mel.connect_material_expressions(tc_node, "", node, "UVs")
    return node


def build_nextgen_gp_asphalt(tex_asph2, pm_tarmac):
    """Dual-scale anti-tiling 2K Asphalt + World-Position Noise Reflective Rainwater Puddles!"""
    mat, path = get_or_create_mat(DEST_MAT, "M_GP_Asphalt_2K")
    mel = unreal.MaterialEditingLibrary
    mel.delete_all_material_expressions(mat)
    mat.set_editor_property("blend_mode", unreal.BlendMode.BLEND_OPAQUE)
    mat.set_editor_property("shading_model", unreal.MaterialShadingModel.MSM_DEFAULT_LIT)

    # Primary fine asphalt UVs (1.0x) + Macro breakup UVs (0.14x -> zero visible tiling at 350 km/h!)
    tc_fine = mel.create_material_expression(mat, unreal.MaterialExpressionTextureCoordinate, -1100, -200)
    tc_fine.set_editor_property("u_tiling", 1.0)
    tc_fine.set_editor_property("v_tiling", 1.0)

    tc_macro = mel.create_material_expression(mat, unreal.MaterialExpressionTextureCoordinate, -1100, 120)
    tc_macro.set_editor_property("u_tiling", 0.14)
    tc_macro.set_editor_property("v_tiling", 0.14)

    wet_param = mel.create_material_expression(mat, unreal.MaterialExpressionScalarParameter, -900, -520)
    wet_param.set_editor_property("parameter_name", "Wetness")
    wet_param.set_editor_property("default_value", 0.0)

    # World-space Simplex noise -> organic rainwater puddles (only active when Wetness > 0!)
    wpos = mel.create_material_expression(mat, unreal.MaterialExpressionWorldPosition, -1200, -680)
    puddle_noise = mel.create_material_expression(mat, unreal.MaterialExpressionNoise, -960, -680)
    puddle_noise.set_editor_property("scale", 0.0014)
    puddle_noise.set_editor_property("levels", 3)
    puddle_noise.set_editor_property("output_min", 0.0)
    puddle_noise.set_editor_property("output_max", 1.0)
    mel.connect_material_expressions(wpos, "", puddle_noise, "Position")

    # Sharpen noise into distinct reflective puddle pools: saturate((noise - 0.42) * 4.5) * Wetness
    p_sub = mel.create_material_expression(mat, unreal.MaterialExpressionSubtract, -740, -680)
    p_sub.set_editor_property("const_b", 0.42)
    mel.connect_material_expressions(puddle_noise, "", p_sub, "A")

    p_mul = mel.create_material_expression(mat, unreal.MaterialExpressionMultiply, -580, -680)
    p_mul.set_editor_property("const_b", 4.5)
    mel.connect_material_expressions(p_sub, "", p_mul, "A")

    p_sat = mel.create_material_expression(mat, unreal.MaterialExpressionSaturate, -420, -680)
    mel.connect_material_expressions(p_mul, "", p_sat, "")

    puddle_mask = mel.create_material_expression(mat, unreal.MaterialExpressionMultiply, -240, -600)
    mel.connect_material_expressions(p_sat, "", puddle_mask, "A")
    mel.connect_material_expressions(wet_param, "", puddle_mask, "B")

    # Load primary Asphalt02 + secondary PolyHaven TrackAsphalt2
    d1 = unreal.EditorAssetLibrary.load_asset("/Game/Textures/PBR/Asphalt02/asphalt_02_diff_2k")
    r1 = unreal.EditorAssetLibrary.load_asset("/Game/Textures/PBR/Asphalt02/asphalt_02_rough_2k")
    n1 = unreal.EditorAssetLibrary.load_asset("/Game/Textures/PBR/Asphalt02/asphalt_02_nor_gl_2k")

    td1 = make_tex_sample(mel, mat, d1, -820, -260, tc_fine)
    td2 = make_tex_sample(mel, mat, tex_asph2["diff"], -820, -40, tc_macro)

    # Blend fine + macro asphalt for rich organic road grain
    blend_diff = mel.create_material_expression(mat, unreal.MaterialExpressionLinearInterpolate, -540, -180)
    blend_diff.set_editor_property("const_alpha", 0.36)
    mel.connect_material_expressions(td1, "RGB", blend_diff, "A")
    mel.connect_material_expressions(td2, "RGB", blend_diff, "B")

    dry_col = mel.create_material_expression(mat, unreal.MaterialExpressionMultiply, -340, -240)
    dry_col.set_editor_property("const_b", 0.44)
    mel.connect_material_expressions(blend_diff, "", dry_col, "A")

    wet_col = mel.create_material_expression(mat, unreal.MaterialExpressionMultiply, -340, -110)
    wet_col.set_editor_property("const_b", 0.16)
    mel.connect_material_expressions(blend_diff, "", wet_col, "A")

    final_col = mel.create_material_expression(mat, unreal.MaterialExpressionLinearInterpolate, -100, -180)
    mel.connect_material_expressions(dry_col, "", final_col, "A")
    mel.connect_material_expressions(wet_col, "", final_col, "B")
    mel.connect_material_expressions(wet_param, "", final_col, "Alpha")
    mel.connect_material_property(final_col, "", unreal.MaterialProperty.MP_BASE_COLOR)

    # Roughness: Dry aggregate (0.65..0.88) -> Damp wet tarmac (0.28) -> Mirror rainwater puddle (0.03)!
    tr1 = make_tex_sample(mel, mat, r1, -820, 180, tc_fine)
    tr2 = make_tex_sample(mel, mat, tex_asph2["rough"], -820, 380, tc_macro, is_linear=True)
    blend_r = mel.create_material_expression(mat, unreal.MaterialExpressionLinearInterpolate, -540, 220)
    blend_r.set_editor_property("const_alpha", 0.35)
    mel.connect_material_expressions(tr1, "R", blend_r, "A")
    mel.connect_material_expressions(tr2, "R", blend_r, "B")

    damp_r = mel.create_material_expression(mat, unreal.MaterialExpressionLinearInterpolate, -300, 180)
    damp_r.set_editor_property("const_b", 0.28)
    mel.connect_material_expressions(blend_r, "", damp_r, "A")
    mel.connect_material_expressions(wet_param, "", damp_r, "Alpha")

    puddle_r = mel.create_material_expression(mat, unreal.MaterialExpressionLinearInterpolate, -80, 140)
    puddle_r.set_editor_property("const_b", 0.03)
    mel.connect_material_expressions(damp_r, "", puddle_r, "A")
    mel.connect_material_expressions(puddle_mask, "", puddle_r, "Alpha")
    mel.connect_material_property(puddle_r, "", unreal.MaterialProperty.MP_ROUGHNESS)

    # Specular boost in wet puddles
    spec_l = mel.create_material_expression(mat, unreal.MaterialExpressionLinearInterpolate, -80, 280)
    spec_l.set_editor_property("const_a", 0.48)
    spec_l.set_editor_property("const_b", 0.96)
    mel.connect_material_expressions(puddle_mask, "", spec_l, "Alpha")
    mel.connect_material_property(spec_l, "", unreal.MaterialProperty.MP_SPECULAR)

    # Normal: crisp aggregate asphalt flattened smoothly to (0,0,1) inside standing puddles!
    tn1 = make_tex_sample(mel, mat, n1, -600, 480, tc_fine, is_normal=True)
    flat_n = mel.create_material_expression(mat, unreal.MaterialExpressionConstant3Vector, -600, 680)
    flat_n.set_editor_property("constant", unreal.LinearColor(0.0, 0.0, 1.0, 1.0))
    puddle_n = mel.create_material_expression(mat, unreal.MaterialExpressionLinearInterpolate, -100, 480)
    mel.connect_material_expressions(tn1, "RGB", puddle_n, "A")
    mel.connect_material_expressions(flat_n, "", puddle_n, "B")
    mel.connect_material_expressions(puddle_mask, "", puddle_n, "Alpha")
    mel.connect_material_property(puddle_n, "", unreal.MaterialProperty.MP_NORMAL)

    if pm_tarmac:
        mat.set_editor_property("phys_material", pm_tarmac)
    mel.recompile_material(mat)
    unreal.EditorAssetLibrary.save_asset(path)
    unreal.log("[VESPERA][P4 MAT] Upgraded M_GP_Asphalt_2K (Dual-Scale + World Noise Puddles)!")
    return mat


def build_slope_blended_valley_terrain(tex_grass, tex_cliff):
    """Real 2K Alpine Meadow Grass blended automatically into 2K Cliff Rock on steeper valley hills!"""
    mat, path = get_or_create_mat(DEST_MAT, "M_GP_GrassValley")
    mel = unreal.MaterialEditingLibrary
    mel.delete_all_material_expressions(mat)

    # World-space XY tiling (clean zero-stretch projection across the entire 3.6km x 2.8km terrain!)
    wpos = mel.create_material_expression(mat, unreal.MaterialExpressionWorldPosition, -1240, 0)
    cm_xy = mel.create_material_expression(mat, unreal.MaterialExpressionComponentMask, -1020, 0)
    cm_xy.set_editor_property("r", True)
    cm_xy.set_editor_property("g", True)
    cm_xy.set_editor_property("b", False)
    cm_xy.set_editor_property("a", False)
    mel.connect_material_expressions(wpos, "", cm_xy, "")

    uv_grass = mel.create_material_expression(mat, unreal.MaterialExpressionMultiply, -820, -140)
    uv_grass.set_editor_property("const_b", 0.00055)  # ~18m crisp grass tile
    mel.connect_material_expressions(cm_xy, "", uv_grass, "A")

    uv_cliff = mel.create_material_expression(mat, unreal.MaterialExpressionMultiply, -820, 220)
    uv_cliff.set_editor_property("const_b", 0.00038)  # ~26m alpine rock tile
    mel.connect_material_expressions(cm_xy, "", uv_cliff, "A")

    # Slope mask from VertexNormalWS.Z -> rock appears on hills > 14 deg slope!
    vnorm = mel.create_material_expression(mat, unreal.MaterialExpressionVertexNormalWS, -1040, -480)
    cm_z = mel.create_material_expression(mat, unreal.MaterialExpressionComponentMask, -840, -480)
    cm_z.set_editor_property("r", False)
    cm_z.set_editor_property("g", False)
    cm_z.set_editor_property("b", True)
    cm_z.set_editor_property("a", False)
    mel.connect_material_expressions(vnorm, "", cm_z, "")

    # slope_rock = saturate((0.975 - Nz) * 14.0)
    sub_s = mel.create_material_expression(mat, unreal.MaterialExpressionSubtract, -620, -480)
    sub_s.set_editor_property("const_a", 0.975)
    mel.connect_material_expressions(cm_z, "", sub_s, "B")

    mul_s = mel.create_material_expression(mat, unreal.MaterialExpressionMultiply, -440, -480)
    mul_s.set_editor_property("const_b", 14.0)
    mel.connect_material_expressions(sub_s, "", mul_s, "A")

    rock_mask = mel.create_material_expression(mat, unreal.MaterialExpressionSaturate, -260, -480)
    mel.connect_material_expressions(mul_s, "", rock_mask, "")

    # Sample Grass & Cliff Diffuse (tint meadow rich European Alpine green!)
    gd = make_tex_sample(mel, mat, tex_grass["diff"], -580, -240, uv_grass)
    gtint = mel.create_material_expression(mat, unreal.MaterialExpressionConstant3Vector, -580, -40)
    gtint.set_editor_property("constant", unreal.LinearColor(0.58, 0.84, 0.42, 1.0))
    gmul = mel.create_material_expression(mat, unreal.MaterialExpressionMultiply, -340, -180)
    mel.connect_material_expressions(gd, "RGB", gmul, "A")
    mel.connect_material_expressions(gtint, "", gmul, "B")

    cd = make_tex_sample(mel, mat, tex_cliff["diff"], -580, 140, uv_cliff)
    cmul = mel.create_material_expression(mat, unreal.MaterialExpressionMultiply, -340, 140)
    cmul.set_editor_property("const_b", 0.72)
    mel.connect_material_expressions(cd, "RGB", cmul, "A")

    lerp_col = mel.create_material_expression(mat, unreal.MaterialExpressionLinearInterpolate, -80, -120)
    mel.connect_material_expressions(gmul, "", lerp_col, "A")
    mel.connect_material_expressions(cmul, "", lerp_col, "B")
    mel.connect_material_expressions(rock_mask, "", lerp_col, "Alpha")
    mel.connect_material_property(lerp_col, "", unreal.MaterialProperty.MP_BASE_COLOR)

    # Roughness
    gr = make_tex_sample(mel, mat, tex_grass["rough"], -580, 360, uv_grass, is_linear=True)
    cr = make_tex_sample(mel, mat, tex_cliff["rough"], -580, 540, uv_cliff, is_linear=True)
    lerp_r = mel.create_material_expression(mat, unreal.MaterialExpressionLinearInterpolate, -80, 380)
    mel.connect_material_expressions(gr, "R", lerp_r, "A")
    mel.connect_material_expressions(cr, "R", lerp_r, "B")
    mel.connect_material_expressions(rock_mask, "", lerp_r, "Alpha")
    mel.connect_material_property(lerp_r, "", unreal.MaterialProperty.MP_ROUGHNESS)

    # Normal
    gn = make_tex_sample(mel, mat, tex_grass["nor"], -580, 740, uv_grass, is_normal=True)
    cn = make_tex_sample(mel, mat, tex_cliff["nor"], -580, 920, uv_cliff, is_normal=True)
    lerp_n = mel.create_material_expression(mat, unreal.MaterialExpressionLinearInterpolate, -80, 760)
    mel.connect_material_expressions(gn, "RGB", lerp_n, "A")
    mel.connect_material_expressions(cn, "RGB", lerp_n, "B")
    mel.connect_material_expressions(rock_mask, "", lerp_n, "Alpha")
    mel.connect_material_property(lerp_n, "", unreal.MaterialProperty.MP_NORMAL)

    mel.recompile_material(mat)
    unreal.EditorAssetLibrary.save_asset(path)
    unreal.log("[VESPERA][P4 MAT] Upgraded M_GP_GrassValley (World-Projected 2K Grass + Alpine Cliff Slope Blend)!")
    return mat


def build_pbr_pack_mat(dest_dir, name, pack, uv_tile=1.0, tint_rgb=(1.0, 1.0, 1.0), metallic_const=None, phys_mat=None):
    mat, path = get_or_create_mat(dest_dir, name)
    mel = unreal.MaterialEditingLibrary
    mel.delete_all_material_expressions(mat)

    tc = mel.create_material_expression(mat, unreal.MaterialExpressionTextureCoordinate, -740, 0)
    tc.set_editor_property("u_tiling", uv_tile)
    tc.set_editor_property("v_tiling", uv_tile)

    td = make_tex_sample(mel, mat, pack["diff"], -440, -180, tc)
    if tint_rgb != (1.0, 1.0, 1.0):
        tcol = mel.create_material_expression(mat, unreal.MaterialExpressionConstant3Vector, -440, -340)
        tcol.set_editor_property("constant", unreal.LinearColor(tint_rgb[0], tint_rgb[1], tint_rgb[2], 1.0))
        tmul = mel.create_material_expression(mat, unreal.MaterialExpressionMultiply, -140, -180)
        mel.connect_material_expressions(td, "RGB", tmul, "A")
        mel.connect_material_expressions(tcol, "", tmul, "B")
        mel.connect_material_property(tmul, "", unreal.MaterialProperty.MP_BASE_COLOR)
    else:
        mel.connect_material_property(td, "RGB", unreal.MaterialProperty.MP_BASE_COLOR)

    if "rough" in pack:
        tr = make_tex_sample(mel, mat, pack["rough"], -440, 60, tc, is_linear=True)
        mel.connect_material_property(tr, "R", unreal.MaterialProperty.MP_ROUGHNESS)
    if "nor" in pack:
        tn = make_tex_sample(mel, mat, pack["nor"], -440, 280, tc, is_normal=True)
        mel.connect_material_property(tn, "RGB", unreal.MaterialProperty.MP_NORMAL)
    if "metal" in pack:
        tm = make_tex_sample(mel, mat, pack["metal"], -440, 480, tc, is_linear=True)
        mel.connect_material_property(tm, "R", unreal.MaterialProperty.MP_METALLIC)
    elif metallic_const is not None:
        mc = mel.create_material_expression(mat, unreal.MaterialExpressionConstant, -260, 460)
        mc.set_editor_property("r", metallic_const)
        mel.connect_material_property(mc, "", unreal.MaterialProperty.MP_METALLIC)

    if phys_mat:
        mat.set_editor_property("phys_material", phys_mat)
    mel.recompile_material(mat)
    unreal.EditorAssetLibrary.save_asset(path)
    return mat


def build_kerb_mat(name, base_rgb, t_scuff, t_rough, t_norm, pm_kerb):
    mat, path = get_or_create_mat("/Game/Materials", name)
    mel = unreal.MaterialEditingLibrary
    mel.delete_all_material_expressions(mat)

    tc = mel.create_material_expression(mat, unreal.MaterialExpressionTextureCoordinate, -740, 0)
    tc.set_editor_property("u_tiling", 1.0)
    tc.set_editor_property("v_tiling", 1.0)

    c_paint = mel.create_material_expression(mat, unreal.MaterialExpressionConstant3Vector, -460, -280)
    c_paint.set_editor_property("constant", unreal.LinearColor(base_rgb[0], base_rgb[1], base_rgb[2], 1.0))
    ts = make_tex_sample(mel, mat, t_scuff, -460, -100, tc)
    cmul = mel.create_material_expression(mat, unreal.MaterialExpressionMultiply, -150, -180)
    mel.connect_material_expressions(c_paint, "", cmul, "A")
    mel.connect_material_expressions(ts, "RGB", cmul, "B")
    mel.connect_material_property(cmul, "", unreal.MaterialProperty.MP_BASE_COLOR)

    tr = make_tex_sample(mel, mat, t_rough, -460, 120, tc, is_linear=True)
    mel.connect_material_property(tr, "R", unreal.MaterialProperty.MP_ROUGHNESS)

    tn = make_tex_sample(mel, mat, t_norm, -460, 320, tc, is_normal=True)
    mel.connect_material_property(tn, "RGB", unreal.MaterialProperty.MP_NORMAL)

    if pm_kerb:
        mat.set_editor_property("phys_material", pm_kerb)
    mel.recompile_material(mat)
    unreal.EditorAssetLibrary.save_asset(path)
    return mat


def build_sign_mat(name, tex, rough=0.35, emissive_boost=0.0):
    mat, path = get_or_create_mat(DEST_MAT, name)
    mel = unreal.MaterialEditingLibrary
    mel.delete_all_material_expressions(mat)
    td = make_tex_sample(mel, mat, tex, -360, -120)
    mel.connect_material_property(td, "RGB", unreal.MaterialProperty.MP_BASE_COLOR)
    r = mel.create_material_expression(mat, unreal.MaterialExpressionConstant, -260, 100)
    r.set_editor_property("r", rough)
    mel.connect_material_property(r, "", unreal.MaterialProperty.MP_ROUGHNESS)
    if emissive_boost > 0.0:
        em = mel.create_material_expression(mat, unreal.MaterialExpressionMultiply, -120, 220)
        em.set_editor_property("const_b", emissive_boost)
        mel.connect_material_expressions(td, "RGB", em, "A")
        mel.connect_material_property(em, "", unreal.MaterialProperty.MP_EMISSIVE_COLOR)
    mel.recompile_material(mat)
    unreal.EditorAssetLibrary.save_asset(path)
    return mat


def build_masked_card_mat(name, tex_rgba, rough=0.68, metallic=0.0, foliage_subsurface=False):
    mat, path = get_or_create_mat(DEST_MAT, name)
    mel = unreal.MaterialEditingLibrary
    mel.delete_all_material_expressions(mat)
    mat.set_editor_property("blend_mode", unreal.BlendMode.BLEND_MASKED)
    mat.set_editor_property("two_sided", True)
    if foliage_subsurface:
        mat.set_editor_property("shading_model", unreal.MaterialShadingModel.MSM_TWO_SIDED_FOLIAGE)
    else:
        mat.set_editor_property("shading_model", unreal.MaterialShadingModel.MSM_DEFAULT_LIT)

    td = make_tex_sample(mel, mat, tex_rgba, -420, -140)
    mel.connect_material_property(td, "RGB", unreal.MaterialProperty.MP_BASE_COLOR)
    mel.connect_material_property(td, "A", unreal.MaterialProperty.MP_OPACITY_MASK)

    r = mel.create_material_expression(mat, unreal.MaterialExpressionConstant, -260, 120)
    r.set_editor_property("r", rough)
    mel.connect_material_property(r, "", unreal.MaterialProperty.MP_ROUGHNESS)

    m = mel.create_material_expression(mat, unreal.MaterialExpressionConstant, -260, 220)
    m.set_editor_property("r", metallic)
    mel.connect_material_property(m, "", unreal.MaterialProperty.MP_METALLIC)

    if foliage_subsurface:
        ss = mel.create_material_expression(mat, unreal.MaterialExpressionMultiply, -140, 320)
        ss.set_editor_property("const_b", 0.32)
        mel.connect_material_expressions(td, "RGB", ss, "A")
        mel.connect_material_property(ss, "", unreal.MaterialProperty.MP_SUBSURFACE_COLOR)

    mel.recompile_material(mat)
    unreal.EditorAssetLibrary.save_asset(path)
    return mat


def build_rubber_groove_mat(tex_rgba):
    mat, path = get_or_create_mat(DEST_MAT, "M_GP_RubberGroove")
    mel = unreal.MaterialEditingLibrary
    mel.delete_all_material_expressions(mat)
    mat.set_editor_property("blend_mode", unreal.BlendMode.BLEND_TRANSLUCENT)
    mat.set_editor_property("shading_model", unreal.MaterialShadingModel.MSM_DEFAULT_LIT)

    td = make_tex_sample(mel, mat, tex_rgba, -380, -120)
    mel.connect_material_property(td, "RGB", unreal.MaterialProperty.MP_BASE_COLOR)
    mel.connect_material_property(td, "A", unreal.MaterialProperty.MP_OPACITY)
    r = mel.create_material_expression(mat, unreal.MaterialExpressionConstant, -260, 120)
    r.set_editor_property("r", 0.34)
    mel.connect_material_property(r, "", unreal.MaterialProperty.MP_ROUGHNESS)
    mel.recompile_material(mat)
    unreal.EditorAssetLibrary.save_asset(path)
    return mat


def build_hdri_skydome_mat(cube_day, cube_sunset, cube_night):
    """Unlit Seamless 4K HDRI SkyDome Cubemap Shader switching cleanly across Day(0)/Sunset(1)/Night(2)!"""
    mat, path = get_or_create_mat(DEST_MAT, "M_GP_SkyDome_HDRI")
    mel = unreal.MaterialEditingLibrary
    mel.delete_all_material_expressions(mat)
    mat.set_editor_property("blend_mode", unreal.BlendMode.BLEND_OPAQUE)
    mat.set_editor_property("shading_model", unreal.MaterialShadingModel.MSM_UNLIT)
    mat.set_editor_property("two_sided", True)

    # Direction vector = Normalize(WorldPosition) -> zero polar pinch, zero horizon seam!
    wpos = mel.create_material_expression(mat, unreal.MaterialExpressionWorldPosition, -1100, 0)
    norm_dir = mel.create_material_expression(mat, unreal.MaterialExpressionNormalize, -880, 0)
    mel.connect_material_expressions(wpos, "", norm_dir, "VectorInput")

    t_day = make_tex_sample(mel, mat, cube_day, -620, -280, norm_dir, is_linear=True)
    t_sun = make_tex_sample(mel, mat, cube_sunset, -620, 0, norm_dir, is_linear=True)
    t_ngt = make_tex_sample(mel, mat, cube_night, -620, 280, norm_dir, is_linear=True)

    # Exposure-balance each real 4K HDRI so clouds & golden sunset skies stay crisp and rich under ACES!
    e_day = mel.create_material_expression(mat, unreal.MaterialExpressionMultiply, -380, -280)
    e_day.set_editor_property("const_b", 0.48)
    mel.connect_material_expressions(t_day, "RGB", e_day, "A")

    e_sun = mel.create_material_expression(mat, unreal.MaterialExpressionMultiply, -380, 0)
    e_sun.set_editor_property("const_b", 0.65)
    mel.connect_material_expressions(t_sun, "RGB", e_sun, "A")

    e_ngt = mel.create_material_expression(mat, unreal.MaterialExpressionMultiply, -380, 280)
    e_ngt.set_editor_property("const_b", 0.55)
    mel.connect_material_expressions(t_ngt, "RGB", e_ngt, "A")

    # ScalarParameter TimeOfDayIndex: 0 = Day, 1 = Sunset, 2 = Night
    tod = mel.create_material_expression(mat, unreal.MaterialExpressionScalarParameter, -620, -480)
    tod.set_editor_property("parameter_name", "TimeOfDayIndex")
    tod.set_editor_property("default_value", 0.0)

    a_sun = mel.create_material_expression(mat, unreal.MaterialExpressionSaturate, -380, -480)
    mel.connect_material_expressions(tod, "", a_sun, "")

    sub_n = mel.create_material_expression(mat, unreal.MaterialExpressionSubtract, -420, -380)
    sub_n.set_editor_property("const_b", 1.0)
    mel.connect_material_expressions(tod, "", sub_n, "A")
    a_ngt = mel.create_material_expression(mat, unreal.MaterialExpressionSaturate, -240, -380)
    mel.connect_material_expressions(sub_n, "", a_ngt, "")

    l1 = mel.create_material_expression(mat, unreal.MaterialExpressionLinearInterpolate, -140, -140)
    mel.connect_material_expressions(e_day, "", l1, "A")
    mel.connect_material_expressions(e_sun, "", l1, "B")
    mel.connect_material_expressions(a_sun, "", l1, "Alpha")

    l2 = mel.create_material_expression(mat, unreal.MaterialExpressionLinearInterpolate, 60, 40)
    mel.connect_material_expressions(l1, "", l2, "A")
    mel.connect_material_expressions(e_ngt, "", l2, "B")
    mel.connect_material_expressions(a_ngt, "", l2, "Alpha")

    mel.connect_material_property(l2, "", unreal.MaterialProperty.MP_EMISSIVE_COLOR)
    mel.recompile_material(mat)
    unreal.EditorAssetLibrary.save_asset(path)
    unreal.log("[VESPERA][P4 MAT] Built Seamless 4K HDRI Dynamic SkyDome Shader -> M_GP_SkyDome_HDRI!")
    return mat


def import_and_map_static_mesh(fbx_name, mat_map, use_complex_collision=False):
    src = os.path.join(RAW_TRACK_DIR, f"{fbx_name}.fbx")
    assert os.path.exists(src), f"Missing FBX: {src}"
    task = unreal.AssetImportTask()
    task.filename = src
    task.destination_path = DEST_TRACK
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
    sm_data.normal_import_method = unreal.FBXNormalImportMethod.FBXNIM_IMPORT_NORMALS_AND_TANGENTS
    task.options = opts
    unreal.AssetToolsHelpers.get_asset_tools().import_asset_tasks([task])

    asset_path = f"{DEST_TRACK}/{fbx_name}"
    mesh = unreal.EditorAssetLibrary.load_asset(asset_path)
    assert mesh is not None, f"Failed to load mesh: {asset_path}"

    static_mats = mesh.get_editor_property("static_materials")
    for idx, smat in enumerate(static_mats):
        slot_name = str(smat.get_editor_property("material_slot_name"))
        chosen = None
        for key, mobj in mat_map.items():
            if key.lower() in slot_name.lower():
                chosen = mobj
                break
        if chosen:
            mesh.set_material(idx, chosen)
            unreal.log(f"  [P4 MESH MAT] {fbx_name}[{idx}] '{slot_name}' -> {chosen.get_name()}")
        else:
            unreal.log_warning(f"  [P4 WARN] Unmatched slot '{slot_name}' on {fbx_name}")

    if use_complex_collision:
        bs = mesh.get_editor_property("body_setup")
        if bs:
            bs.set_editor_property("collision_trace_flag", unreal.CollisionTraceFlag.CTF_USE_COMPLEX_AS_SIMPLE)

    unreal.EditorAssetLibrary.save_asset(asset_path)
    return mesh


def upgrade_hero_car_automotive_shaders(t_carbon_norm, t_carbon_rough):
    """Upgrade ALL 3 Hero Cars: True Dual-Lobe ClearCoat (CC=1.0, CCR=0.035), 2K Carbon Twill, Matte Slick Tires!"""
    mel = unreal.MaterialEditingLibrary
    mp_cc = getattr(unreal.MaterialProperty, "MP_CUSTOM_DATA_0", getattr(unreal.MaterialProperty, "MP_CUSTOM_DATA0", None))
    mp_ccr = getattr(unreal.MaterialProperty, "MP_CUSTOM_DATA_1", getattr(unreal.MaterialProperty, "MP_CUSTOM_DATA1", None))

    cars = [
        "/Game/Vehicles/BMW_M4_GT3/SK_BMW_M4_GT3",
        "/Game/Vehicles/ApexF1_26/SK_ApexF1_26",
        "/Game/Vehicles/Porsche_911_GT3RS/SK_Porsche_911_GT3RS",
    ]
    n_paint, n_carbon, n_tire = 0, 0, 0

    for sk_path in cars:
        sk = unreal.EditorAssetLibrary.load_asset(sk_path)
        if not sk:
            continue
        seen = set()
        for slot in sk.get_editor_property("materials"):
            mi = slot.get_editor_property("material_interface")
            if not mi:
                continue
            base = mi.get_base_material() if hasattr(mi, "get_base_material") else mi
            if not base or not isinstance(base, unreal.Material):
                continue
            pkg = base.get_outer().get_name()
            if pkg in seen:
                continue
            seen.add(pkg)
            lname = base.get_name().lower()
            changed = False

            if not base.get_editor_property("used_with_skeletal_mesh"):
                base.set_editor_property("used_with_skeletal_mesh", True)
                changed = True

            # Skip glass/brake-light/brake-disc materials (preserve their working opacity & dynamic emissives!)
            if any(k in lname for k in ("glass", "window", "light", "tail", "indicator", "brake", "caliper")):
                continue

            # 1. Dual-Lobe ClearCoat Automotive Paint (GT7 Wet Lacquer Sheen!)
            if any(k in lname for k in ("body", "livery", "carpaint", "paint_primary", "paint_secondary", "paint_accent", "white41", "paint")):
                base.set_editor_property("shading_model", unreal.MaterialShadingModel.MSM_CLEAR_COAT)
                if mp_cc is not None and mp_ccr is not None:
                    cc = mel.create_material_expression(base, unreal.MaterialExpressionConstant, -180, 480)
                    cc.set_editor_property("r", 1.0)
                    mel.connect_material_property(cc, "", mp_cc)
                    ccr = mel.create_material_expression(base, unreal.MaterialExpressionConstant, -180, 560)
                    ccr.set_editor_property("r", 0.035)
                    mel.connect_material_property(ccr, "", mp_ccr)
                    # Deep glossy lacquer base roughness & subtle metallic flake!
                    br = mel.create_material_expression(base, unreal.MaterialExpressionConstant, -180, 320)
                    br.set_editor_property("r", 0.16)
                    mel.connect_material_property(br, "", unreal.MaterialProperty.MP_ROUGHNESS)
                    bm = mel.create_material_expression(base, unreal.MaterialExpressionConstant, -180, 400)
                    bm.set_editor_property("r", 0.55)
                    mel.connect_material_property(bm, "", unreal.MaterialProperty.MP_METALLIC)
                    changed = True
                    n_paint += 1

            # 2. Woven 2K Carbon Fiber Aero / Monocoque / Diffusers!
            elif "carbon" in lname:
                base.set_editor_property("shading_model", unreal.MaterialShadingModel.MSM_CLEAR_COAT)
                tc = mel.create_material_expression(base, unreal.MaterialExpressionTextureCoordinate, -640, 460)
                tc.set_editor_property("u_tiling", 14.0)
                tc.set_editor_property("v_tiling", 14.0)
                cn = make_tex_sample(mel, base, t_carbon_norm, -360, 460, tc, is_normal=True)
                cr = make_tex_sample(mel, base, t_carbon_rough, -360, 660, tc, is_linear=True)
                mel.connect_material_property(cn, "RGB", unreal.MaterialProperty.MP_NORMAL)
                mel.connect_material_property(cr, "R", unreal.MaterialProperty.MP_ROUGHNESS)
                if mp_cc is not None and mp_ccr is not None:
                    cc = mel.create_material_expression(base, unreal.MaterialExpressionConstant, -160, 820)
                    cc.set_editor_property("r", 0.85)
                    mel.connect_material_property(cc, "", mp_cc)
                    ccr = mel.create_material_expression(base, unreal.MaterialExpressionConstant, -160, 900)
                    ccr.set_editor_property("r", 0.08)
                    mel.connect_material_property(ccr, "", mp_ccr)
                changed = True
                n_carbon += 1

            # 3. Authentic Matte Motorsport Slick Tires (never shiny plastic!)
            elif any(k in lname for k in ("tire", "tyre", "rubber")):
                tr = mel.create_material_expression(base, unreal.MaterialExpressionConstant, -180, 420)
                tr.set_editor_property("r", 0.70)
                mel.connect_material_property(tr, "", unreal.MaterialProperty.MP_ROUGHNESS)
                tm = mel.create_material_expression(base, unreal.MaterialExpressionConstant, -180, 500)
                tm.set_editor_property("r", 0.0)
                mel.connect_material_property(tm, "", unreal.MaterialProperty.MP_METALLIC)
                changed = True
                n_tire += 1

            if changed:
                mel.recompile_material(base)
                unreal.EditorAssetLibrary.save_asset(pkg)

    unreal.log(f"[VESPERA][P4 CARS] Upgraded Hero Car Shaders: DualClearCoat={n_paint}, CarbonTwill={n_carbon}, MatteTires={n_tire}!")


def main():
    unreal.log("=== [VESPERA][PHASE 4.3/4.4] IMPORTING 4K HDRIs, 2K PBR LIBRARY & BUILDING NEXT-GEN SHADERS ===")
    with open(MANIFEST_PATH, "r", encoding="utf-8") as f:
        manifest = json.load(f)

    # 1. Import 3 Real 4K HDRI Cubemaps
    hdris = {}
    for slot in ("Day", "Sunset", "Night"):
        hdris[slot] = import_texture(manifest["hdris"][slot]["path"], DEST_HDRI, f"HDRI_Vespera_{slot}")
        unreal.log(f"  [P4 HDRI] Imported {slot} -> {hdris[slot].get_path_name()} ({type(hdris[slot]).__name__})")

    # 2. Import 5 Real Scanned 2K PolyHaven PBR Packs
    packs = {}
    for pack_name, info in manifest["pbr"].items():
        packs[pack_name] = {}
        for mtype, fpath in info["files"].items():
            packs[pack_name][mtype] = import_texture(
                fpath,
                f"{DEST_TEX}/{pack_name}",
                f"T_{pack_name}_{mtype}",
                is_normal=(mtype == "nor"),
                is_linear=(mtype in ("rough", "metal")),
            )

    # 3. Import all 15 Generated Motorsport & Botanical Textures
    t_carb_d = import_texture(os.path.join(GEN_TEX_DIR, "T_CarbonTwill_Diff.png"), DEST_TEX, "T_CarbonTwill_Diff")
    t_carb_r = import_texture(os.path.join(GEN_TEX_DIR, "T_CarbonTwill_Rough.png"), DEST_TEX, "T_CarbonTwill_Rough", is_linear=True)
    t_carb_n = import_texture(os.path.join(GEN_TEX_DIR, "T_CarbonTwill_Norm.png"), DEST_TEX, "T_CarbonTwill_Norm", is_normal=True)
    t_b150   = import_texture(os.path.join(GEN_TEX_DIR, "T_BrakeBoard_150.png"), DEST_TEX, "T_BrakeBoard_150")
    t_b100   = import_texture(os.path.join(GEN_TEX_DIR, "T_BrakeBoard_100.png"), DEST_TEX, "T_BrakeBoard_100")
    t_b50    = import_texture(os.path.join(GEN_TEX_DIR, "T_BrakeBoard_50.png"), DEST_TEX, "T_BrakeBoard_50")
    t_banner = import_texture(os.path.join(GEN_TEX_DIR, "T_SponsorBanner_Vespera.png"), DEST_TEX, "T_SponsorBanner_Vespera")
    t_fence  = import_texture(os.path.join(GEN_TEX_DIR, "T_CatchFence_RGBA.png"), DEST_TEX, "T_CatchFence_RGBA")
    t_kscuff = import_texture(os.path.join(GEN_TEX_DIR, "T_Kerb_ScuffMask.png"), DEST_TEX, "T_Kerb_ScuffMask")
    t_krough = import_texture(os.path.join(GEN_TEX_DIR, "T_Kerb_Rough.png"), DEST_TEX, "T_Kerb_Rough", is_linear=True)
    t_knorm  = import_texture(os.path.join(GEN_TEX_DIR, "T_Kerb_Norm.png"), DEST_TEX, "T_Kerb_Norm", is_normal=True)
    t_pine   = import_texture(os.path.join(GEN_TEX_DIR, "T_Tree_PineCard_RGBA.png"), DEST_TEX, "T_Tree_PineCard_RGBA")
    t_oak    = import_texture(os.path.join(GEN_TEX_DIR, "T_Tree_OakCard_RGBA.png"), DEST_TEX, "T_Tree_OakCard_RGBA")
    t_bark   = import_texture(os.path.join(GEN_TEX_DIR, "T_Tree_Bark_Diff.png"), DEST_TEX, "T_Tree_Bark_Diff")
    t_groove = import_texture(os.path.join(GEN_TEX_DIR, "T_RubberGroove_RGBA.png"), DEST_TEX, "T_RubberGroove_RGBA")

    # 4. Build / Upgrade ALL Next-Gen PBR Circuit & Foliage Materials
    pm_tarmac = unreal.EditorAssetLibrary.load_asset("/Game/Physics/PM_Tarmac")
    pm_kerb   = unreal.EditorAssetLibrary.load_asset("/Game/Physics/PM_FIA_Kerb")
    pm_gravel = unreal.EditorAssetLibrary.load_asset("/Game/Physics/PM_Gravel")

    build_nextgen_gp_asphalt(packs["TrackAsphalt2"], pm_tarmac)
    build_slope_blended_valley_terrain(packs["ValleyGrass"], packs["AlpineCliff"])
    build_pbr_pack_mat(DEST_MAT, "M_GP_Gravel", packs["GravelTrap"], uv_tile=2.2, tint_rgb=(0.95, 0.90, 0.80), phys_mat=pm_gravel)
    m_armco = build_pbr_pack_mat(DEST_MAT, "M_GP_Armco", packs["BrushedArmco"], uv_tile=1.5, tint_rgb=(0.90, 0.93, 0.96))
    m_carbon = build_pbr_pack_mat("/Game/Materials", "M_VesperaCarbonSlate", {"diff": t_carb_d, "rough": t_carb_r, "nor": t_carb_n}, uv_tile=4.0, metallic_const=0.18)

    # Rubber-scuffed weathered FIA kerbs!
    build_kerb_mat("M_VesperaFIA_Red",   (0.76, 0.055, 0.055), t_kscuff, t_krough, t_knorm, pm_kerb)
    build_kerb_mat("M_VesperaFIA_White", (0.90, 0.91, 0.92),   t_kscuff, t_krough, t_knorm, pm_kerb)

    # New Phase 4 Structure, Signage, Foliage & SkyDome Shaders!
    m_sponsor  = build_sign_mat("M_GP_SponsorBanner", t_banner, rough=0.32, emissive_boost=0.06)
    m_b150     = build_sign_mat("M_GP_Brake150", t_b150, rough=0.35)
    m_b100     = build_sign_mat("M_GP_Brake100", t_b100, rough=0.35)
    m_b50      = build_sign_mat("M_GP_Brake50",  t_b50,  rough=0.35)
    m_fence    = build_masked_card_mat("M_GP_CatchFence", t_fence, rough=0.36, metallic=0.82, foliage_subsurface=False)
    m_rubber   = build_rubber_groove_mat(t_groove)
    m_bark     = build_sign_mat("M_Tree_Bark", t_bark, rough=0.92)
    m_pine     = build_masked_card_mat("M_Tree_PineFoliage", t_pine, rough=0.72, metallic=0.0, foliage_subsurface=True)
    m_oak      = build_masked_card_mat("M_Tree_OakFoliage",  t_oak,  rough=0.68, metallic=0.0, foliage_subsurface=True)
    m_skydome  = build_hdri_skydome_mat(hdris["Day"], hdris["Sunset"], hdris["Night"])

    m_concrete = unreal.EditorAssetLibrary.load_asset(f"{DEST_MAT}/M_GP_Concrete_2K")
    m_glass    = unreal.EditorAssetLibrary.load_asset(f"{DEST_MAT}/M_GP_PaddockGlass")
    m_startled = unreal.EditorAssetLibrary.load_asset("/Game/Materials/M_VesperaGantryRedLED")
    m_pitlight = unreal.EditorAssetLibrary.load_asset("/Game/Materials/M_VesperaPitBayLED")
    m_tyre_red = unreal.EditorAssetLibrary.load_asset("/Game/Materials/M_VesperaBarrier_Red")

    # 5. Re-import upgraded SM_VesperaGP_Structures + Import RubberGroove, Pine, Oak & SkyDome!
    struct_map = {
        "M_Track_Carbon":        m_carbon,
        "M_Track_Concrete":      m_concrete,
        "M_Track_PaddockGlass":  m_glass,
        "M_Track_Armco":         m_armco,
        "M_Track_StartLight":    m_startled,
        "M_Track_PitLight":      m_pitlight,
        "M_Track_SponsorBanner": m_sponsor,
        "M_Track_Brake150":      m_b150,
        "M_Track_Brake100":      m_b100,
        "M_Track_Brake50":       m_b50,
        "M_Track_CatchFence":    m_fence,
        "M_Track_TyreRed":       m_tyre_red,
    }
    import_and_map_static_mesh("SM_VesperaGP_Structures",   struct_map, use_complex_collision=True)
    import_and_map_static_mesh("SM_VesperaGP_RubberGroove", {"M_Track_RubberGroove": m_rubber}, use_complex_collision=False)
    import_and_map_static_mesh("SM_Tree_Pine_A",            {"M_Tree_Bark": m_bark, "M_Tree_PineFoliage": m_pine}, use_complex_collision=False)
    import_and_map_static_mesh("SM_Tree_Oak_A",             {"M_Tree_Bark": m_bark, "M_Tree_OakFoliage":  m_oak},  use_complex_collision=False)
    import_and_map_static_mesh("SM_Vespera_SkyDome",        {"M_Track_SkyDomeHDRI": m_skydome}, use_complex_collision=False)

    # 6. Upgrade ALL 3 Hero Cars with true Dual-Lobe ClearCoat, 2K Carbon Twill & Matte Slicks!
    upgrade_hero_car_automotive_shaders(t_carb_n, t_carb_r)

    unreal.log("[VESPERA][PHASE 4] ALL TEXTURES, 4K HDRIs, NEXT-GEN PBR SHADERS, TREES & CAR CLEARCOAT COMPLETE!")


if __name__ == "__main__":
    main()
