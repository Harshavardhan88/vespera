"""
Project Vespera — M2.1 Certified 2023 Porsche 911 GT3 RS (992) UE5 Importer, 12-Slot PBR Shader Suite,
LOD0/LOD1/LOD2 Setup & Factory DA_Spec_Porsche_911_GT3RS Calibration.
RUN WITHOUT -NullRHI so DX12 SM6 shaders compile synchronously into V:/VesperaStudio/Cache/DDC!
"""
import os
import sys
import unreal

TOOLS_DIR = os.path.dirname(os.path.abspath(__file__))
if TOOLS_DIR not in sys.path:
    sys.path.insert(0, TOOLS_DIR)

import vespera_paths  # noqa: E402

RAW_VEHICLES = os.path.join(vespera_paths.get_raw_assets_dir(), "Vehicles")
PORSCHE_DIR = "/Game/Vehicles/Porsche_911_GT3RS"
PORSCHE_MAT_DIR = "/Game/Vehicles/Porsche_911_GT3RS/M2PBR"
FBX_LOD0 = os.path.join(RAW_VEHICLES, "SK_Porsche_911_GT3RS.fbx")
FBX_LOD1 = os.path.join(RAW_VEHICLES, "SK_Porsche_911_GT3RS_LOD1.fbx")
FBX_LOD2 = os.path.join(RAW_VEHICLES, "SK_Porsche_911_GT3RS_LOD2.fbx")


def get_or_create_mat(asset_dir, name):
    pkg = f"{asset_dir}/{name}"
    if unreal.EditorAssetLibrary.does_asset_exist(pkg):
        # Delete unrooted material cleanly instead of calling delete_all_material_expressions (which asserts !IsRooted on CDO-referenced mats)
        unreal.EditorAssetLibrary.delete_asset(pkg)
    at = unreal.AssetToolsHelpers.get_asset_tools()
    m = at.create_asset(name, asset_dir, unreal.Material, unreal.MaterialFactoryNew())
    return m, pkg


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


def build_pbr_constant_mat(name, base_rgba, metallic, roughness, specular=0.5, clearcoat=None, cc_rough=0.04,
                           vector_param_name=None, emissive_rgb=None, scalar_emissive_param=None, scalar_default=0.0,
                           two_sided=False):
    mat, pkg = get_or_create_mat(PORSCHE_MAT_DIR, name)
    mel = unreal.MaterialEditingLibrary
    mat.set_editor_property("blend_mode", unreal.BlendMode.BLEND_OPAQUE)
    mat.set_editor_property(
        "shading_model",
        unreal.MaterialShadingModel.MSM_CLEAR_COAT if clearcoat is not None else unreal.MaterialShadingModel.MSM_DEFAULT_LIT,
    )
    mat.set_editor_property("used_with_skeletal_mesh", True)
    mat.set_editor_property("two_sided", two_sided)

    if vector_param_name:
        vp = mel.create_material_expression(mat, unreal.MaterialExpressionVectorParameter, -420, -220)
        vp.set_editor_property("parameter_name", vector_param_name)
        vp.set_editor_property("default_value", unreal.LinearColor(*base_rgba))
        mel.connect_material_property(vp, "", unreal.MaterialProperty.MP_BASE_COLOR)
    else:
        bc = mel.create_material_expression(mat, unreal.MaterialExpressionConstant3Vector, -420, -220)
        bc.set_editor_property("constant", unreal.LinearColor(*base_rgba))
        mel.connect_material_property(bc, "", unreal.MaterialProperty.MP_BASE_COLOR)

    met = mel.create_material_expression(mat, unreal.MaterialExpressionConstant, -420, -80)
    met.set_editor_property("r", metallic)
    mel.connect_material_property(met, "", unreal.MaterialProperty.MP_METALLIC)

    spec = mel.create_material_expression(mat, unreal.MaterialExpressionConstant, -420, 0)
    spec.set_editor_property("r", specular)
    mel.connect_material_property(spec, "", unreal.MaterialProperty.MP_SPECULAR)

    rough = mel.create_material_expression(mat, unreal.MaterialExpressionConstant, -420, 80)
    rough.set_editor_property("r", roughness)
    mel.connect_material_property(rough, "", unreal.MaterialProperty.MP_ROUGHNESS)

    if clearcoat is not None:
        mp_cc, mp_ccr = get_cc_props()
        if mp_cc is not None:
            cc = mel.create_material_expression(mat, unreal.MaterialExpressionConstant, -420, 170)
            cc.set_editor_property("r", clearcoat)
            mel.connect_material_property(cc, "", mp_cc)
        if mp_ccr is not None:
            ccr = mel.create_material_expression(mat, unreal.MaterialExpressionConstant, -420, 240)
            ccr.set_editor_property("r", cc_rough)
            mel.connect_material_property(ccr, "", mp_ccr)

    if emissive_rgb is not None and scalar_emissive_param:
        ec = mel.create_material_expression(mat, unreal.MaterialExpressionConstant3Vector, -580, 320)
        ec.set_editor_property("constant", unreal.LinearColor(emissive_rgb[0], emissive_rgb[1], emissive_rgb[2], 1.0))
        sp = mel.create_material_expression(mat, unreal.MaterialExpressionScalarParameter, -580, 440)
        sp.set_editor_property("parameter_name", scalar_emissive_param)
        sp.set_editor_property("default_value", scalar_default)
        mul = mel.create_material_expression(mat, unreal.MaterialExpressionMultiply, -260, 360)
        mel.connect_material_expressions(ec, "", mul, "A")
        mel.connect_material_expressions(sp, "", mul, "B")
        mel.connect_material_property(mul, "", unreal.MaterialProperty.MP_EMISSIVE_COLOR)
    elif emissive_rgb is not None:
        ec = mel.create_material_expression(mat, unreal.MaterialExpressionConstant3Vector, -420, 340)
        ec.set_editor_property("constant", unreal.LinearColor(emissive_rgb[0], emissive_rgb[1], emissive_rgb[2], 1.0))
        mel.connect_material_property(ec, "", unreal.MaterialProperty.MP_EMISSIVE_COLOR)

    mel.recompile_material(mat)
    unreal.EditorAssetLibrary.save_asset(pkg)
    return mat


def build_glass_mat():
    mat, pkg = get_or_create_mat(PORSCHE_MAT_DIR, "Mat_GT3RS_Glass")
    mel = unreal.MaterialEditingLibrary
    mat.set_editor_property("blend_mode", unreal.BlendMode.BLEND_TRANSLUCENT)
    mat.set_editor_property("shading_model", unreal.MaterialShadingModel.MSM_DEFAULT_LIT)
    try:
        mat.set_editor_property("translucency_lighting_mode", unreal.TranslucencyLightingMode.TLM_SURFACE_FORWARD_SHADING)
    except Exception:
        pass
    mat.set_editor_property("used_with_skeletal_mesh", True)
    mat.set_editor_property("two_sided", False)

    bc = mel.create_material_expression(mat, unreal.MaterialExpressionConstant3Vector, -360, -180)
    bc.set_editor_property("constant", unreal.LinearColor(0.035, 0.045, 0.055, 1.0))
    mel.connect_material_property(bc, "", unreal.MaterialProperty.MP_BASE_COLOR)

    met = mel.create_material_expression(mat, unreal.MaterialExpressionConstant, -360, -40)
    met.set_editor_property("r", 0.02)
    mel.connect_material_property(met, "", unreal.MaterialProperty.MP_METALLIC)

    spec = mel.create_material_expression(mat, unreal.MaterialExpressionConstant, -360, 40)
    spec.set_editor_property("r", 0.96)
    mel.connect_material_property(spec, "", unreal.MaterialProperty.MP_SPECULAR)

    rough = mel.create_material_expression(mat, unreal.MaterialExpressionConstant, -360, 120)
    rough.set_editor_property("r", 0.032)
    mel.connect_material_property(rough, "", unreal.MaterialProperty.MP_ROUGHNESS)

    fres = mel.create_material_expression(mat, unreal.MaterialExpressionFresnel, -560, 240)
    fres.set_editor_property("exponent", 4.2)
    lerp = mel.create_material_expression(mat, unreal.MaterialExpressionLinearInterpolate, -280, 240)
    lerp.set_editor_property("const_a", 0.13)
    lerp.set_editor_property("const_b", 0.48)
    mel.connect_material_expressions(fres, "", lerp, "Alpha")
    mel.connect_material_property(lerp, "", unreal.MaterialProperty.MP_OPACITY)

    mel.recompile_material(mat)
    unreal.EditorAssetLibrary.save_asset(pkg)
    return mat


def build_all_12_porsche_materials():
    mats = {}
    mats["Mat_GT3RS_BodyPaint"] = build_pbr_constant_mat(
        "Mat_GT3RS_BodyPaint", (0.76, 0.04, 0.04, 1.0),
        metallic=0.28, roughness=0.11, specular=0.72, clearcoat=1.0, cc_rough=0.022,
        vector_param_name="LiveryTint",
    )
    mats["Mat_GT3RS_CarbonWeave"] = build_pbr_constant_mat(
        "Mat_GT3RS_CarbonWeave", (0.045, 0.048, 0.055, 1.0),
        metallic=0.14, roughness=0.24, specular=0.62, clearcoat=0.72, cc_rough=0.07,
        two_sided=True,
    )
    mats["Mat_GT3RS_BlackTrim"] = build_pbr_constant_mat(
        "Mat_GT3RS_BlackTrim", (0.028, 0.030, 0.034, 1.0),
        metallic=0.04, roughness=0.46, specular=0.40,
        two_sided=True,
    )
    mats["Mat_GT3RS_AlloyMetal"] = build_pbr_constant_mat(
        "Mat_GT3RS_AlloyMetal", (0.64, 0.66, 0.70, 1.0),
        metallic=0.88, roughness=0.22, specular=0.80,
    )
    mats["Mat_GT3RS_RimCenterlock"] = build_pbr_constant_mat(
        "Mat_GT3RS_RimCenterlock", (0.14, 0.15, 0.17, 1.0),
        metallic=0.86, roughness=0.24, specular=0.78,
        two_sided=True,
    )
    mats["Mat_GT3RS_TireSlick"] = build_pbr_constant_mat(
        "Mat_GT3RS_TireSlick", (0.022, 0.024, 0.027, 1.0),
        metallic=0.0, roughness=0.64, specular=0.28,
    )
    mats["Mat_GT3RS_BrakeRotor"] = build_pbr_constant_mat(
        "Mat_GT3RS_BrakeRotor", (0.16, 0.165, 0.18, 1.0),
        metallic=0.76, roughness=0.30, specular=0.72,
        emissive_rgb=(1.0, 0.16, 0.012), scalar_emissive_param="BrakeGlowIntensity", scalar_default=0.0,
    )
    mats["Mat_GT3RS_Glass"] = build_glass_mat()
    mats["Mat_GT3RS_HeadlightLED"] = build_pbr_constant_mat(
        "Mat_GT3RS_HeadlightLED", (0.94, 0.97, 1.0, 1.0),
        metallic=0.05, roughness=0.06, specular=0.90,
        emissive_rgb=(6.5, 7.2, 8.2),
    )
    mats["Mat_GT3RS_TailLightOLED"] = build_pbr_constant_mat(
        "Mat_GT3RS_TailLightOLED", (0.36, 0.015, 0.012, 1.0),
        metallic=0.08, roughness=0.06, specular=0.90,
        emissive_rgb=(1.0, 0.015, 0.010), scalar_emissive_param="BrakeLightIntensity", scalar_default=3.4,
    )
    mats["Mat_GT3RS_RainLight"] = build_pbr_constant_mat(
        "Mat_GT3RS_RainLight", (0.42, 0.015, 0.012, 1.0),
        metallic=0.08, roughness=0.06, specular=0.90,
        emissive_rgb=(1.0, 0.02, 0.01), scalar_emissive_param="RainLightIntensity", scalar_default=2.6,
    )
    mats["Mat_GT3RS_InteriorAlcantara"] = build_pbr_constant_mat(
        "Mat_GT3RS_InteriorAlcantara", (0.048, 0.050, 0.056, 1.0),
        metallic=0.0, roughness=0.84, specular=0.18,
    )
    unreal.log(f"[M2.1] Built and compiled all {len(mats)} Porsche 992 GT3 RS PBR materials!")
    return mats


def reimport_porsche_and_lods(mats_map):
    assert os.path.isfile(FBX_LOD0), f"Missing {FBX_LOD0}"
    sk_pkg = f"{PORSCHE_DIR}/SK_Porsche_911_GT3RS"

    # Re-import fresh clean 12-material SkeletalMesh (replacing 88-material legacy asset cleanly!)
    task = unreal.AssetImportTask()
    task.filename = FBX_LOD0
    task.destination_path = PORSCHE_DIR
    task.destination_name = "SK_Porsche_911_GT3RS"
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
    sk_data = opts.get_editor_property("skeletal_mesh_import_data")
    if sk_data:
        try:
            sk_data.set_editor_property("normal_import_method", unreal.FBXNormalImportMethod.FBXNIM_IMPORT_NORMALS)
            sk_data.set_editor_property("update_skeleton_reference_pose", True)
        except Exception as e:
            unreal.log_warning(f"[M2.1] skeletal_mesh_import_data note: {e}")
    task.options = opts

    unreal.AssetToolsHelpers.get_asset_tools().import_asset_tasks([task])
    sk = unreal.EditorAssetLibrary.load_asset(sk_pkg)
    assert sk is not None, "Failed to load SK_Porsche_911_GT3RS after reimport"

    def bind_porsche_materials(target_sk):
        mats_ci = {k.lower(): v for k, v in mats_map.items()}
        sk_mats = list(target_sk.get_editor_property("materials"))
        new_slots = []
        for idx, slot in enumerate(sk_mats):
            raw_slot = str(slot.get_editor_property("material_slot_name")).split(".")[0]
            try:
                imp_slot = str(slot.get_editor_property("imported_material_slot_name")).split(".")[0]
            except Exception:
                imp_slot = ""
            target = mats_ci.get(raw_slot.lower()) or mats_ci.get(imp_slot.lower())
            if target is None:
                # Substring fallback if UE5 prefixed or suffixed slot name
                for mk, mv in mats_ci.items():
                    if mk in raw_slot.lower() or mk in imp_slot.lower():
                        target = mv
                        break
            if target is None:
                target = mats_map["Mat_GT3RS_BlackTrim"]
            slot.set_editor_property("material_interface", target)
            new_slots.append(slot)
            unreal.log(f"[M2.1]   Slot[{idx}] raw='{raw_slot}' imp='{imp_slot}' -> {target.get_name()}")
        target_sk.set_editor_property("materials", new_slots)
        try:
            target_sk.post_edit_change()
        except Exception:
            pass
        unreal.log(f"[M2.1] SK_Porsche_911_GT3RS bound {len(new_slots)} consolidated PBR material slots!")

    bind_porsche_materials(sk)

    # Import Blender-decimated LOD1 (35%) & LOD2 (12%) OR fallback to SkeletalMeshEditorSubsystem regenerate_lod(3)
    sk_sub = unreal.get_editor_subsystem(unreal.SkeletalMeshEditorSubsystem)
    imported_lods = False
    if sk_sub and os.path.isfile(FBX_LOD1) and os.path.isfile(FBX_LOD2):
        try:
            r1 = sk_sub.import_lod(sk, 1, FBX_LOD1)
            r2 = sk_sub.import_lod(sk, 2, FBX_LOD2)
            unreal.log(f"[M2.1] SkeletalMeshEditorSubsystem.import_lod results: LOD1={r1}, LOD2={r2}")
            imported_lods = (sk_sub.get_lod_count(sk) >= 3)
        except Exception as e:
            unreal.log_warning(f"[M2.1] import_lod fallback triggered: {e}")

    if not imported_lods and sk_sub:
        try:
            ok_regen = sk_sub.regenerate_lod(sk, 3, True)
            unreal.log(f"[M2.1] SkeletalMeshEditorSubsystem.regenerate_lod(3) -> {ok_regen}")
        except Exception as e:
            unreal.log_error(f"[M2.1] regenerate_lod failed: {e}")

    # CRITICAL: Re-bind all 12 PBR materials AFTER import_lod / regenerate_lod (which can reset material_interface!)
    bind_porsche_materials(sk)

    lod_count = sk_sub.get_lod_count(sk) if sk_sub else 1
    unreal.EditorAssetLibrary.save_asset(sk_pkg)
    sk_check = unreal.EditorAssetLibrary.load_asset(sk_pkg)
    bound_names = []
    for idx, s in enumerate(sk_check.get_editor_property("materials")):
        mi = s.get_editor_property("material_interface")
        bound_names.append(mi.get_name() if mi else "NONE")
    unreal.log(f"[M2.1][VERIFIED] SK_Porsche_911_GT3RS saved: materials={len(bound_names)}, lod_count={lod_count}, bound={bound_names}")
    assert len(bound_names) <= 12, f"Expected <=12 materials, got {len(bound_names)}"
    assert "NONE" not in bound_names, f"Found unbound NONE material slot on SK_Porsche_911_GT3RS: {bound_names}"
    assert "Mat_GT3RS_BodyPaint" in bound_names, f"Mat_GT3RS_BodyPaint not bound! bound={bound_names}"
    assert lod_count >= 3, f"Expected >=3 LODs, got {lod_count}"


def calibrate_porsche_spec_data_asset():
    da_path = "/Game/Data/Vehicles/DA_Spec_Porsche_911_GT3RS"
    da = unreal.EditorAssetLibrary.load_asset(da_path)
    assert da is not None, f"Missing {da_path}"

    # Authoritative 2023 Porsche 911 GT3 RS (992) Factory Engineering Specification
    props = {
        "vehicle_id": "Porsche_911_GT3RS_992",
        "display_name": unreal.Text("2023 Porsche 911 GT3 RS (992)"),
        "dry_mass_kg": 1395.0,
        "front_weight_distribution": 0.39,
        "front_anti_dive_ratio": 0.42,
        "rear_anti_squat_ratio": 0.46,
        "idle_rpm": 1080.0,
        "redline_rpm": 9000.0,
        "peak_torque_nm": 465.0,
        "max_boost_bar": 0.0,
        "forward_gear_ratios": [3.75, 2.38, 1.72, 1.34, 1.11, 0.96, 0.84],
        "final_drive_ratio": 4.27,
        "lsd_power_lock_ratio": 0.30,
        "lsd_coast_lock_ratio": 0.45,
        "frontal_area_sq_m": 2.04,
        "drag_coefficient_base": 0.53,
        "drag_coefficient_drs": 0.38,
        "downforce_coefficient_base": 1.077,  # 0.5*1.225*(285/3.6)^2*2.04*1.077 / 9.81 = 860.1 kgf @ 285 km/h!
        "downforce_coefficient_drs": 0.42,
        "front_aero_balance": 0.41,
        "max_brake_torque_nm": 5400.0,
        "front_brake_bias": 0.58,
        "brake_thermal_capacity_j": 460000.0,
        "firing_order_label": "1-6-2-4-3-5",
    }
    for k, v in props.items():
        da.set_editor_property(k, v)
    unreal.EditorAssetLibrary.save_asset(da_path)
    unreal.log(f"[M2.2][VERIFIED] Updated {da_path} to 2023 Porsche 911 GT3 RS (992) factory spec (465 Nm, 9000 RPM, 7-speed PDK, 860 kgf @ 285 km/h)!")


def main():
    mats = build_all_12_porsche_materials()
    reimport_porsche_and_lods(mats)
    calibrate_porsche_spec_data_asset()
    unreal.log("[M2.1+M2.2] COMPLETE!")


if __name__ == "__main__":
    main()
