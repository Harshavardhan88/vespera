"""
Project Vespera — Phase 5 Stage 1: Studio Hero Car Materials, BMW Re-Import & Underbody Contact AO.
RUN WITHOUT -NullRHI so DX12 SM6 shaders compile synchronously into V:/VesperaStudio/Cache/DDC!
Deliverables:
  1. Re-imports welded Class-A smooth SK_BMW_M4_GT3.fbx preserving exact material bindings + new RearWing bone
  2. Fixes opaque pitch-black Meshesheadlight51Mtl -> crystal translucent smoked optical lens!
  3. Builds always-on crimson OLED taillights + blooming brake lights across BMW, F1-26, and Porsche 911 GT3 RS
  4. Builds yellow-gold BMW CSL front DRLs (Meshesled_FrontDRL) + flashing center FIA Rain Light (Mat_FIA_RainLight)
  5. Builds machined glowing 550-900C Carbon-Ceramic Brake Disc rotors (Mat_BMW_BrakeRotor, Caliper1Mtl, amdb11_brake_002)
  6. Upgrades metallic ClearCoat lacquer paint with subtle micro-flake sheen & rich forged-carbon dark trim
  7. Builds soft Gaussian radial Underbody Contact AO Shadow material (/Game/Materials/M_VesperaUnderbodyAO)
"""
import os
import unreal

BMW_FBX = r"V:\VesperaStudio\Project\VesperaUE5\RawAssets\Vehicles\SK_BMW_M4_GT3.fbx"
BMW_DIR = "/Game/Vehicles/BMW_M4_GT3"


def get_or_create_material(asset_dir, mat_name):
    full_path = f"{asset_dir}/{mat_name}"
    if unreal.EditorAssetLibrary.does_asset_exist(full_path):
        mat = unreal.EditorAssetLibrary.load_asset(full_path)
        if isinstance(mat, unreal.Material):
            return mat, full_path
    at = unreal.AssetToolsHelpers.get_asset_tools()
    mat = at.create_asset(mat_name, asset_dir, unreal.Material, unreal.MaterialFactoryNew())
    return mat, full_path


def get_cc_props():
    mp_cc = None
    mp_ccr = None
    for n in ("MP_CUSTOM_DATA0", "MP_CUSTOM_DATA_0", "MP_CLEAR_COAT"):
        if hasattr(unreal.MaterialProperty, n):
            mp_cc = getattr(unreal.MaterialProperty, n)
            break
    for n in ("MP_CUSTOM_DATA1", "MP_CUSTOM_DATA_1", "MP_CLEAR_COAT_ROUGHNESS"):
        if hasattr(unreal.MaterialProperty, n):
            mp_ccr = getattr(unreal.MaterialProperty, n)
            break
    return mp_cc, mp_ccr


def reimport_bmw_class_a():
    if not os.path.exists(BMW_FBX):
        unreal.log_error(f"[STAGE1] Missing FBX: {BMW_FBX}")
        return None

    task = unreal.AssetImportTask()
    task.filename = BMW_FBX
    task.destination_path = BMW_DIR
    task.destination_name = "SK_BMW_M4_GT3"
    task.automated = True
    task.replace_existing = True
    task.save = True

    opts = unreal.FbxImportUI()
    opts.set_editor_property("import_mesh", True)
    opts.set_editor_property("import_as_skeletal", True)
    opts.set_editor_property("import_animations", False)
    opts.set_editor_property("import_materials", False)
    opts.set_editor_property("import_textures", False)
    opts.set_editor_property("create_physics_asset", False)
    opts.set_editor_property("mesh_type_to_import", unreal.FBXImportType.FBXIT_SKELETAL_MESH)
    # Import exact Class-A smooth + 44-deg creased normals from Blender!
    sk_data = opts.get_editor_property("skeletal_mesh_import_data")
    if sk_data:
        try:
            sk_data.set_editor_property("normal_import_method", unreal.FBXNormalImportMethod.FBXNIM_IMPORT_NORMALS)
        except Exception as e:
            unreal.log_warning(f"[STAGE1] normal_import_method note: {e}")
        try:
            sk_data.set_editor_property("update_skeleton_reference_pose", True)
        except Exception:
            pass
    task.options = opts

    unreal.AssetToolsHelpers.get_asset_tools().import_asset_tasks([task])
    sk = unreal.EditorAssetLibrary.load_asset(f"{BMW_DIR}/SK_BMW_M4_GT3")
    unreal.log(f"[STAGE1] Re-imported Class-A SK_BMW_M4_GT3 -> {sk}")
    return sk


def build_optical_lens_material(mat, pkg):
    """Crystal clear translucent smoked optical cover glass for BMW headlights & taillights (eliminates black cutouts!)."""
    mel = unreal.MaterialEditingLibrary
    mat.set_editor_property("blend_mode", unreal.BlendMode.BLEND_TRANSLUCENT)
    mat.set_editor_property("shading_model", unreal.MaterialShadingModel.MSM_DEFAULT_LIT)
    try:
        mat.set_editor_property("translucency_lighting_mode", unreal.TranslucencyLightingMode.TLM_SURFACE_FORWARD_SHADING)
    except Exception:
        pass
    mat.set_editor_property("used_with_skeletal_mesh", True)
    mat.set_editor_property("two_sided", False)

    bc = mel.create_material_expression(mat, unreal.MaterialExpressionConstant3Vector, -300, -180)
    bc.set_editor_property("constant", unreal.LinearColor(0.04, 0.04, 0.05, 1.0))
    mel.connect_material_property(bc, "", unreal.MaterialProperty.MP_BASE_COLOR)

    met = mel.create_material_expression(mat, unreal.MaterialExpressionConstant, -300, -40)
    met.set_editor_property("r", 0.02)
    mel.connect_material_property(met, "", unreal.MaterialProperty.MP_METALLIC)

    spec = mel.create_material_expression(mat, unreal.MaterialExpressionConstant, -300, 40)
    spec.set_editor_property("r", 0.95)
    mel.connect_material_property(spec, "", unreal.MaterialProperty.MP_SPECULAR)

    rough = mel.create_material_expression(mat, unreal.MaterialExpressionConstant, -300, 120)
    rough.set_editor_property("r", 0.035)
    mel.connect_material_property(rough, "", unreal.MaterialProperty.MP_ROUGHNESS)

    fres = mel.create_material_expression(mat, unreal.MaterialExpressionFresnel, -540, 240)
    fres.set_editor_property("exponent", 4.0)
    lerp = mel.create_material_expression(mat, unreal.MaterialExpressionLinearInterpolate, -280, 240)
    lerp.set_editor_property("const_a", 0.14)
    lerp.set_editor_property("const_b", 0.52)
    mel.connect_material_expressions(fres, "", lerp, "Alpha")
    mel.connect_material_property(lerp, "", unreal.MaterialProperty.MP_OPACITY)

    mel.recompile_material(mat)
    unreal.EditorAssetLibrary.save_asset(pkg)
    unreal.log(f"  [STAGE1 OK] Crystal Optical Lens -> {pkg}")


def build_oled_taillight_material(mat, pkg, param_name="BrakeLightIntensity", default_emissive=3.4, tint=(1.0, 0.015, 0.010)):
    """Always-on deep crimson OLED taillight shader with dynamic BrakeLightIntensity / RainLightIntensity bloom!"""
    mel = unreal.MaterialEditingLibrary
    mat.set_editor_property("blend_mode", unreal.BlendMode.BLEND_OPAQUE)
    mat.set_editor_property("shading_model", unreal.MaterialShadingModel.MSM_DEFAULT_LIT)
    mat.set_editor_property("used_with_skeletal_mesh", True)

    bc = mel.create_material_expression(mat, unreal.MaterialExpressionConstant3Vector, -360, -180)
    bc.set_editor_property("constant", unreal.LinearColor(0.35 * tint[0], 0.015, 0.015, 1.0))
    mel.connect_material_property(bc, "", unreal.MaterialProperty.MP_BASE_COLOR)

    met = mel.create_material_expression(mat, unreal.MaterialExpressionConstant, -360, -40)
    met.set_editor_property("r", 0.08)
    mel.connect_material_property(met, "", unreal.MaterialProperty.MP_METALLIC)

    rough = mel.create_material_expression(mat, unreal.MaterialExpressionConstant, -360, 40)
    rough.set_editor_property("r", 0.06)
    mel.connect_material_property(rough, "", unreal.MaterialProperty.MP_ROUGHNESS)

    spec = mel.create_material_expression(mat, unreal.MaterialExpressionConstant, -360, 120)
    spec.set_editor_property("r", 0.90)
    mel.connect_material_property(spec, "", unreal.MaterialProperty.MP_SPECULAR)

    col = mel.create_material_expression(mat, unreal.MaterialExpressionConstant3Vector, -540, 240)
    col.set_editor_property("constant", unreal.LinearColor(tint[0], tint[1], tint[2], 1.0))

    sp = mel.create_material_expression(mat, unreal.MaterialExpressionScalarParameter, -540, 380)
    sp.set_editor_property("parameter_name", param_name)
    sp.set_editor_property("default_value", default_emissive)

    mul = mel.create_material_expression(mat, unreal.MaterialExpressionMultiply, -240, 280)
    mel.connect_material_expressions(col, "", mul, "A")
    mel.connect_material_expressions(sp, "", mul, "B")
    mel.connect_material_property(mul, "", unreal.MaterialProperty.MP_EMISSIVE_COLOR)

    mel.recompile_material(mat)
    unreal.EditorAssetLibrary.save_asset(pkg)
    unreal.log(f"  [STAGE1 OK] Crimson OLED Light ({param_name}={default_emissive}) -> {pkg}")


def build_front_drl_material(mat, pkg):
    """BMW M4 GT3 signature yellow-gold CSL motorsport laser DRLs!"""
    mel = unreal.MaterialEditingLibrary
    mat.set_editor_property("blend_mode", unreal.BlendMode.BLEND_OPAQUE)
    mat.set_editor_property("shading_model", unreal.MaterialShadingModel.MSM_DEFAULT_LIT)
    mat.set_editor_property("used_with_skeletal_mesh", True)

    bc = mel.create_material_expression(mat, unreal.MaterialExpressionConstant3Vector, -300, -120)
    bc.set_editor_property("constant", unreal.LinearColor(0.95, 0.78, 0.16, 1.0))
    mel.connect_material_property(bc, "", unreal.MaterialProperty.MP_BASE_COLOR)

    rough = mel.create_material_expression(mat, unreal.MaterialExpressionConstant, -300, 0)
    rough.set_editor_property("r", 0.08)
    mel.connect_material_property(rough, "", unreal.MaterialProperty.MP_ROUGHNESS)

    em = mel.create_material_expression(mat, unreal.MaterialExpressionConstant3Vector, -300, 120)
    em.set_editor_property("constant", unreal.LinearColor(7.5, 5.2, 0.55, 1.0))
    mel.connect_material_property(em, "", unreal.MaterialProperty.MP_EMISSIVE_COLOR)

    mel.recompile_material(mat)
    unreal.EditorAssetLibrary.save_asset(pkg)
    unreal.log(f"  [STAGE1 OK] BMW GT3 Yellow CSL Front DRL -> {pkg}")


def build_brake_rotor_material(mat, pkg):
    """Machined carbon-ceramic brake disc with 550-900C incandescent BrakeGlowIntensity parameter."""
    mel = unreal.MaterialEditingLibrary
    mat.set_editor_property("blend_mode", unreal.BlendMode.BLEND_OPAQUE)
    mat.set_editor_property("shading_model", unreal.MaterialShadingModel.MSM_DEFAULT_LIT)
    mat.set_editor_property("used_with_skeletal_mesh", True)

    bc = mel.create_material_expression(mat, unreal.MaterialExpressionConstant3Vector, -360, -180)
    bc.set_editor_property("constant", unreal.LinearColor(0.14, 0.145, 0.16, 1.0))
    mel.connect_material_property(bc, "", unreal.MaterialProperty.MP_BASE_COLOR)

    met = mel.create_material_expression(mat, unreal.MaterialExpressionConstant, -360, -40)
    met.set_editor_property("r", 0.78)
    mel.connect_material_property(met, "", unreal.MaterialProperty.MP_METALLIC)

    rough = mel.create_material_expression(mat, unreal.MaterialExpressionConstant, -360, 40)
    rough.set_editor_property("r", 0.30)
    mel.connect_material_property(rough, "", unreal.MaterialProperty.MP_ROUGHNESS)

    glow_col = mel.create_material_expression(mat, unreal.MaterialExpressionConstant3Vector, -540, 180)
    glow_col.set_editor_property("constant", unreal.LinearColor(1.0, 0.16, 0.012, 1.0))

    sp = mel.create_material_expression(mat, unreal.MaterialExpressionScalarParameter, -540, 320)
    sp.set_editor_property("parameter_name", "BrakeGlowIntensity")
    sp.set_editor_property("default_value", 0.0)

    mul = mel.create_material_expression(mat, unreal.MaterialExpressionMultiply, -240, 220)
    mel.connect_material_expressions(glow_col, "", mul, "A")
    mel.connect_material_expressions(sp, "", mul, "B")
    mel.connect_material_property(mul, "", unreal.MaterialProperty.MP_EMISSIVE_COLOR)

    mel.recompile_material(mat)
    unreal.EditorAssetLibrary.save_asset(pkg)
    unreal.log(f"  [STAGE1 OK] Ceramic Brake Rotor (BrakeGlowIntensity) -> {pkg}")


def upgrade_clearcoat_paint(mat, pkg, metallic=0.45, rough_lo=0.09, rough_hi=0.14, cc_rough=0.02):
    """Keep existing BaseColor texture graph intact; upgrade ClearCoat + clamped metallic micro-flake sparkle!"""
    mel = unreal.MaterialEditingLibrary
    mp_cc, mp_ccr = get_cc_props()
    mat.set_editor_property("shading_model", unreal.MaterialShadingModel.MSM_CLEAR_COAT)
    mat.set_editor_property("used_with_skeletal_mesh", True)

    # Subtle micro-flake noise (STRICTLY clamped with Saturate to prevent [0,1] overshoot!)
    wp = mel.create_material_expression(mat, unreal.MaterialExpressionWorldPosition, -960, 340)
    noise = mel.create_material_expression(mat, unreal.MaterialExpressionNoise, -740, 340)
    noise.set_editor_property("scale", 2.8)
    noise.set_editor_property("levels", 2)
    noise.set_editor_property("output_min", 0.0)
    noise.set_editor_property("output_max", 1.0)
    mel.connect_material_expressions(wp, "", noise, "Position")

    sat = mel.create_material_expression(mat, unreal.MaterialExpressionSaturate, -520, 340)
    mel.connect_material_expressions(noise, "", sat, "")

    r_lerp = mel.create_material_expression(mat, unreal.MaterialExpressionLinearInterpolate, -280, 340)
    r_lerp.set_editor_property("const_a", rough_lo)
    r_lerp.set_editor_property("const_b", rough_hi)
    mel.connect_material_expressions(sat, "", r_lerp, "Alpha")
    mel.connect_material_property(r_lerp, "", unreal.MaterialProperty.MP_ROUGHNESS)

    bm = mel.create_material_expression(mat, unreal.MaterialExpressionConstant, -280, 440)
    bm.set_editor_property("r", metallic)
    mel.connect_material_property(bm, "", unreal.MaterialProperty.MP_METALLIC)

    if mp_cc is not None:
        cc = mel.create_material_expression(mat, unreal.MaterialExpressionConstant, -280, 520)
        cc.set_editor_property("r", 1.0)
        mel.connect_material_property(cc, "", mp_cc)
    if mp_ccr is not None:
        ccr = mel.create_material_expression(mat, unreal.MaterialExpressionConstant, -280, 600)
        ccr.set_editor_property("r", cc_rough)
        mel.connect_material_property(ccr, "", mp_ccr)

    mel.recompile_material(mat)
    unreal.EditorAssetLibrary.save_asset(pkg)
    unreal.log(f"  [STAGE1 OK] ClearCoat Studio Paint (M={metallic}, R={rough_lo}-{rough_hi}, CCR={cc_rough}) -> {pkg}")


def upgrade_dark_carbon_trim(mat, pkg, roughness=0.22, metallic=0.14):
    """Rich satin carbon/piano trim without disturbing BaseColor texture wiring."""
    mel = unreal.MaterialEditingLibrary
    mat.set_editor_property("used_with_skeletal_mesh", True)
    r = mel.create_material_expression(mat, unreal.MaterialExpressionConstant, -240, 340)
    r.set_editor_property("r", roughness)
    mel.connect_material_property(r, "", unreal.MaterialProperty.MP_ROUGHNESS)
    m = mel.create_material_expression(mat, unreal.MaterialExpressionConstant, -240, 420)
    m.set_editor_property("r", metallic)
    mel.connect_material_property(m, "", unreal.MaterialProperty.MP_METALLIC)
    mel.recompile_material(mat)
    unreal.EditorAssetLibrary.save_asset(pkg)
    unreal.log(f"  [STAGE1 OK] Satin Carbon Trim -> {pkg}")


def build_underbody_contact_ao_material():
    """Soft Gaussian elliptical rounded-rect Underbody Contact AO Shadow plane material (/Game/Materials/M_VesperaUnderbodyAO)."""
    mat, pkg = get_or_create_material("/Game/Materials", "M_VesperaUnderbodyAO")
    mel = unreal.MaterialEditingLibrary
    mat.set_editor_property("blend_mode", unreal.BlendMode.BLEND_TRANSLUCENT)
    mat.set_editor_property("shading_model", unreal.MaterialShadingModel.MSM_UNLIT)
    mat.set_editor_property("two_sided", False)
    try:
        mat.set_editor_property("cast_shadow_as_masked", False)
    except Exception:
        pass

    # Pure deep neutral shadow black
    em = mel.create_material_expression(mat, unreal.MaterialExpressionConstant3Vector, -280, -140)
    em.set_editor_property("constant", unreal.LinearColor(0.008, 0.009, 0.012, 1.0))
    mel.connect_material_property(em, "", unreal.MaterialProperty.MP_EMISSIVE_COLOR)

    # Soft rounded-box radial falloff in UV space:
    # d = abs(UV - 0.5) * 2.0  ->  0 at center, 1 at edges
    # boxDist = length(max(d - (0.58, 0.52), 0)) / 0.44
    # alpha = pow(saturate(1 - boxDist), 1.85) * 0.84
    uv = mel.create_material_expression(mat, unreal.MaterialExpressionTextureCoordinate, -1200, 120)
    sub = mel.create_material_expression(mat, unreal.MaterialExpressionSubtract, -1000, 120)
    sub.set_editor_property("const_b", 0.5)
    mel.connect_material_expressions(uv, "", sub, "A")

    ab = mel.create_material_expression(mat, unreal.MaterialExpressionAbs, -840, 120)
    mel.connect_material_expressions(sub, "", ab, "")

    mul2 = mel.create_material_expression(mat, unreal.MaterialExpressionMultiply, -700, 120)
    mul2.set_editor_property("const_b", 2.0)
    mel.connect_material_expressions(ab, "", mul2, "A")

    # Separate X & Y so the shadow matches the sleek rectangular car footprint with feathered corners!
    cm = mel.create_material_expression(mat, unreal.MaterialExpressionComponentMask, -540, 40)
    cm.set_editor_property("r", True)
    cm.set_editor_property("g", False)
    cm.set_editor_property("b", False)
    mel.connect_material_expressions(mul2, "", cm, "")

    cmy = mel.create_material_expression(mat, unreal.MaterialExpressionComponentMask, -540, 200)
    cmy.set_editor_property("r", False)
    cmy.set_editor_property("g", True)
    cmy.set_editor_property("b", False)
    mel.connect_material_expressions(mul2, "", cmy, "")

    # Soft box distance: max(0, x - 0.56)^2 + max(0, y - 0.50)^2
    sx = mel.create_material_expression(mat, unreal.MaterialExpressionSubtract, -380, 40)
    sx.set_editor_property("const_b", 0.56)
    mel.connect_material_expressions(cm, "", sx, "A")
    mx = mel.create_material_expression(mat, unreal.MaterialExpressionMax, -240, 40)
    mx.set_editor_property("const_b", 0.0)
    mel.connect_material_expressions(sx, "", mx, "A")
    px = mel.create_material_expression(mat, unreal.MaterialExpressionMultiply, -120, 40)
    mel.connect_material_expressions(mx, "", px, "A")
    mel.connect_material_expressions(mx, "", px, "B")

    sy = mel.create_material_expression(mat, unreal.MaterialExpressionSubtract, -380, 200)
    sy.set_editor_property("const_b", 0.50)
    mel.connect_material_expressions(cmy, "", sy, "A")
    my = mel.create_material_expression(mat, unreal.MaterialExpressionMax, -240, 200)
    my.set_editor_property("const_b", 0.0)
    mel.connect_material_expressions(sy, "", my, "A")
    py = mel.create_material_expression(mat, unreal.MaterialExpressionMultiply, -120, 200)
    mel.connect_material_expressions(my, "", py, "A")
    mel.connect_material_expressions(my, "", py, "B")

    add = mel.create_material_expression(mat, unreal.MaterialExpressionAdd, 10, 120)
    mel.connect_material_expressions(px, "", add, "A")
    mel.connect_material_expressions(py, "", add, "B")

    sq = mel.create_material_expression(mat, unreal.MaterialExpressionSquareRoot, 130, 120)
    mel.connect_material_expressions(add, "", sq, "")

    div = mel.create_material_expression(mat, unreal.MaterialExpressionDivide, 250, 120)
    div.set_editor_property("const_b", 0.44)
    mel.connect_material_expressions(sq, "", div, "A")

    sat = mel.create_material_expression(mat, unreal.MaterialExpressionSaturate, 370, 120)
    mel.connect_material_expressions(div, "", sat, "")

    om = mel.create_material_expression(mat, unreal.MaterialExpressionOneMinus, 490, 120)
    mel.connect_material_expressions(sat, "", om, "")

    pw = mel.create_material_expression(mat, unreal.MaterialExpressionPower, 610, 120)
    pw.set_editor_property("const_exponent", 1.85)
    mel.connect_material_expressions(om, "", pw, "Base")

    # Dynamic AOStrength scalar (default 0.84 for daylight/garage, dims cleanly in floodlit night!)
    ao_sp = mel.create_material_expression(mat, unreal.MaterialExpressionScalarParameter, 610, 260)
    ao_sp.set_editor_property("parameter_name", "AOStrength")
    ao_sp.set_editor_property("default_value", 0.84)

    op = mel.create_material_expression(mat, unreal.MaterialExpressionMultiply, 780, 140)
    mel.connect_material_expressions(pw, "", op, "A")
    mel.connect_material_expressions(ao_sp, "", op, "B")
    mel.connect_material_property(op, "", unreal.MaterialProperty.MP_OPACITY)

    mel.recompile_material(mat)
    unreal.EditorAssetLibrary.save_asset(pkg)
    unreal.log(f"[STAGE1 OK] Built Soft Underbody Contact AO Material -> {pkg}")


def main():
    unreal.log("=== PHASE 5 STAGE 1: HERO CAR STUDIO FINISH & BMW CLASS-A RE-IMPORT ===")

    # 1. Re-import smooth Class-A BMW M4 GT3 FBX
    sk_bmw = reimport_bmw_class_a()

    # 2. Create/upgrade BMW new & existing studio materials
    m_rear_oled, p_rear_oled = get_or_create_material(BMW_DIR, "Meshesled_RearOLED")
    build_oled_taillight_material(m_rear_oled, p_rear_oled, "BrakeLightIntensity", 3.8, (1.0, 0.015, 0.010))

    m_front_drl, p_front_drl = get_or_create_material(BMW_DIR, "Meshesled_FrontDRL")
    build_front_drl_material(m_front_drl, p_front_drl)

    m_rain, p_rain = get_or_create_material(BMW_DIR, "Mat_FIA_RainLight")
    build_oled_taillight_material(m_rain, p_rain, "RainLightIntensity", 5.0, (1.0, 0.012, 0.008))

    m_rotor, p_rotor = get_or_create_material(BMW_DIR, "Mat_BMW_BrakeRotor")
    build_brake_rotor_material(m_rotor, p_rotor)

    # Upgrade existing BMW optical lens, taillights, calipers, paint & carbon trim
    for mname, fn in [
        ("Meshesheadlight51Mtl", lambda m, p: build_optical_lens_material(m, p)),
        ("Meshesredlight1Mtl", lambda m, p: build_oled_taillight_material(m, p, "BrakeLightIntensity", 3.6, (1.0, 0.016, 0.010))),
        ("Meshestail71Mtl", lambda m, p: build_oled_taillight_material(m, p, "BrakeLightIntensity", 3.2, (1.0, 0.020, 0.010))),
        ("Caliper1Mtl", lambda m, p: build_brake_rotor_material(m, p)),
        ("Mesheswhite41Mtl", lambda m, p: upgrade_clearcoat_paint(m, p, metallic=0.06, rough_lo=0.08, rough_hi=0.12, cc_rough=0.02)),
        ("Mesheslivery1Mtl", lambda m, p: upgrade_clearcoat_paint(m, p, metallic=0.46, rough_lo=0.09, rough_hi=0.14, cc_rough=0.02)),
        ("Meshesbody151Mtl", lambda m, p: upgrade_clearcoat_paint(m, p, metallic=0.48, rough_lo=0.09, rough_hi=0.14, cc_rough=0.02)),
        ("Meshesblack151Mtl", lambda m, p: upgrade_dark_carbon_trim(m, p, roughness=0.22, metallic=0.15)),
        ("Meshesblack161Mtl", lambda m, p: upgrade_dark_carbon_trim(m, p, roughness=0.24, metallic=0.12)),
        ("Meshespillars1Mtl", lambda m, p: upgrade_dark_carbon_trim(m, p, roughness=0.16, metallic=0.10)),
        ("Mesheszx1Mtl", lambda m, p: upgrade_dark_carbon_trim(m, p, roughness=0.26, metallic=0.18)),
    ]:
        pkg = f"{BMW_DIR}/{mname}"
        m = unreal.EditorAssetLibrary.load_asset(pkg)
        if isinstance(m, unreal.Material):
            fn(m, pkg)
        else:
            unreal.log_warning(f"[STAGE1] BMW mat missing: {pkg}")

    # 3. Re-bind ALL material slots cleanly on SK_BMW_M4_GT3 by exact slot name!
    if sk_bmw:
        slots = sk_bmw.get_editor_property("materials")
        bound = 0
        for idx, slot in enumerate(slots):
            sname = str(slot.get_editor_property("material_slot_name"))
            target_pkg = f"{BMW_DIR}/{sname}"
            if unreal.EditorAssetLibrary.does_asset_exist(target_pkg):
                mat_asset = unreal.EditorAssetLibrary.load_asset(target_pkg)
                if mat_asset:
                    slot.set_editor_property("material_interface", mat_asset)
                    bound += 1
                    unreal.log(f"  [BMW SLOT {idx}] {sname} -> {target_pkg}")
            else:
                unreal.log_warning(f"  [BMW SLOT {idx}] Unmatched slot={sname}")
        sk_bmw.set_editor_property("materials", slots)
        unreal.EditorAssetLibrary.save_asset(f"{BMW_DIR}/SK_BMW_M4_GT3")
        unreal.log(f"[STAGE1 OK] Re-bound {bound}/{len(slots)} materials on SK_BMW_M4_GT3 & saved!")

    # 4. Upgrade Apex F1-26 rear FIA rain/ERS LED & Porsche 911 GT3 RS OLED lightbar + ceramic rotors!
    for pkg, fn in [
        ("/Game/Vehicles/ApexF1_26/EXT_clearled_security", lambda m, p: build_oled_taillight_material(m, p, "RainLightIntensity", 5.5, (1.0, 0.015, 0.008))),
        ("/Game/Vehicles/ApexF1_26/indicator_lights", lambda m, p: build_oled_taillight_material(m, p, "BrakeLightIntensity", 3.5, (1.0, 0.02, 0.01))),
        ("/Game/Vehicles/Porsche_911_GT3RS/TwiXeR_992_taillight_running_001", lambda m, p: build_oled_taillight_material(m, p, "BrakeLightIntensity", 3.6, (1.0, 0.015, 0.010))),
        ("/Game/Vehicles/Porsche_911_GT3RS/TwiXeR_992_brakelight_1_002", lambda m, p: build_oled_taillight_material(m, p, "BrakeLightIntensity", 3.6, (1.0, 0.015, 0.010))),
        ("/Game/Vehicles/Porsche_911_GT3RS/amdb11_brake_002", lambda m, p: build_brake_rotor_material(m, p)),
        ("/Game/Vehicles/Porsche_911_GT3RS/amdb11_caliper_002", lambda m, p: build_brake_rotor_material(m, p)),
    ]:
        m = unreal.EditorAssetLibrary.load_asset(pkg)
        if isinstance(m, unreal.Material):
            fn(m, pkg)

    # 5. Build Soft Radial Underbody Contact AO Shadow Material
    build_underbody_contact_ao_material()

    unreal.log("=== PHASE 5 STAGE 1 ASSET & SHADER PASS COMPLETE! ===")


if __name__ == "__main__":
    main()
