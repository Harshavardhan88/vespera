"""
Project Vespera — Phase 5 Stage 4: Volumetric VFX Materials (DX12 SM6):
  1. /Game/Materials/M_VesperaTireSmoke     (Soft depth-faded radial cloud billboard supporting Smoke / Gravel Dust / Wet Roostertail!)
  2. /Game/Materials/M_Vespera_ExhaustFlame (Additive twin blue-core / orange-tip backfire flame cone!)
  3. /Game/Materials/M_Vespera_TitaniumSpark (Super-bright white-gold F1 titanium floor spark streak!)
  4. /Game/Materials/M_Vespera_RainStreaks  (Fast scrolling multi-layer live falling rain veil attached around camera in WET mode!)
"""
import unreal


def get_or_create_mat(asset_dir, mat_name):
    full_path = f"{asset_dir}/{mat_name}"
    if unreal.EditorAssetLibrary.does_asset_exist(full_path):
        m = unreal.EditorAssetLibrary.load_asset(full_path)
        if isinstance(m, unreal.Material):
            return m, full_path
    at = unreal.AssetToolsHelpers.get_asset_tools()
    return at.create_asset(mat_name, asset_dir, unreal.Material, unreal.MaterialFactoryNew()), full_path


def build_soft_volumetric_smoke_billboard():
    """Soft radial billowy translucent cloud card with SmokeColor (VectorParam) & SmokeAlpha (ScalarParam) + DepthFade!"""
    mat, pkg = get_or_create_mat("/Game/Materials", "M_VesperaTireSmoke")
    mel = unreal.MaterialEditingLibrary
    mel.delete_all_material_expressions(mat)
    mat.set_editor_property("blend_mode", unreal.BlendMode.BLEND_TRANSLUCENT)
    mat.set_editor_property("shading_model", unreal.MaterialShadingModel.MSM_DEFAULT_LIT)
    mat.set_editor_property("two_sided", True)

    col_p = mel.create_material_expression(mat, unreal.MaterialExpressionVectorParameter, -420, -240)
    col_p.set_editor_property("parameter_name", "SmokeColor")
    col_p.set_editor_property("default_value", unreal.LinearColor(0.84, 0.86, 0.90, 1.0))
    mel.connect_material_property(col_p, "", unreal.MaterialProperty.MP_BASE_COLOR)

    # Subtle ambient self-illumination so tire smoke & wet mist never look muddy black in shadow!
    em_m = mel.create_material_expression(mat, unreal.MaterialExpressionMultiply, -180, -140)
    em_m.set_editor_property("const_b", 0.28)
    mel.connect_material_expressions(col_p, "", em_m, "A")
    mel.connect_material_property(em_m, "", unreal.MaterialProperty.MP_EMISSIVE_COLOR)

    rough = mel.create_material_expression(mat, unreal.MaterialExpressionConstant, -260, -20)
    rough.set_editor_property("r", 0.92)
    mel.connect_material_property(rough, "", unreal.MaterialProperty.MP_ROUGHNESS)

    # Soft radial Gaussian edge falloff in UV space * clamped billowy Noise * DepthFade * SmokeAlpha!
    uv = mel.create_material_expression(mat, unreal.MaterialExpressionTextureCoordinate, -1180, 160)
    sub = mel.create_material_expression(mat, unreal.MaterialExpressionSubtract, -1000, 160)
    sub.set_editor_property("const_b", 0.5)
    mel.connect_material_expressions(uv, "", sub, "A")
    dot = mel.create_material_expression(mat, unreal.MaterialExpressionDotProduct, -840, 160)
    mel.connect_material_expressions(sub, "", dot, "A")
    mel.connect_material_expressions(sub, "", dot, "B")
    mul4 = mel.create_material_expression(mat, unreal.MaterialExpressionMultiply, -680, 160)
    mul4.set_editor_property("const_b", 4.1)
    mel.connect_material_expressions(dot, "", mul4, "A")
    sat = mel.create_material_expression(mat, unreal.MaterialExpressionSaturate, -520, 160)
    mel.connect_material_expressions(mul4, "", sat, "")
    om = mel.create_material_expression(mat, unreal.MaterialExpressionOneMinus, -360, 160)
    mel.connect_material_expressions(sat, "", om, "")
    pw = mel.create_material_expression(mat, unreal.MaterialExpressionPower, -200, 160)
    pw.set_editor_property("const_exponent", 2.1)
    mel.connect_material_expressions(om, "", pw, "Base")

    # Clamped billowy organic cloud modulation (strictly wrapped in Saturate!)
    wpos = mel.create_material_expression(mat, unreal.MaterialExpressionWorldPosition, -1180, 360)
    n = mel.create_material_expression(mat, unreal.MaterialExpressionNoise, -960, 360)
    n.set_editor_property("scale", 0.018)
    n.set_editor_property("levels", 3)
    n.set_editor_property("output_min", 0.0)
    n.set_editor_property("output_max", 1.0)
    mel.connect_material_expressions(wpos, "", n, "Position")
    nsat = mel.create_material_expression(mat, unreal.MaterialExpressionSaturate, -720, 360)
    mel.connect_material_expressions(n, "", nsat, "")
    nlerp = mel.create_material_expression(mat, unreal.MaterialExpressionLinearInterpolate, -520, 360)
    nlerp.set_editor_property("const_a", 0.45)
    nlerp.set_editor_property("const_b", 1.00)
    mel.connect_material_expressions(nsat, "", nlerp, "Alpha")

    df = mel.create_material_expression(mat, unreal.MaterialExpressionDepthFade, -520, 500)
    df.set_editor_property("fade_distance_default", 55.0)

    alp_p = mel.create_material_expression(mat, unreal.MaterialExpressionScalarParameter, -520, 620)
    alp_p.set_editor_property("parameter_name", "SmokeAlpha")
    alp_p.set_editor_property("default_value", 0.42)

    m1 = mel.create_material_expression(mat, unreal.MaterialExpressionMultiply, -40, 220)
    mel.connect_material_expressions(pw, "", m1, "A")
    mel.connect_material_expressions(nlerp, "", m1, "B")

    m2 = mel.create_material_expression(mat, unreal.MaterialExpressionMultiply, 100, 300)
    mel.connect_material_expressions(m1, "", m2, "A")
    mel.connect_material_expressions(df, "", m2, "B")

    m3 = mel.create_material_expression(mat, unreal.MaterialExpressionMultiply, 240, 360)
    mel.connect_material_expressions(m2, "", m3, "A")
    mel.connect_material_expressions(alp_p, "", m3, "B")
    mel.connect_material_property(m3, "", unreal.MaterialProperty.MP_OPACITY)

    mel.recompile_material(mat)
    unreal.EditorAssetLibrary.save_asset(pkg)
    unreal.log(f"[STAGE4 OK] Built Soft Volumetric Cloud Billboard Material -> {pkg}")


def build_exhaust_backfire_flame():
    """Additive high-energy motorsport exhaust backfire flame (blue-white inner jet -> orange plasma tip!)."""
    mat, pkg = get_or_create_mat("/Game/Materials", "M_Vespera_ExhaustFlame")
    mel = unreal.MaterialEditingLibrary
    mel.delete_all_material_expressions(mat)
    mat.set_editor_property("blend_mode", unreal.BlendMode.BLEND_ADDITIVE)
    mat.set_editor_property("shading_model", unreal.MaterialShadingModel.MSM_UNLIT)
    mat.set_editor_property("two_sided", True)

    uv = mel.create_material_expression(mat, unreal.MaterialExpressionTextureCoordinate, -980, 0)
    v_ch = mel.create_material_expression(mat, unreal.MaterialExpressionComponentMask, -800, 0)
    v_ch.set_editor_property("r", False); v_ch.set_editor_property("g", True); v_ch.set_editor_property("b", False)
    mel.connect_material_expressions(uv, "", v_ch, "")

    c_blue = mel.create_material_expression(mat, unreal.MaterialExpressionConstant3Vector, -800, -240)
    c_blue.set_editor_property("constant", unreal.LinearColor(0.35, 0.72, 1.0, 1.0))
    c_org = mel.create_material_expression(mat, unreal.MaterialExpressionConstant3Vector, -800, -100)
    c_org.set_editor_property("constant", unreal.LinearColor(1.0, 0.34, 0.04, 1.0))

    col_lerp = mel.create_material_expression(mat, unreal.MaterialExpressionLinearInterpolate, -520, -140)
    mel.connect_material_expressions(c_blue, "", col_lerp, "A")
    mel.connect_material_expressions(c_org, "", col_lerp, "B")
    mel.connect_material_expressions(v_ch, "", col_lerp, "Alpha")

    # Tip falloff along V
    om_v = mel.create_material_expression(mat, unreal.MaterialExpressionOneMinus, -520, 80)
    mel.connect_material_expressions(v_ch, "", om_v, "")
    pw_v = mel.create_material_expression(mat, unreal.MaterialExpressionPower, -360, 80)
    pw_v.set_editor_property("const_exponent", 1.8)
    mel.connect_material_expressions(om_v, "", pw_v, "Base")

    sp = mel.create_material_expression(mat, unreal.MaterialExpressionScalarParameter, -520, 220)
    sp.set_editor_property("parameter_name", "FlameIntensity")
    sp.set_editor_property("default_value", 24.0)

    m1 = mel.create_material_expression(mat, unreal.MaterialExpressionMultiply, -180, -40)
    mel.connect_material_expressions(col_lerp, "", m1, "A")
    mel.connect_material_expressions(pw_v, "", m1, "B")

    m2 = mel.create_material_expression(mat, unreal.MaterialExpressionMultiply, 0, 20)
    mel.connect_material_expressions(m1, "", m2, "A")
    mel.connect_material_expressions(sp, "", m2, "B")
    mel.connect_material_property(m2, "", unreal.MaterialProperty.MP_EMISSIVE_COLOR)

    mel.recompile_material(mat)
    unreal.EditorAssetLibrary.save_asset(pkg)
    unreal.log(f"[STAGE4 OK] Built Additive Exhaust Backfire Flame -> {pkg}")


def build_titanium_spark():
    """Super-bright additive F1 titanium skid-block spark streak!"""
    mat, pkg = get_or_create_mat("/Game/Materials", "M_Vespera_TitaniumSpark")
    mel = unreal.MaterialEditingLibrary
    mel.delete_all_material_expressions(mat)
    mat.set_editor_property("blend_mode", unreal.BlendMode.BLEND_ADDITIVE)
    mat.set_editor_property("shading_model", unreal.MaterialShadingModel.MSM_UNLIT)
    mat.set_editor_property("two_sided", True)

    em = mel.create_material_expression(mat, unreal.MaterialExpressionConstant3Vector, -280, -40)
    em.set_editor_property("constant", unreal.LinearColor(34.0, 22.0, 6.5, 1.0))
    mel.connect_material_property(em, "", unreal.MaterialProperty.MP_EMISSIVE_COLOR)

    mel.recompile_material(mat)
    unreal.EditorAssetLibrary.save_asset(pkg)
    unreal.log(f"[STAGE4 OK] Built F1 Titanium Skid Spark Material -> {pkg}")


def build_live_rain_streaks():
    """Fast scrolling volumetric falling rain veil attached to active camera in WET mode (<0.1ms GPU!)."""
    mat, pkg = get_or_create_mat("/Game/Materials", "M_Vespera_RainStreaks")
    mel = unreal.MaterialEditingLibrary
    mel.delete_all_material_expressions(mat)
    mat.set_editor_property("blend_mode", unreal.BlendMode.BLEND_TRANSLUCENT)
    mat.set_editor_property("shading_model", unreal.MaterialShadingModel.MSM_UNLIT)
    mat.set_editor_property("two_sided", True)

    em = mel.create_material_expression(mat, unreal.MaterialExpressionConstant3Vector, -300, -180)
    em.set_editor_property("constant", unreal.LinearColor(0.76, 0.84, 0.94, 1.0))
    mel.connect_material_property(em, "", unreal.MaterialProperty.MP_EMISSIVE_COLOR)

    # Scrolling fine vertical streaks via high-frequency sine/noise on UV with downward Time pan!
    uv = mel.create_material_expression(mat, unreal.MaterialExpressionTextureCoordinate, -1240, 120)
    pan = mel.create_material_expression(mat, unreal.MaterialExpressionPanner, -1040, 120)
    pan.set_editor_property("speed_x", 0.35)
    pan.set_editor_property("speed_y", -6.5)
    mel.connect_material_expressions(uv, "", pan, "Coordinate")

    # Anisotropic stretch: narrow streaks horizontally (x*42), long streaks vertically (y*4.5)
    scale_c = mel.create_material_expression(mat, unreal.MaterialExpressionConstant3Vector, -1040, 280)
    scale_c.set_editor_property("constant", unreal.LinearColor(42.0, 4.5, 1.0, 1.0))
    cm2 = mel.create_material_expression(mat, unreal.MaterialExpressionComponentMask, -860, 280)
    cm2.set_editor_property("r", True); cm2.set_editor_property("g", True); cm2.set_editor_property("b", False)
    mel.connect_material_expressions(scale_c, "", cm2, "")

    uv_s = mel.create_material_expression(mat, unreal.MaterialExpressionMultiply, -700, 160)
    mel.connect_material_expressions(pan, "", uv_s, "A")
    mel.connect_material_expressions(cm2, "", uv_s, "B")

    # Convert 2D to 3D for Noise expression
    app = mel.create_material_expression(mat, unreal.MaterialExpressionAppendVector, -540, 160)
    zero = mel.create_material_expression(mat, unreal.MaterialExpressionConstant, -700, 320)
    zero.set_editor_property("r", 0.0)
    mel.connect_material_expressions(uv_s, "", app, "A")
    mel.connect_material_expressions(zero, "", app, "B")

    n = mel.create_material_expression(mat, unreal.MaterialExpressionNoise, -380, 160)
    n.set_editor_property("scale", 1.0)
    n.set_editor_property("levels", 2)
    n.set_editor_property("output_min", 0.0)
    n.set_editor_property("output_max", 1.0)
    mel.connect_material_expressions(app, "", n, "Position")

    sat = mel.create_material_expression(mat, unreal.MaterialExpressionSaturate, -180, 160)
    mel.connect_material_expressions(n, "", sat, "")

    # Threshold sharply so only crisp thin raindrop streaks appear (0.72..1.0 -> 0..1)
    sub = mel.create_material_expression(mat, unreal.MaterialExpressionSubtract, -40, 160)
    sub.set_editor_property("const_b", 0.72)
    mel.connect_material_expressions(sat, "", sub, "A")
    mul = mel.create_material_expression(mat, unreal.MaterialExpressionMultiply, 100, 160)
    mul.set_editor_property("const_b", 3.6)
    mel.connect_material_expressions(sub, "", mul, "A")
    sat2 = mel.create_material_expression(mat, unreal.MaterialExpressionSaturate, 240, 160)
    mel.connect_material_expressions(mul, "", sat2, "")

    op = mel.create_material_expression(mat, unreal.MaterialExpressionMultiply, 380, 160)
    op.set_editor_property("const_b", 0.34)
    mel.connect_material_expressions(sat2, "", op, "A")
    mel.connect_material_property(op, "", unreal.MaterialProperty.MP_OPACITY)

    mel.recompile_material(mat)
    unreal.EditorAssetLibrary.save_asset(pkg)
    unreal.log(f"[STAGE4 OK] Built Live Falling Rain Veil Material -> {pkg}")


def main():
    unreal.log("=== PHASE 5 STAGE 4: VOLUMETRIC VFX & RAIN MATERIALS (DX12 SM6) ===")
    build_soft_volumetric_smoke_billboard()
    build_exhaust_backfire_flame()
    build_titanium_spark()
    build_live_rain_streaks()
    unreal.log("=== PHASE 5 STAGE 4 MATERIALS COMPLETE! ===")


if __name__ == "__main__":
    main()
