"""
Project Vespera — Phase 4.5C Principal Graphics Engineer Shader, Foliage, Lighting & Level Reality Polish.
Fixes ALL 4 issues caught visually in phase45b_day_pitstraight.png:
  1. M_GP_Asphalt_2K & M_GP_Runoff_2K: Fixed Lerp pin '' (was 'RGB' -> NaN black asphalt!) + Saturate on all Noise nodes
     + crisp 5.5x coarse mineral stone aggregate + authentic dark cool-grey European GP racing tarmac!
  2. M_GP_GrassValley & M_GP_Concrete_2K: Saturate on ALL MaterialExpressionNoise outputs (kills snow-white verge
     overshoots & pit-wall black blotches!) + clean 2-way planar concrete sample blend (no UV warping!).
  3. Calibrated 4K HDRI SkyLight (Intensity=0.32 for raw .exr HDRI radiance!) + DSLR AutoExposureBias=-0.25
     + PitGarageLight Intensity=1400 -> restores deep glossy BMW carbon roof, crisp sky reflections & rich shadows!
  4. Megascans-grade Botanical Foliage Shader Pass on all 11 Nanite Photogrammetry assets (Specular=0.20, clamped
     Roughness 0.62..0.90, rich European Alpine chlorophyll green + warm sunlit subsurface translucency!).
"""
import json
import os
import unreal

DEST_MAT = "/Game/Materials/TrackGP"
DEST_MAT_BASE = "/Game/Materials"
DEST_TEX_P4 = "/Game/Textures/Phase4"
DEST_PG = "/Game/Photogrammetry"
DEST_PG_MAT = "/Game/Photogrammetry/Materials"
JSON_PATH = r"V:\VesperaStudio\Project\VesperaUE5\Content\Data\Track\VesperaGP_CircuitData.json"
LEVEL_PATH = "/Game/Maps/L_VesperaGP_Circuit"


def make_rot(roll=0.0, pitch=0.0, yaw=0.0):
    r = unreal.Rotator()
    r.roll = roll
    r.pitch = pitch
    r.yaw = yaw
    return r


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


def make_clamped_noise(mel, mat, wpos, scale, levels, x, y):
    """Create a 100% safe [0..1] clamped World-Space Simplex Noise (never extrapolates Lerp Alpha!)."""
    n = mel.create_material_expression(mat, unreal.MaterialExpressionNoise, x, y)
    n.set_editor_property("scale", scale)
    n.set_editor_property("levels", levels)
    n.set_editor_property("output_min", 0.0)
    n.set_editor_property("output_max", 1.0)
    mel.connect_material_expressions(wpos, "", n, "Position")
    sat = mel.create_material_expression(mat, unreal.MaterialExpressionSaturate, x + 200, y)
    mel.connect_material_expressions(n, "", sat, "")
    return sat


def make_boosted_normal(mel, mat, n_node, n_pin, xy_strength, x, y):
    """Boost normal map XY micro-relief safely using exact output pin ('' for Lerp, 'RGB' for TextureSample)."""
    boost = mel.create_material_expression(mat, unreal.MaterialExpressionConstant3Vector, x - 220, y + 120)
    boost.set_editor_property("constant", unreal.LinearColor(xy_strength, xy_strength, 1.0, 1.0))
    mul = mel.create_material_expression(mat, unreal.MaterialExpressionMultiply, x, y)
    mel.connect_material_expressions(n_node, n_pin, mul, "A")
    mel.connect_material_expressions(boost, "", mul, "B")
    norm = mel.create_material_expression(mat, unreal.MaterialExpressionNormalize, x + 180, y)
    mel.connect_material_expressions(mul, "", norm, "VectorInput")
    return norm


def polish_racing_asphalt(mat_name, dry_tint_rgb, enable_wet=True, phys_mat=None):
    full_path = f"{DEST_MAT}/{mat_name}"
    mat = unreal.EditorAssetLibrary.load_asset(full_path)
    assert mat is not None, f"Missing material: {full_path}"
    mel = unreal.MaterialEditingLibrary
    mel.delete_all_material_expressions(mat)
    mat.set_editor_property("blend_mode", unreal.BlendMode.BLEND_OPAQUE)
    mat.set_editor_property("shading_model", unreal.MaterialShadingModel.MSM_DEFAULT_LIT)

    # 5.5x fine aggregate tiling (~1.45m crisp stone gravel per 2K map!) + 0.65x macro resurfacing patches!
    tc_fine = mel.create_material_expression(mat, unreal.MaterialExpressionTextureCoordinate, -1420, -200)
    tc_fine.set_editor_property("u_tiling", 5.5)
    tc_fine.set_editor_property("v_tiling", 5.5)

    tc_macro = mel.create_material_expression(mat, unreal.MaterialExpressionTextureCoordinate, -1420, 120)
    tc_macro.set_editor_property("u_tiling", 0.65)
    tc_macro.set_editor_property("v_tiling", 0.65)

    wpos = mel.create_material_expression(mat, unreal.MaterialExpressionWorldPosition, -1520, -680)
    wear_sat = make_clamped_noise(mel, mat, wpos, 0.00075, 3, -1240, -480)

    # Safe clamped macro variation (0.86x..1.14x) -> subtle organic worn lanes along straights!
    wear_albedo = mel.create_material_expression(mat, unreal.MaterialExpressionLinearInterpolate, -840, -480)
    wear_albedo.set_editor_property("const_a", 0.86)
    wear_albedo.set_editor_property("const_b", 1.14)
    mel.connect_material_expressions(wear_sat, "", wear_albedo, "Alpha")

    # Load real 2K scanned Asphalt maps
    d1 = unreal.EditorAssetLibrary.load_asset("/Game/Textures/PBR/Asphalt02/asphalt_02_diff_2k")
    r1 = unreal.EditorAssetLibrary.load_asset("/Game/Textures/PBR/Asphalt02/asphalt_02_rough_2k")
    n1 = unreal.EditorAssetLibrary.load_asset("/Game/Textures/PBR/Asphalt02/asphalt_02_nor_gl_2k")
    d2 = unreal.EditorAssetLibrary.load_asset(f"{DEST_TEX_P4}/TrackAsphalt2/T_TrackAsphalt2_diff")
    r2 = unreal.EditorAssetLibrary.load_asset(f"{DEST_TEX_P4}/TrackAsphalt2/T_TrackAsphalt2_rough")
    n2 = unreal.EditorAssetLibrary.load_asset(f"{DEST_TEX_P4}/TrackAsphalt2/T_TrackAsphalt2_nor")

    td1 = make_tex_sample(mel, mat, d1, -1100, -240, tc_fine)
    td2 = make_tex_sample(mel, mat, d2, -1100, -20, tc_macro)

    blend_diff = mel.create_material_expression(mat, unreal.MaterialExpressionLinearInterpolate, -800, -180)
    blend_diff.set_editor_property("const_alpha", 0.34)
    mel.connect_material_expressions(td1, "RGB", blend_diff, "A")
    mel.connect_material_expressions(td2, "RGB", blend_diff, "B")

    # Authentic neutral-cool European FIA granite asphalt tint
    tint = mel.create_material_expression(mat, unreal.MaterialExpressionConstant3Vector, -800, -340)
    tint.set_editor_property("constant", unreal.LinearColor(dry_tint_rgb[0], dry_tint_rgb[1], dry_tint_rgb[2], 1.0))

    tinted = mel.create_material_expression(mat, unreal.MaterialExpressionMultiply, -560, -220)
    mel.connect_material_expressions(blend_diff, "", tinted, "A")
    mel.connect_material_expressions(tint, "", tinted, "B")

    dry_col = mel.create_material_expression(mat, unreal.MaterialExpressionMultiply, -340, -240)
    mel.connect_material_expressions(tinted, "", dry_col, "A")
    mel.connect_material_expressions(wear_albedo, "", dry_col, "B")

    # Roughness: realistic gritty tarmac sheen (0.52..0.82)
    tr1 = make_tex_sample(mel, mat, r1, -1100, 200, tc_fine)
    tr2 = make_tex_sample(mel, mat, r2, -1100, 400, tc_macro, is_linear=True)
    blend_r = mel.create_material_expression(mat, unreal.MaterialExpressionLinearInterpolate, -800, 240)
    blend_r.set_editor_property("const_alpha", 0.30)
    mel.connect_material_expressions(tr1, "R", blend_r, "A")
    mel.connect_material_expressions(tr2, "R", blend_r, "B")

    r_remap = mel.create_material_expression(mat, unreal.MaterialExpressionLinearInterpolate, -560, 240)
    r_remap.set_editor_property("const_a", 0.52)
    r_remap.set_editor_property("const_b", 0.82)
    mel.connect_material_expressions(blend_r, "", r_remap, "Alpha")

    # FIXED Normal map: exact pin '' on blend_n Lerp -> crisp micro-aggregate stone normal relief (ZERO NaNs!)
    tn1 = make_tex_sample(mel, mat, n1, -1100, 620, tc_fine, is_normal=True)
    tn2 = make_tex_sample(mel, mat, n2, -1100, 820, tc_macro, is_normal=True)
    blend_n = mel.create_material_expression(mat, unreal.MaterialExpressionLinearInterpolate, -800, 660)
    blend_n.set_editor_property("const_alpha", 0.25)
    mel.connect_material_expressions(tn1, "RGB", blend_n, "A")
    mel.connect_material_expressions(tn2, "RGB", blend_n, "B")
    boost_n = make_boosted_normal(mel, mat, blend_n, "", 1.55, -560, 660)

    if enable_wet:
        wet_param = mel.create_material_expression(mat, unreal.MaterialExpressionScalarParameter, -1240, -820)
        wet_param.set_editor_property("parameter_name", "Wetness")
        wet_param.set_editor_property("default_value", 0.0)

        p_sat0 = make_clamped_noise(mel, mat, wpos, 0.0014, 3, -1240, -680)
        p_sub = mel.create_material_expression(mat, unreal.MaterialExpressionSubtract, -820, -680)
        p_sub.set_editor_property("const_b", 0.42)
        mel.connect_material_expressions(p_sat0, "", p_sub, "A")

        p_mul = mel.create_material_expression(mat, unreal.MaterialExpressionMultiply, -640, -680)
        p_mul.set_editor_property("const_b", 4.5)
        mel.connect_material_expressions(p_sub, "", p_mul, "A")

        p_sat = mel.create_material_expression(mat, unreal.MaterialExpressionSaturate, -460, -680)
        mel.connect_material_expressions(p_mul, "", p_sat, "")

        puddle_mask = mel.create_material_expression(mat, unreal.MaterialExpressionMultiply, -280, -680)
        mel.connect_material_expressions(p_sat, "", puddle_mask, "A")
        mel.connect_material_expressions(wet_param, "", puddle_mask, "B")

        wet_col = mel.create_material_expression(mat, unreal.MaterialExpressionMultiply, -340, -100)
        wet_col.set_editor_property("const_b", 0.35)
        mel.connect_material_expressions(dry_col, "", wet_col, "A")

        final_col = mel.create_material_expression(mat, unreal.MaterialExpressionLinearInterpolate, -80, -180)
        mel.connect_material_expressions(dry_col, "", final_col, "A")
        mel.connect_material_expressions(wet_col, "", final_col, "B")
        mel.connect_material_expressions(wet_param, "", final_col, "Alpha")
        mel.connect_material_property(final_col, "", unreal.MaterialProperty.MP_BASE_COLOR)

        damp_r = mel.create_material_expression(mat, unreal.MaterialExpressionLinearInterpolate, -280, 220)
        damp_r.set_editor_property("const_b", 0.25)
        mel.connect_material_expressions(r_remap, "", damp_r, "A")
        mel.connect_material_expressions(wet_param, "", damp_r, "Alpha")

        puddle_r = mel.create_material_expression(mat, unreal.MaterialExpressionLinearInterpolate, -60, 200)
        puddle_r.set_editor_property("const_b", 0.03)
        mel.connect_material_expressions(damp_r, "", puddle_r, "A")
        mel.connect_material_expressions(puddle_mask, "", puddle_r, "Alpha")
        mel.connect_material_property(puddle_r, "", unreal.MaterialProperty.MP_ROUGHNESS)

        spec_l = mel.create_material_expression(mat, unreal.MaterialExpressionLinearInterpolate, -60, 360)
        spec_l.set_editor_property("const_a", 0.44)
        spec_l.set_editor_property("const_b", 0.96)
        mel.connect_material_expressions(puddle_mask, "", spec_l, "Alpha")
        mel.connect_material_property(spec_l, "", unreal.MaterialProperty.MP_SPECULAR)

        flat_n = mel.create_material_expression(mat, unreal.MaterialExpressionConstant3Vector, -300, 820)
        flat_n.set_editor_property("constant", unreal.LinearColor(0.0, 0.0, 1.0, 1.0))
        puddle_n = mel.create_material_expression(mat, unreal.MaterialExpressionLinearInterpolate, -60, 660)
        mel.connect_material_expressions(boost_n, "", puddle_n, "A")
        mel.connect_material_expressions(flat_n, "", puddle_n, "B")
        mel.connect_material_expressions(puddle_mask, "", puddle_n, "Alpha")
        mel.connect_material_property(puddle_n, "", unreal.MaterialProperty.MP_NORMAL)
    else:
        mel.connect_material_property(dry_col, "", unreal.MaterialProperty.MP_BASE_COLOR)
        mel.connect_material_property(r_remap, "", unreal.MaterialProperty.MP_ROUGHNESS)
        spec_c = mel.create_material_expression(mat, unreal.MaterialExpressionConstant, -260, 360)
        spec_c.set_editor_property("r", 0.40)
        mel.connect_material_property(spec_c, "", unreal.MaterialProperty.MP_SPECULAR)
        mel.connect_material_property(boost_n, "", unreal.MaterialProperty.MP_NORMAL)

    if phys_mat:
        mat.set_editor_property("phys_material", phys_mat)
    mel.recompile_material(mat)
    unreal.EditorAssetLibrary.save_asset(full_path)
    unreal.log(f"[VESPERA][P4.5C MAT] FIXED & Polished European aggregate tarmac -> {full_path}")


def polish_track_white_lines():
    """Weathered motorsport road paint painted onto coarse asphalt grain (100% clamped scuff noise!)."""
    full_path = f"{DEST_MAT_BASE}/M_VesperaTrackWhite"
    mat = unreal.EditorAssetLibrary.load_asset(full_path)
    if not mat:
        return
    mel = unreal.MaterialEditingLibrary
    mel.delete_all_material_expressions(mat)
    mat.set_editor_property("blend_mode", unreal.BlendMode.BLEND_OPAQUE)
    mat.set_editor_property("shading_model", unreal.MaterialShadingModel.MSM_DEFAULT_LIT)

    wpos = mel.create_material_expression(mat, unreal.MaterialExpressionWorldPosition, -1180, 0)
    cm_xy = mel.create_material_expression(mat, unreal.MaterialExpressionComponentMask, -920, 0)
    cm_xy.set_editor_property("r", True); cm_xy.set_editor_property("g", True)
    cm_xy.set_editor_property("b", False); cm_xy.set_editor_property("a", False)
    mel.connect_material_expressions(wpos, "", cm_xy, "")

    uv_p = mel.create_material_expression(mat, unreal.MaterialExpressionMultiply, -720, 0)
    uv_p.set_editor_property("const_b", 0.0065)
    mel.connect_material_expressions(cm_xy, "", uv_p, "A")

    scuff_sat = make_clamped_noise(mel, mat, wpos, 0.004, 3, -920, -280)

    c_clean = mel.create_material_expression(mat, unreal.MaterialExpressionConstant3Vector, -460, -360)
    c_clean.set_editor_property("constant", unreal.LinearColor(0.74, 0.75, 0.73, 1.0))
    c_worn = mel.create_material_expression(mat, unreal.MaterialExpressionConstant3Vector, -460, -180)
    c_worn.set_editor_property("constant", unreal.LinearColor(0.50, 0.51, 0.50, 1.0))

    col = mel.create_material_expression(mat, unreal.MaterialExpressionLinearInterpolate, -160, -240)
    mel.connect_material_expressions(c_clean, "", col, "A")
    mel.connect_material_expressions(c_worn, "", col, "B")
    mel.connect_material_expressions(scuff_sat, "", col, "Alpha")
    mel.connect_material_property(col, "", unreal.MaterialProperty.MP_BASE_COLOR)

    r1 = unreal.EditorAssetLibrary.load_asset("/Game/Textures/PBR/Asphalt02/asphalt_02_rough_2k")
    n1 = unreal.EditorAssetLibrary.load_asset("/Game/Textures/PBR/Asphalt02/asphalt_02_nor_gl_2k")
    if r1:
        tr = make_tex_sample(mel, mat, r1, -460, 60, uv_p)
        rr = mel.create_material_expression(mat, unreal.MaterialExpressionLinearInterpolate, -160, 60)
        rr.set_editor_property("const_a", 0.58)
        rr.set_editor_property("const_b", 0.85)
        mel.connect_material_expressions(tr, "R", rr, "Alpha")
        mel.connect_material_property(rr, "", unreal.MaterialProperty.MP_ROUGHNESS)
    if n1:
        tn = make_tex_sample(mel, mat, n1, -460, 280, uv_p, is_normal=True)
        mel.connect_material_property(tn, "RGB", unreal.MaterialProperty.MP_NORMAL)

    mel.recompile_material(mat)
    unreal.EditorAssetLibrary.save_asset(full_path)
    unreal.log("[VESPERA][P4.5C MAT] Polished M_VesperaTrackWhite (clamped scuff noise + asphalt grain)!")


def polish_anti_tiled_valley_terrain():
    """Zero-tiling dual-scale Alpine Meadow + Clamped Biome Patches + Cool Limestone Cliff (ZERO snow-white overshoots!)."""
    full_path = f"{DEST_MAT}/M_GP_GrassValley"
    mat = unreal.EditorAssetLibrary.load_asset(full_path)
    assert mat is not None
    mel = unreal.MaterialEditingLibrary
    mel.delete_all_material_expressions(mat)

    g_diff  = unreal.EditorAssetLibrary.load_asset(f"{DEST_TEX_P4}/ValleyGrass/T_ValleyGrass_diff")
    g_rough = unreal.EditorAssetLibrary.load_asset(f"{DEST_TEX_P4}/ValleyGrass/T_ValleyGrass_rough")
    g_nor   = unreal.EditorAssetLibrary.load_asset(f"{DEST_TEX_P4}/ValleyGrass/T_ValleyGrass_nor")
    c_diff  = unreal.EditorAssetLibrary.load_asset(f"{DEST_TEX_P4}/AlpineCliff/T_AlpineCliff_diff")
    c_rough = unreal.EditorAssetLibrary.load_asset(f"{DEST_TEX_P4}/AlpineCliff/T_AlpineCliff_rough")
    c_nor   = unreal.EditorAssetLibrary.load_asset(f"{DEST_TEX_P4}/AlpineCliff/T_AlpineCliff_nor")

    wpos = mel.create_material_expression(mat, unreal.MaterialExpressionWorldPosition, -1580, 0)
    cm_xy = mel.create_material_expression(mat, unreal.MaterialExpressionComponentMask, -1340, 0)
    cm_xy.set_editor_property("r", True); cm_xy.set_editor_property("g", True)
    cm_xy.set_editor_property("b", False); cm_xy.set_editor_property("a", False)
    mel.connect_material_expressions(wpos, "", cm_xy, "")

    uv_g_fine = mel.create_material_expression(mat, unreal.MaterialExpressionMultiply, -1100, -240)
    uv_g_fine.set_editor_property("const_b", 0.00125)
    mel.connect_material_expressions(cm_xy, "", uv_g_fine, "A")

    uv_g_mac_raw = mel.create_material_expression(mat, unreal.MaterialExpressionMultiply, -1100, -60)
    uv_g_mac_raw.set_editor_property("const_b", 0.00017)
    mel.connect_material_expressions(cm_xy, "", uv_g_mac_raw, "A")
    uv_off = mel.create_material_expression(mat, unreal.MaterialExpressionConstant2Vector, -1100, 60)
    uv_off.set_editor_property("r", 0.37); uv_off.set_editor_property("g", 0.61)
    uv_g_macro = mel.create_material_expression(mat, unreal.MaterialExpressionAdd, -900, -40)
    mel.connect_material_expressions(uv_g_mac_raw, "", uv_g_macro, "A")
    mel.connect_material_expressions(uv_off, "", uv_g_macro, "B")

    uv_cliff = mel.create_material_expression(mat, unreal.MaterialExpressionMultiply, -1100, 260)
    uv_cliff.set_editor_property("const_b", 0.00032)
    mel.connect_material_expressions(cm_xy, "", uv_cliff, "A")

    # 100% CLAMPED [0..1] Simplex Noise -> ZERO white overshoots or black inversions!
    tile_sat = make_clamped_noise(mel, mat, wpos, 0.00042, 3, -1240, -480)
    biome_sat = make_clamped_noise(mel, mat, wpos, 0.00022, 3, -1240, -660)

    vnorm = mel.create_material_expression(mat, unreal.MaterialExpressionVertexNormalWS, -1340, -860)
    cm_z = mel.create_material_expression(mat, unreal.MaterialExpressionComponentMask, -1100, -860)
    cm_z.set_editor_property("r", False); cm_z.set_editor_property("g", False)
    cm_z.set_editor_property("b", True); cm_z.set_editor_property("a", False)
    mel.connect_material_expressions(vnorm, "", cm_z, "")

    sub_s = mel.create_material_expression(mat, unreal.MaterialExpressionSubtract, -860, -860)
    sub_s.set_editor_property("const_a", 0.960)
    mel.connect_material_expressions(cm_z, "", sub_s, "B")
    mul_s = mel.create_material_expression(mat, unreal.MaterialExpressionMultiply, -660, -860)
    mul_s.set_editor_property("const_b", 10.5)
    mel.connect_material_expressions(sub_s, "", mul_s, "A")
    rock_mask = mel.create_material_expression(mat, unreal.MaterialExpressionSaturate, -460, -860)
    mel.connect_material_expressions(mul_s, "", rock_mask, "")

    gd1 = make_tex_sample(mel, mat, g_diff, -680, -280, uv_g_fine)
    gd2 = make_tex_sample(mel, mat, g_diff, -680, -80, uv_g_macro)
    gd_blend = mel.create_material_expression(mat, unreal.MaterialExpressionLinearInterpolate, -420, -200)
    mel.connect_material_expressions(gd1, "RGB", gd_blend, "A")
    mel.connect_material_expressions(gd2, "RGB", gd_blend, "B")
    mel.connect_material_expressions(tile_sat, "", gd_blend, "Alpha")

    # Lush European Styrian/Eifel Alpine green palette (matches our 3D grass clumps & pine forest!)
    tint_sun = mel.create_material_expression(mat, unreal.MaterialExpressionConstant3Vector, -680, -560)
    tint_sun.set_editor_property("constant", unreal.LinearColor(0.36, 0.56, 0.22, 1.0))
    tint_moss = mel.create_material_expression(mat, unreal.MaterialExpressionConstant3Vector, -680, -420)
    tint_moss.set_editor_property("constant", unreal.LinearColor(0.18, 0.32, 0.13, 1.0))
    tint_mix = mel.create_material_expression(mat, unreal.MaterialExpressionLinearInterpolate, -420, -480)
    mel.connect_material_expressions(tint_sun, "", tint_mix, "A")
    mel.connect_material_expressions(tint_moss, "", tint_mix, "B")
    mel.connect_material_expressions(biome_sat, "", tint_mix, "Alpha")

    g_col = mel.create_material_expression(mat, unreal.MaterialExpressionMultiply, -220, -240)
    mel.connect_material_expressions(gd_blend, "", g_col, "A")
    mel.connect_material_expressions(tint_mix, "", g_col, "B")

    cd = make_tex_sample(mel, mat, c_diff, -680, 180, uv_cliff)
    c_tint = mel.create_material_expression(mat, unreal.MaterialExpressionConstant3Vector, -680, 360)
    c_tint.set_editor_property("constant", unreal.LinearColor(0.48, 0.50, 0.47, 1.0))
    c_col = mel.create_material_expression(mat, unreal.MaterialExpressionMultiply, -340, 200)
    mel.connect_material_expressions(cd, "RGB", c_col, "A")
    mel.connect_material_expressions(c_tint, "", c_col, "B")

    final_col = mel.create_material_expression(mat, unreal.MaterialExpressionLinearInterpolate, -20, -140)
    mel.connect_material_expressions(g_col, "", final_col, "A")
    mel.connect_material_expressions(c_col, "", final_col, "B")
    mel.connect_material_expressions(rock_mask, "", final_col, "Alpha")
    mel.connect_material_property(final_col, "", unreal.MaterialProperty.MP_BASE_COLOR)

    # Low matte botanical specular (0.18) & high roughness (0.84..0.96) -> zero plastic shine!
    spec_c = mel.create_material_expression(mat, unreal.MaterialExpressionConstant, -180, 380)
    spec_c.set_editor_property("r", 0.18)
    mel.connect_material_property(spec_c, "", unreal.MaterialProperty.MP_SPECULAR)

    gr = make_tex_sample(mel, mat, g_rough, -680, 520, uv_g_fine, is_linear=True)
    cr = make_tex_sample(mel, mat, c_rough, -680, 700, uv_cliff, is_linear=True)
    lerp_r = mel.create_material_expression(mat, unreal.MaterialExpressionLinearInterpolate, -240, 560)
    mel.connect_material_expressions(gr, "R", lerp_r, "A")
    mel.connect_material_expressions(cr, "R", lerp_r, "B")
    mel.connect_material_expressions(rock_mask, "", lerp_r, "Alpha")
    r_out = mel.create_material_expression(mat, unreal.MaterialExpressionLinearInterpolate, -20, 560)
    r_out.set_editor_property("const_a", 0.84)
    r_out.set_editor_property("const_b", 0.96)
    mel.connect_material_expressions(lerp_r, "", r_out, "Alpha")
    mel.connect_material_property(r_out, "", unreal.MaterialProperty.MP_ROUGHNESS)

    gn = make_tex_sample(mel, mat, g_nor, -680, 880, uv_g_fine, is_normal=True)
    cn = make_tex_sample(mel, mat, c_nor, -680, 1060, uv_cliff, is_normal=True)
    lerp_n = mel.create_material_expression(mat, unreal.MaterialExpressionLinearInterpolate, -60, 920)
    mel.connect_material_expressions(gn, "RGB", lerp_n, "A")
    mel.connect_material_expressions(cn, "RGB", lerp_n, "B")
    mel.connect_material_expressions(rock_mask, "", lerp_n, "Alpha")
    mel.connect_material_property(lerp_n, "", unreal.MaterialProperty.MP_NORMAL)

    mel.recompile_material(mat)
    unreal.EditorAssetLibrary.save_asset(full_path)
    unreal.log("[VESPERA][P4.5C MAT] FIXED M_GP_GrassValley (clamped noise + lush Alpine meadow green)!")


def polish_world_aligned_concrete():
    """Clean 2-way World-Planar 2K Architectural Concrete (blends SAMPLED colors, NOT UV coords -> ZERO blotches!)."""
    full_path = f"{DEST_MAT}/M_GP_Concrete_2K"
    mat = unreal.EditorAssetLibrary.load_asset(full_path)
    if not mat:
        return
    mel = unreal.MaterialEditingLibrary
    mel.delete_all_material_expressions(mat)

    d_tex = unreal.EditorAssetLibrary.load_asset("/Game/Textures/PBR/ConcreteWall007/concrete_wall_007_diff_2k")
    r_tex = unreal.EditorAssetLibrary.load_asset("/Game/Textures/PBR/ConcreteWall007/concrete_wall_007_rough_2k")
    n_tex = unreal.EditorAssetLibrary.load_asset("/Game/Textures/PBR/ConcreteWall007/concrete_wall_007_nor_gl_2k")

    wpos = mel.create_material_expression(mat, unreal.MaterialExpressionWorldPosition, -1480, 0)
    wscaled = mel.create_material_expression(mat, unreal.MaterialExpressionMultiply, -1240, 0)
    wscaled.set_editor_property("const_b", 0.0026)  # 1 tile per ~3.8m poured architectural concrete panel!
    mel.connect_material_expressions(wpos, "", wscaled, "A")

    # Side walls UV = (X+Y, Z) so EVERY vertical wall (both X-facing & Y-facing!) gets seamless crisp horizontal grain!
    cx = mel.create_material_expression(mat, unreal.MaterialExpressionComponentMask, -1040, -140)
    cx.set_editor_property("r", True); cx.set_editor_property("g", False); cx.set_editor_property("b", False); cx.set_editor_property("a", False)
    mel.connect_material_expressions(wscaled, "", cx, "")

    cy = mel.create_material_expression(mat, unreal.MaterialExpressionComponentMask, -1040, -20)
    cy.set_editor_property("r", False); cy.set_editor_property("g", True); cy.set_editor_property("b", False); cy.set_editor_property("a", False)
    mel.connect_material_expressions(wscaled, "", cy, "")

    cz = mel.create_material_expression(mat, unreal.MaterialExpressionComponentMask, -1040, 100)
    cz.set_editor_property("r", False); cz.set_editor_property("g", False); cz.set_editor_property("b", True); cz.set_editor_property("a", False)
    mel.connect_material_expressions(wscaled, "", cz, "")

    u_wall = mel.create_material_expression(mat, unreal.MaterialExpressionAdd, -840, -80)
    mel.connect_material_expressions(cx, "", u_wall, "A")
    mel.connect_material_expressions(cy, "", u_wall, "B")

    uv_wall = mel.create_material_expression(mat, unreal.MaterialExpressionAppendVector, -660, 0)
    mel.connect_material_expressions(u_wall, "", uv_wall, "A")
    mel.connect_material_expressions(cz, "", uv_wall, "B")

    uv_top = mel.create_material_expression(mat, unreal.MaterialExpressionAppendVector, -660, 180)
    mel.connect_material_expressions(cx, "", uv_top, "A")
    mel.connect_material_expressions(cy, "", uv_top, "B")

    # Top/bottom blend mask from |VertexNormalWS.Z|
    vn = mel.create_material_expression(mat, unreal.MaterialExpressionVertexNormalWS, -1240, -440)
    avn = mel.create_material_expression(mat, unreal.MaterialExpressionAbs, -1040, -440)
    mel.connect_material_expressions(vn, "", avn, "")
    nz = mel.create_material_expression(mat, unreal.MaterialExpressionComponentMask, -860, -440)
    nz.set_editor_property("r", False); nz.set_editor_property("g", False); nz.set_editor_property("b", True); nz.set_editor_property("a", False)
    mel.connect_material_expressions(avn, "", nz, "")
    sub_z = mel.create_material_expression(mat, unreal.MaterialExpressionSubtract, -680, -440)
    sub_z.set_editor_property("const_b", 0.55)
    mel.connect_material_expressions(nz, "", sub_z, "A")
    mul_z = mel.create_material_expression(mat, unreal.MaterialExpressionMultiply, -520, -440)
    mul_z.set_editor_property("const_b", 8.0)
    mel.connect_material_expressions(sub_z, "", mul_z, "A")
    w_top = mel.create_material_expression(mat, unreal.MaterialExpressionSaturate, -360, -440)
    mel.connect_material_expressions(mul_z, "", w_top, "")

    # Subtle 100% clamped architectural weathering (0.86..1.02)
    g_sat = make_clamped_noise(mel, mat, wpos, 0.0020, 2, -1040, -640)
    grime = mel.create_material_expression(mat, unreal.MaterialExpressionLinearInterpolate, -560, -640)
    grime.set_editor_property("const_a", 0.86)
    grime.set_editor_property("const_b", 1.02)
    mel.connect_material_expressions(g_sat, "", grime, "Alpha")

    if d_tex:
        td_w = make_tex_sample(mel, mat, d_tex, -420, -240, uv_wall)
        td_t = make_tex_sample(mel, mat, d_tex, -420, -40, uv_top)
        td_mix = mel.create_material_expression(mat, unreal.MaterialExpressionLinearInterpolate, -200, -180)
        mel.connect_material_expressions(td_w, "RGB", td_mix, "A")
        mel.connect_material_expressions(td_t, "RGB", td_mix, "B")
        mel.connect_material_expressions(w_top, "", td_mix, "Alpha")

        tint = mel.create_material_expression(mat, unreal.MaterialExpressionConstant3Vector, -200, -340)
        tint.set_editor_property("constant", unreal.LinearColor(0.56, 0.57, 0.58, 1.0))
        m1 = mel.create_material_expression(mat, unreal.MaterialExpressionMultiply, -20, -220)
        mel.connect_material_expressions(td_mix, "", m1, "A")
        mel.connect_material_expressions(tint, "", m1, "B")
        m2 = mel.create_material_expression(mat, unreal.MaterialExpressionMultiply, 140, -220)
        mel.connect_material_expressions(m1, "", m2, "A")
        mel.connect_material_expressions(grime, "", m2, "B")
        mel.connect_material_property(m2, "", unreal.MaterialProperty.MP_BASE_COLOR)
    if r_tex:
        tr_w = make_tex_sample(mel, mat, r_tex, -420, 180, uv_wall)
        rr = mel.create_material_expression(mat, unreal.MaterialExpressionLinearInterpolate, -100, 180)
        rr.set_editor_property("const_a", 0.78)
        rr.set_editor_property("const_b", 0.94)
        mel.connect_material_expressions(tr_w, "R", rr, "Alpha")
        mel.connect_material_property(rr, "", unreal.MaterialProperty.MP_ROUGHNESS)
    if n_tex:
        tn_w = make_tex_sample(mel, mat, n_tex, -420, 380, uv_wall, is_normal=True)
        mel.connect_material_property(tn_w, "RGB", unreal.MaterialProperty.MP_NORMAL)

    mel.recompile_material(mat)
    unreal.EditorAssetLibrary.save_asset(full_path)
    unreal.log("[VESPERA][P4.5C MAT] FIXED M_GP_Concrete_2K -> clean 2-way planar architectural concrete!")


def polish_barrier_and_grandstand_red():
    """Realistic sun-weathered satin FIA crimson polymer (clamped noise!)."""
    full_path = f"{DEST_MAT_BASE}/M_VesperaBarrier_Red"
    mat = unreal.EditorAssetLibrary.load_asset(full_path)
    if not mat:
        return
    mel = unreal.MaterialEditingLibrary
    mel.delete_all_material_expressions(mat)
    mat.set_editor_property("blend_mode", unreal.BlendMode.BLEND_OPAQUE)
    mat.set_editor_property("shading_model", unreal.MaterialShadingModel.MSM_DEFAULT_LIT)

    wpos = mel.create_material_expression(mat, unreal.MaterialExpressionWorldPosition, -920, -140)
    nsat = make_clamped_noise(mel, mat, wpos, 0.004, 2, -680, -140)
    n_var = mel.create_material_expression(mat, unreal.MaterialExpressionLinearInterpolate, -380, -140)
    n_var.set_editor_property("const_a", 0.88)
    n_var.set_editor_property("const_b", 1.06)
    mel.connect_material_expressions(nsat, "", n_var, "Alpha")

    base_c = mel.create_material_expression(mat, unreal.MaterialExpressionConstant3Vector, -380, -320)
    base_c.set_editor_property("constant", unreal.LinearColor(0.36, 0.038, 0.042, 1.0))
    mul = mel.create_material_expression(mat, unreal.MaterialExpressionMultiply, -140, -220)
    mel.connect_material_expressions(base_c, "", mul, "A")
    mel.connect_material_expressions(n_var, "", mul, "B")
    mel.connect_material_property(mul, "", unreal.MaterialProperty.MP_BASE_COLOR)

    rgh = mel.create_material_expression(mat, unreal.MaterialExpressionConstant, -140, 40)
    rgh.set_editor_property("r", 0.58)
    mel.connect_material_property(rgh, "", unreal.MaterialProperty.MP_ROUGHNESS)

    met = mel.create_material_expression(mat, unreal.MaterialExpressionConstant, -140, 140)
    met.set_editor_property("r", 0.0)
    mel.connect_material_property(met, "", unreal.MaterialProperty.MP_METALLIC)

    mel.recompile_material(mat)
    unreal.EditorAssetLibrary.save_asset(full_path)
    unreal.log("[VESPERA][P4.5C MAT] Polished M_VesperaBarrier_Red (clamped weathered FIA crimson)!")


def polish_megascans_photogrammetry_foliage():
    """
    Upgrade ALL 3D Nanite Photogrammetry foliage materials to Quixel Megascans botanical standards:
      - Low natural dielectric Specular = 0.20 (eliminates pale silvery specular washout on trees & grass!)
      - Clamped realistic Roughness = Lerp(0.64, 0.92, ARM.G)
      - Deep European Alpine chlorophyll color grade + warm backlit Subsurface Scattering!
      - Pure 3D geometry tree needles/leaves stay on Hardware Nanite Fast-Path (BLEND_OPAQUE + MSM_TWO_SIDED_FOLIAGE)!
    """
    mel = unreal.MaterialEditingLibrary
    foliage_specs = [
        # (mat_name, is_masked_alpha, tint_rgb, subsurface_scale)
        ("M_SM_PG_FirTree_fir_sapling_medium_twigs",      False, (0.58, 0.90, 0.44), 0.36),
        ("M_SM_PG_PineTree_fir_sapling_medium_twigs",     False, (0.52, 0.86, 0.42), 0.36),
        ("M_SM_PG_BroadleafTree_island_tree_01_leaves",   False, (0.62, 0.92, 0.46), 0.40),
        ("M_SM_PG_GrassA_grass_medium_01",                True,  (0.56, 0.88, 0.42), 0.38),
        ("M_SM_PG_GrassB_grass_medium_02",                True,  (0.52, 0.84, 0.38), 0.38),
        ("M_SM_PG_Shrub_shrub_02",                        True,  (0.54, 0.84, 0.40), 0.35),
        ("M_SM_PG_Fern_fern_02",                          True,  (0.50, 0.88, 0.38), 0.42),
    ]

    for mat_name, is_masked, tint_rgb, ss_scale in foliage_specs:
        full_path = f"{DEST_PG_MAT}/{mat_name}"
        mat = unreal.EditorAssetLibrary.load_asset(full_path)
        if not mat:
            unreal.log_warning(f"  [P4.5C FOLIAGE] Missing {full_path}")
            continue
        t_diff = unreal.EditorAssetLibrary.load_asset(f"/Game/Photogrammetry/Textures/T_{mat_name}_Diff")
        t_nor  = unreal.EditorAssetLibrary.load_asset(f"/Game/Photogrammetry/Textures/T_{mat_name}_Nor")
        t_arm  = unreal.EditorAssetLibrary.load_asset(f"/Game/Photogrammetry/Textures/T_{mat_name}_ARM")
        t_alp  = unreal.EditorAssetLibrary.load_asset(f"/Game/Photogrammetry/Textures/T_{mat_name}_Alpha")

        mel.delete_all_material_expressions(mat)
        mat.set_editor_property("blend_mode", unreal.BlendMode.BLEND_MASKED if is_masked else unreal.BlendMode.BLEND_OPAQUE)
        mat.set_editor_property("two_sided", True)
        mat.set_editor_property("shading_model", unreal.MaterialShadingModel.MSM_TWO_SIDED_FOLIAGE)

        if t_diff:
            td = make_tex_sample(mel, mat, t_diff, -520, -220)
            tint = mel.create_material_expression(mat, unreal.MaterialExpressionConstant3Vector, -520, -400)
            tint.set_editor_property("constant", unreal.LinearColor(tint_rgb[0], tint_rgb[1], tint_rgb[2], 1.0))
            dmul = mel.create_material_expression(mat, unreal.MaterialExpressionMultiply, -220, -220)
            mel.connect_material_expressions(td, "RGB", dmul, "A")
            mel.connect_material_expressions(tint, "", dmul, "B")
            mel.connect_material_property(dmul, "", unreal.MaterialProperty.MP_BASE_COLOR)

            # Warm sunlit chlorophyll subsurface translucency!
            ss_c = mel.create_material_expression(mat, unreal.MaterialExpressionConstant3Vector, -220, 420)
            ss_c.set_editor_property("constant", unreal.LinearColor(ss_scale * 1.15, ss_scale * 1.25, ss_scale * 0.55, 1.0))
            ss = mel.create_material_expression(mat, unreal.MaterialExpressionMultiply, 20, 380)
            mel.connect_material_expressions(dmul, "", ss, "A")
            mel.connect_material_expressions(ss_c, "", ss, "B")
            mel.connect_material_property(ss, "", unreal.MaterialProperty.MP_SUBSURFACE_COLOR)

        if is_masked and t_alp:
            ta = make_tex_sample(mel, mat, t_alp, -520, 20, is_linear=True)
            mel.connect_material_property(ta, "R", unreal.MaterialProperty.MP_OPACITY_MASK)

        # Low natural botanical specular (0.20) kills grey/silver washout!
        spec = mel.create_material_expression(mat, unreal.MaterialExpressionConstant, -220, 60)
        spec.set_editor_property("r", 0.20)
        mel.connect_material_property(spec, "", unreal.MaterialProperty.MP_SPECULAR)

        if t_arm:
            tarm = make_tex_sample(mel, mat, t_arm, -520, 180, is_linear=True)
            mel.connect_material_property(tarm, "R", unreal.MaterialProperty.MP_AMBIENT_OCCLUSION)
            # Clamp leaf roughness cleanly to natural matte 0.64..0.92
            r_clamp = mel.create_material_expression(mat, unreal.MaterialExpressionLinearInterpolate, -220, 180)
            r_clamp.set_editor_property("const_a", 0.64)
            r_clamp.set_editor_property("const_b", 0.92)
            mel.connect_material_expressions(tarm, "G", r_clamp, "Alpha")
            mel.connect_material_property(r_clamp, "", unreal.MaterialProperty.MP_ROUGHNESS)
            mel.connect_material_property(tarm, "B", unreal.MaterialProperty.MP_METALLIC)
        else:
            rc = mel.create_material_expression(mat, unreal.MaterialExpressionConstant, -220, 180)
            rc.set_editor_property("r", 0.76)
            mel.connect_material_property(rc, "", unreal.MaterialProperty.MP_ROUGHNESS)

        if t_nor:
            tn = make_tex_sample(mel, mat, t_nor, -520, 360, is_normal=True)
            mel.connect_material_property(tn, "RGB", unreal.MaterialProperty.MP_NORMAL)

        mel.recompile_material(mat)
        unreal.EditorAssetLibrary.save_asset(full_path)
        unreal.log(f"  [P4.5C FOLIAGE OK] {mat_name} (Spec=0.20, Rough=0.64..0.92, Alpine Green + SSS)")

    # Also tone down bark specular on tree trunks/branches so tree silhouettes look deeply organic!
    for bark_name in (
        "M_SM_PG_FirTree_fir_sapling_medium_branches",
        "M_SM_PG_FirTree_fir_sapling_medium_branches_dead",
        "M_SM_PG_PineTree_fir_sapling_medium_branches",
        "M_SM_PG_PineTree_fir_sapling_medium_branches_dead",
        "M_SM_PG_BroadleafTree_island_tree_01",
        "M_SM_PG_BroadleafTree_island_tree_01_branches",
    ):
        bpath = f"{DEST_PG_MAT}/{bark_name}"
        bmat = unreal.EditorAssetLibrary.load_asset(bpath)
        if not bmat:
            continue
        spec = mel.create_material_expression(bmat, unreal.MaterialExpressionConstant, -180, 480)
        spec.set_editor_property("r", 0.22)
        mel.connect_material_property(spec, "", unreal.MaterialProperty.MP_SPECULAR)
        mel.recompile_material(bmat)
        unreal.EditorAssetLibrary.save_asset(bpath)


def polish_bmw_carbon_roof():
    """Eliminate sparkling HDR specular aliasing on BMW/F1/Porsche carbon fiber roofs -> sleek satin-gloss motorsport carbon!"""
    mel = unreal.MaterialEditingLibrary
    mp_cc = getattr(unreal.MaterialProperty, "MP_CUSTOM_DATA0", getattr(unreal.MaterialProperty, "MP_CUSTOM_DATA_0", None))
    mp_ccr = getattr(unreal.MaterialProperty, "MP_CUSTOM_DATA1", getattr(unreal.MaterialProperty, "MP_CUSTOM_DATA_1", None))
    t_carb_r = unreal.EditorAssetLibrary.load_asset(f"{DEST_TEX_P4}/T_CarbonTwill_Rough")
    t_carb_n = unreal.EditorAssetLibrary.load_asset(f"{DEST_TEX_P4}/T_CarbonTwill_Norm")

    cars = [
        "/Game/Vehicles/BMW_M4_GT3/SK_BMW_M4_GT3",
        "/Game/Vehicles/ApexF1_26/SK_ApexF1_26",
        "/Game/Vehicles/Porsche_911_GT3RS/SK_Porsche_911_GT3RS",
    ]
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
            if pkg in seen or "carbon" not in base.get_name().lower():
                continue
            seen.add(pkg)
            base.set_editor_property("shading_model", unreal.MaterialShadingModel.MSM_CLEAR_COAT)
            base.set_editor_property("used_with_skeletal_mesh", True)
            # Smooth glossy lacquered motorsport carbon (albedo deep charcoal 0.035, clean subtle weave, zero sparkly silver noise!)
            bc = mel.create_material_expression(base, unreal.MaterialExpressionConstant3Vector, -360, -180)
            bc.set_editor_property("constant", unreal.LinearColor(0.032, 0.034, 0.038, 1.0))
            mel.connect_material_property(bc, "", unreal.MaterialProperty.MP_BASE_COLOR)
            bm = mel.create_material_expression(base, unreal.MaterialExpressionConstant, -360, 0)
            bm.set_editor_property("r", 0.25)
            mel.connect_material_property(bm, "", unreal.MaterialProperty.MP_METALLIC)
            br = mel.create_material_expression(base, unreal.MaterialExpressionConstant, -360, 100)
            br.set_editor_property("r", 0.24)
            mel.connect_material_property(br, "", unreal.MaterialProperty.MP_ROUGHNESS)
            if t_carb_n:
                tc = mel.create_material_expression(base, unreal.MaterialExpressionTextureCoordinate, -720, 320)
                tc.set_editor_property("u_tiling", 8.0); tc.set_editor_property("v_tiling", 8.0)
                tn = make_tex_sample(mel, base, t_carb_n, -460, 320, tc, is_normal=True)
                # Subtle 0.35 normal weave strength under smooth clearcoat lacquer (zero aliasing sparkle!)
                soft_n = make_boosted_normal(mel, base, tn, "RGB", 0.35, -220, 320)
                mel.connect_material_property(soft_n, "", unreal.MaterialProperty.MP_NORMAL)
            if mp_cc is not None and mp_ccr is not None:
                cc = mel.create_material_expression(base, unreal.MaterialExpressionConstant, -180, 520)
                cc.set_editor_property("r", 1.0)
                mel.connect_material_property(cc, "", mp_cc)
                ccr = mel.create_material_expression(base, unreal.MaterialExpressionConstant, -180, 600)
                ccr.set_editor_property("r", 0.06)
                mel.connect_material_property(ccr, "", mp_ccr)
            mel.recompile_material(base)
            unreal.EditorAssetLibrary.save_asset(pkg)
            unreal.log(f"  [P4.5C CARBON OK] Sleek lacquered motorsport carbon -> {base.get_name()}")


def update_level_exposure_and_lights():
    """Update /Game/Maps/L_VesperaGP_Circuit SkyLight (0.32 for raw 4K .exr), PitGarageLights (1400) & DSLR ACES exposure."""
    level_sub = unreal.get_editor_subsystem(unreal.LevelEditorSubsystem)
    actor_sub = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
    level_sub.load_level(LEVEL_PATH)

    for act in actor_sub.get_all_level_actors():
        lbl = act.get_actor_label()
        if lbl == "SkyLight_VesperaGP":
            slc = act.get_component_by_class(unreal.SkyLightComponent)
            if slc:
                slc.set_editor_property("intensity", 0.32)
                slc.set_editor_property("light_color", unreal.Color(230, 242, 255, 255))
                slc.set_editor_property("lower_hemisphere_is_black", False)
                unreal.log("[VESPERA][P4.5C LEVEL] Calibrated 4K HDRI SkyLight Intensity -> 0.32!")
        elif lbl.startswith("PitGarageLight_"):
            plc = act.get_component_by_class(unreal.PointLightComponent)
            if plc:
                plc.set_editor_property("intensity", 1400.0)
                plc.set_editor_property("attenuation_radius", 1600.0)
        elif lbl == "PPV_VesperaGP_Cinema":
            pps = act.get_editor_property("settings")
            def set_pp(prop, val):
                try:
                    pps.set_editor_property(f"override_{prop}", True)
                    pps.set_editor_property(prop, val)
                except Exception:
                    pass
            set_pp("film_slope", 0.88)
            set_pp("film_toe", 0.48)
            set_pp("film_shoulder", 0.26)
            set_pp("color_saturation", unreal.Vector4(1.03, 1.04, 1.02, 1.0))
            set_pp("color_contrast", unreal.Vector4(1.03, 1.03, 1.03, 1.0))
            set_pp("bloom_intensity", 0.28)
            set_pp("bloom_threshold", 1.50)
            set_pp("auto_exposure_min_brightness", 0.55)
            set_pp("auto_exposure_max_brightness", 2.10)
            set_pp("auto_exposure_bias", -0.25)
            act.set_editor_property("settings", pps)
            unreal.log("[VESPERA][P4.5C LEVEL] Calibrated DSLR Photographic Exposure (Bias=-0.25, FilmToe=0.48)!")

    level_sub.save_current_level()
    unreal.log("[VESPERA][P4.5C LEVEL] SAVED CALIBRATED LEVEL!")


def main():
    unreal.log("=== [VESPERA][PHASE 4.5C] SURGICAL SHADER, FOLIAGE & HDRI EXPOSURE CALIBRATION ===")
    pm_tarmac = unreal.EditorAssetLibrary.load_asset("/Game/Physics/PM_Tarmac")
    polish_racing_asphalt("M_GP_Asphalt_2K", (0.28, 0.29, 0.31), enable_wet=True, phys_mat=pm_tarmac)
    polish_racing_asphalt("M_GP_Runoff_2K",  (0.38, 0.39, 0.41), enable_wet=False, phys_mat=pm_tarmac)
    polish_track_white_lines()
    polish_anti_tiled_valley_terrain()
    polish_world_aligned_concrete()
    polish_barrier_and_grandstand_red()
    polish_megascans_photogrammetry_foliage()
    polish_bmw_carbon_roof()
    update_level_exposure_and_lights()
    unreal.log("=== [VESPERA][PHASE 4.5C] CALIBRATION COMPLETE! ===")


if __name__ == "__main__":
    main()
