"""
Project Vespera — Pass 1 Asset & Shader Fixer:
  1. Re-imports fixed +X-forward SK_Porsche_911_GT3RS.fbx, ensures bUsedWithSkeletalMesh=True on all materials,
     and re-applies ClearCoat, Dynamic Brake Lights (BrakeLightIntensity), and Thermal Brake Glow (BrakeGlowIntensity).
  2. Converts ALL car window/windshield glass materials across BMW & Porsche to crystal-clear tinted Translucent glass
     (BLEND_Translucent, TLM_Surface, Opacity=0.14, TwoSided=True) so Cockpit View sees 100% clearly outside!
  3. Adds subtle self-illuminating emissive readability to dashboard gauges/displays (dash, gauges, display, revs)
     so cockpit interiors & instruments are crisp and clearly legible!
  4. Updates M_VesperaTarmac_2K UV tiling (680 x 450) for our massive 6 km x 4 km Top-Speed Proving Ground + GP Circuit.
"""
import os
import unreal

RAW_PORSCHE_FBX = r"V:\VesperaStudio\Project\VesperaUE5\RawAssets\Vehicles\SK_Porsche_911_GT3RS.fbx"


def reimport_fixed_porsche():
    if not os.path.exists(RAW_PORSCHE_FBX):
        unreal.log_error(f"[VESPERA] Missing re-rigged Porsche FBX: {RAW_PORSCHE_FBX}")
        return None

    task = unreal.AssetImportTask()
    task.filename = RAW_PORSCHE_FBX
    task.destination_path = "/Game/Vehicles/Porsche_911_GT3RS"
    task.destination_name = "SK_Porsche_911_GT3RS"
    task.automated = True
    task.replace_existing = True
    task.save = True

    opts = unreal.FbxImportUI()
    opts.set_editor_property("import_mesh", True)
    opts.set_editor_property("import_as_skeletal", True)
    opts.set_editor_property("import_animations", False)
    opts.set_editor_property("import_materials", True)
    opts.set_editor_property("import_textures", True)
    opts.set_editor_property("create_physics_asset", True)
    opts.set_editor_property("mesh_type_to_import", unreal.FBXImportType.FBXIT_SKELETAL_MESH)
    task.options = opts

    unreal.AssetToolsHelpers.get_asset_tools().import_asset_tasks([task])
    sk = unreal.EditorAssetLibrary.load_asset("/Game/Vehicles/Porsche_911_GT3RS/SK_Porsche_911_GT3RS")
    unreal.log(f"[VESPERA][PORSCHE] Re-imported +X-forward SK_Porsche_911_GT3RS -> loaded={sk is not None}")
    return sk


def upgrade_all_car_cockpit_glass_and_shaders():
    mel = unreal.MaterialEditingLibrary
    car_paths = [
        "/Game/Vehicles/BMW_M4_GT3/SK_BMW_M4_GT3",
        "/Game/Vehicles/ApexF1_26/SK_ApexF1_26",
        "/Game/Vehicles/Porsche_911_GT3RS/SK_Porsche_911_GT3RS",
    ]
    glass_fixed = 0
    dash_lit = 0
    clearcoat_fixed = 0
    brake_lights = 0
    brake_glows = 0
    skeletal_fixed = 0

    for sk_path in car_paths:
        sk = unreal.EditorAssetLibrary.load_asset(sk_path)
        if not sk:
            continue
        mats = sk.get_editor_property("materials")
        seen = set()
        for slot in mats:
            mi = slot.get_editor_property("material_interface")
            if not mi:
                continue
            base_mat = mi.get_base_material() if hasattr(mi, "get_base_material") else mi
            if not base_mat or not isinstance(base_mat, unreal.Material):
                continue
            pkg = base_mat.get_outer().get_name()
            if pkg in seen:
                continue
            seen.add(pkg)
            lname = base_mat.get_name().lower()
            modified = False

            if not base_mat.get_editor_property("used_with_skeletal_mesh"):
                base_mat.set_editor_property("used_with_skeletal_mesh", True)
                skeletal_fixed += 1
                modified = True

            # 1. Crystal-Clear Translucent Automotive Windshield & Window Glass (fixes blocked Cockpit view!)
            is_glass = any(k in lname for k in ("window", "blackglass", "glass", "windshield"))
            if is_glass and not any(k in lname for k in ("light", "tail", "headlight", "indicator")):
                # NOTE: Never call delete_all_material_expressions on FBX-imported materials (can hit !IsRooted assert)!
                # Connecting directly to material pins cleanly overrides all old connections.
                base_mat.set_editor_property("blend_mode", unreal.BlendMode.BLEND_TRANSLUCENT)
                base_mat.set_editor_property("shading_model", unreal.MaterialShadingModel.MSM_DEFAULT_LIT)
                base_mat.set_editor_property("translucency_lighting_mode", unreal.TranslucencyLightingMode.TLM_SURFACE)
                base_mat.set_editor_property("two_sided", True)

                col = mel.create_material_expression(base_mat, unreal.MaterialExpressionConstant3Vector, -320, 420)
                col.set_editor_property("constant", unreal.LinearColor(0.06, 0.09, 0.12, 1.0))
                mel.connect_material_property(col, "", unreal.MaterialProperty.MP_BASE_COLOR)

                spec = mel.create_material_expression(base_mat, unreal.MaterialExpressionConstant, -320, 520)
                spec.set_editor_property("r", 0.92)
                mel.connect_material_property(spec, "", unreal.MaterialProperty.MP_SPECULAR)

                rgh = mel.create_material_expression(base_mat, unreal.MaterialExpressionConstant, -320, 600)
                rgh.set_editor_property("r", 0.04)
                mel.connect_material_property(rgh, "", unreal.MaterialProperty.MP_ROUGHNESS)

                # Crystal-clear 13% opacity (87% see-through!) so exterior road & horizon are 100% sharp from Cockpit!
                op = mel.create_material_expression(base_mat, unreal.MaterialExpressionConstant, -320, 680)
                op.set_editor_property("r", 0.13)
                mel.connect_material_property(op, "", unreal.MaterialProperty.MP_OPACITY)

                glass_fixed += 1
                modified = True
            else:
                # 2. Automotive ClearCoat Paint
                is_paint = any(k in lname for k in ("body", "livery", "carpaint", "paint_primary", "paint_secondary", "paint_accent", "white41"))
                if is_paint:
                    if base_mat.get_editor_property("shading_model") != unreal.MaterialShadingModel.MSM_CLEAR_COAT:
                        base_mat.set_editor_property("shading_model", unreal.MaterialShadingModel.MSM_CLEAR_COAT)
                        modified = True
                    clearcoat_fixed += 1

                # 3. Dynamic Rear LED Brake Lights
                is_brake_light = any(k in lname for k in ("redlight", "tail", "brakelight", "clearled", "indicator"))
                if is_brake_light:
                    existing = [str(p) for p in mel.get_scalar_parameter_names(base_mat)]
                    if "BrakeLightIntensity" not in existing:
                        sp = mel.create_material_expression(base_mat, unreal.MaterialExpressionScalarParameter, -420, 580)
                        sp.set_editor_property("parameter_name", "BrakeLightIntensity")
                        sp.set_editor_property("default_value", 0.18)
                        red = mel.create_material_expression(base_mat, unreal.MaterialExpressionConstant3Vector, -420, 680)
                        red.set_editor_property("constant", unreal.LinearColor(1.0, 0.04, 0.02, 1.0))
                        mul = mel.create_material_expression(base_mat, unreal.MaterialExpressionMultiply, -180, 620)
                        mel.connect_material_expressions(red, "", mul, "A")
                        mel.connect_material_expressions(sp, "", mul, "B")
                        mel.connect_material_property(mul, "", unreal.MaterialProperty.MP_EMISSIVE_COLOR)
                        modified = True
                    brake_lights += 1

                # 4. Thermal Glowing Carbon-Ceramic Brakes
                is_brake_disc = ("caliper" in lname) or ("brake" in lname and "brakelight" not in lname)
                if is_brake_disc:
                    existing = [str(p) for p in mel.get_scalar_parameter_names(base_mat)]
                    if "BrakeGlowIntensity" not in existing:
                        sp = mel.create_material_expression(base_mat, unreal.MaterialExpressionScalarParameter, -420, 580)
                        sp.set_editor_property("parameter_name", "BrakeGlowIntensity")
                        sp.set_editor_property("default_value", 0.0)
                        hot = mel.create_material_expression(base_mat, unreal.MaterialExpressionConstant3Vector, -420, 680)
                        hot.set_editor_property("constant", unreal.LinearColor(1.0, 0.22, 0.02, 1.0))
                        mul = mel.create_material_expression(base_mat, unreal.MaterialExpressionMultiply, -180, 620)
                        mel.connect_material_expressions(hot, "", mul, "A")
                        mel.connect_material_expressions(sp, "", mul, "B")
                        mel.connect_material_property(mul, "", unreal.MaterialProperty.MP_EMISSIVE_COLOR)
                        modified = True
                    brake_glows += 1

                # 5. Subtle Crisp Instrument Backlight on Cockpit Gauges / Displays
                is_dash = any(k in lname for k in ("dash", "gauge", "display", "vehicle_revs"))
                if is_dash and not is_brake_light:
                    existing = [str(p) for p in mel.get_scalar_parameter_names(base_mat)]
                    if "DashBacklight" not in existing:
                        sp = mel.create_material_expression(base_mat, unreal.MaterialExpressionScalarParameter, -420, 760)
                        sp.set_editor_property("parameter_name", "DashBacklight")
                        sp.set_editor_property("default_value", 0.55)
                        tint = mel.create_material_expression(base_mat, unreal.MaterialExpressionConstant3Vector, -420, 860)
                        tint.set_editor_property("constant", unreal.LinearColor(0.35, 0.42, 0.50, 1.0))
                        mul = mel.create_material_expression(base_mat, unreal.MaterialExpressionMultiply, -180, 800)
                        mel.connect_material_expressions(tint, "", mul, "A")
                        mel.connect_material_expressions(sp, "", mul, "B")
                        mel.connect_material_property(mul, "", unreal.MaterialProperty.MP_EMISSIVE_COLOR)
                        dash_lit += 1
                        modified = True

            if modified:
                mel.recompile_material(base_mat)
                unreal.EditorAssetLibrary.save_asset(pkg)

    unreal.log(
        f"[VESPERA][SHADER] TransparentGlass={glass_fixed}, DashBacklight={dash_lit}, "
        f"ClearCoat={clearcoat_fixed}, BrakeLights={brake_lights}, BrakeGlow={brake_glows}, "
        f"SkeletalFlagFixed={skeletal_fixed}"
    )


def retile_tarmac_for_6km_runway():
    full_path = "/Game/Materials/M_VesperaTarmac_2K"
    mat = unreal.EditorAssetLibrary.load_asset(full_path)
    pm_tarmac = unreal.EditorAssetLibrary.load_asset("/Game/Physics/PM_Tarmac")
    if not mat:
        return

    mel = unreal.MaterialEditingLibrary
    mel.delete_all_material_expressions(mat)

    tex_coord = mel.create_material_expression(mat, unreal.MaterialExpressionTextureCoordinate, -820, 0)
    tex_coord.set_editor_property("u_tiling", 680.0)
    tex_coord.set_editor_property("v_tiling", 450.0)

    wet_param = mel.create_material_expression(mat, unreal.MaterialExpressionScalarParameter, -560, -420)
    wet_param.set_editor_property("parameter_name", "Wetness")
    wet_param.set_editor_property("default_value", 0.0)

    diff_tex = unreal.EditorAssetLibrary.load_asset("/Game/Textures/PBR/Asphalt02/asphalt_02_diff_2k")
    rough_tex = unreal.EditorAssetLibrary.load_asset("/Game/Textures/PBR/Asphalt02/asphalt_02_rough_2k")
    norm_tex = unreal.EditorAssetLibrary.load_asset("/Game/Textures/PBR/Asphalt02/asphalt_02_nor_gl_2k")

    if diff_tex:
        t_diff = mel.create_material_expression(mat, unreal.MaterialExpressionTextureSample, -540, -180)
        t_diff.texture = diff_tex
        mel.connect_material_expressions(tex_coord, "", t_diff, "UVs")

        dry_col = mel.create_material_expression(mat, unreal.MaterialExpressionMultiply, -280, -220)
        dry_col.set_editor_property("const_b", 0.56)
        mel.connect_material_expressions(t_diff, "RGB", dry_col, "A")

        wet_col = mel.create_material_expression(mat, unreal.MaterialExpressionMultiply, -280, -100)
        wet_col.set_editor_property("const_b", 0.24)
        mel.connect_material_expressions(t_diff, "RGB", wet_col, "A")

        lerp_col = mel.create_material_expression(mat, unreal.MaterialExpressionLinearInterpolate, -60, -180)
        mel.connect_material_expressions(dry_col, "", lerp_col, "A")
        mel.connect_material_expressions(wet_col, "", lerp_col, "B")
        mel.connect_material_expressions(wet_param, "", lerp_col, "Alpha")
        mel.connect_material_property(lerp_col, "", unreal.MaterialProperty.MP_BASE_COLOR)

    if rough_tex:
        t_rough = mel.create_material_expression(mat, unreal.MaterialExpressionTextureSample, -540, 80)
        t_rough.texture = rough_tex
        mel.connect_material_expressions(tex_coord, "", t_rough, "UVs")

        lerp_rgh = mel.create_material_expression(mat, unreal.MaterialExpressionLinearInterpolate, -60, 80)
        lerp_rgh.set_editor_property("const_b", 0.07)
        mel.connect_material_expressions(t_rough, "R", lerp_rgh, "A")
        mel.connect_material_expressions(wet_param, "", lerp_rgh, "Alpha")
        mel.connect_material_property(lerp_rgh, "", unreal.MaterialProperty.MP_ROUGHNESS)

    lerp_spec = mel.create_material_expression(mat, unreal.MaterialExpressionLinearInterpolate, -60, 210)
    lerp_spec.set_editor_property("const_a", 0.45)
    lerp_spec.set_editor_property("const_b", 0.85)
    mel.connect_material_expressions(wet_param, "", lerp_spec, "Alpha")
    mel.connect_material_property(lerp_spec, "", unreal.MaterialProperty.MP_SPECULAR)

    if norm_tex:
        t_norm = mel.create_material_expression(mat, unreal.MaterialExpressionTextureSample, -540, 340)
        t_norm.texture = norm_tex
        t_norm.sampler_type = unreal.MaterialSamplerType.SAMPLERTYPE_NORMAL
        mel.connect_material_expressions(tex_coord, "", t_norm, "UVs")
        mel.connect_material_property(t_norm, "RGB", unreal.MaterialProperty.MP_NORMAL)

    if pm_tarmac:
        mat.set_editor_property("phys_material", pm_tarmac)

    mel.recompile_material(mat)
    unreal.EditorAssetLibrary.save_asset(full_path)
    unreal.log("[VESPERA][MAT] Retiled Dynamic Wet/Dry 2K Tarmac (680 x 450) for 6km x 4km Top-Speed Runway!")


def main():
    unreal.log("=== PROJECT VESPERA PASS 1: TRANSPARENT COCKPIT GLASS, DASH BACKLIGHT & 6KM TARMAC ===")
    # SK_Porsche_911_GT3RS already re-imported +X forward in previous run; now apply all car shaders & 6km tarmac tiling!
    upgrade_all_car_cockpit_glass_and_shaders()
    retile_tarmac_for_6km_runway()
    unreal.log("=== PASS 1 COMPLETE! ===")


if __name__ == "__main__":
    main()
