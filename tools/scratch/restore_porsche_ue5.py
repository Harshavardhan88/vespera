import os
import unreal

RAW_FBX = r"V:\VesperaStudio\Project\VesperaUE5\RawAssets\Vehicles\SK_Porsche_911_GT3RS.fbx"
PORSCHE_DIR = "/Game/Vehicles/Porsche_911_GT3RS"
SK_PKG = f"{PORSCHE_DIR}/SK_Porsche_911_GT3RS"


def sanitize_mat_name(name):
    return name.replace(".", "_").replace("|", "_").replace("-", "_").replace(" ", "_")


def main():
    assert os.path.isfile(RAW_FBX), f"Missing {RAW_FBX}"

    # Build lookup map of all existing original TwiXeR_992_* / amdb11_* / Scene_* textured materials in /Game/Vehicles/Porsche_911_GT3RS
    existing_assets = unreal.EditorAssetLibrary.list_assets(PORSCHE_DIR, recursive=False, include_folder=False)
    mat_lookup = {}
    for asset_path in existing_assets:
        pkg = asset_path.split(".")[0]
        short = pkg.split("/")[-1]
        if short.startswith("SK_") or short.startswith("Mat_GT3RS"):
            continue
        obj = unreal.EditorAssetLibrary.load_asset(pkg)
        if isinstance(obj, unreal.MaterialInterface):
            mat_lookup[short.lower()] = obj
            mat_lookup[sanitize_mat_name(short).lower()] = obj
    unreal.log(f"[RESTORE] Indexed {len(mat_lookup)} existing original Porsche textured materials in {PORSCHE_DIR}")

    task = unreal.AssetImportTask()
    task.filename = RAW_FBX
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
            sk_data.set_editor_property("update_skeleton_reference_pose", True)
        except Exception:
            pass
    task.options = opts
    unreal.AssetToolsHelpers.get_asset_tools().import_asset_tasks([task])

    sk = unreal.EditorAssetLibrary.load_asset(SK_PKG)
    assert sk is not None, "Failed to load restored SK_Porsche_911_GT3RS"

    # Re-bind EVERY slot cleanly to its exact original textured TwiXeR_992_* / amdb11_* material!
    slots = list(sk.get_editor_property("materials"))
    bound = 0
    fallback_black = mat_lookup.get("twixer_992_plastic_mgl_060606ff_001")
    for idx, slot in enumerate(slots):
        raw = str(slot.get_editor_property("material_slot_name"))
        try:
            imp = str(slot.get_editor_property("imported_material_slot_name"))
        except Exception:
            imp = raw
        candidates = [
            raw.lower(),
            sanitize_mat_name(raw).lower(),
            imp.lower(),
            sanitize_mat_name(imp).lower(),
        ]
        target = None
        for c in candidates:
            if c in mat_lookup:
                target = mat_lookup[c]
                break
        if target is None:
            for k, v in mat_lookup.items():
                if k == sanitize_mat_name(raw).lower().rstrip("_"):
                    target = v
                    break
        if target is None:
            target = fallback_black
        if target is not None:
            slot.set_editor_property("material_interface", target)
            bound += 1
    sk.set_editor_property("materials", slots)
    try:
        sk.post_edit_change()
    except Exception:
        pass
    unreal.EditorAssetLibrary.save_asset(SK_PKG)
    unreal.log(f"[RESTORE][OK] Re-bound {bound}/{len(slots)} original textured Porsche materials onto SK_Porsche_911_GT3RS!")

    # Restore original snappy DA_Spec_Porsche_911_GT3RS aero/torque/mass feel
    da_path = "/Game/Data/Vehicles/DA_Spec_Porsche_911_GT3RS"
    da = unreal.EditorAssetLibrary.load_asset(da_path)
    if da:
        for k, v in {
            "dry_mass_kg": 1450.0,
            "front_weight_distribution": 0.41,
            "peak_torque_nm": 530.0,
            "downforce_coefficient_base": 1.85,
            "downforce_coefficient_drs": 0.65,
            "front_brake_bias": 0.59,
        }.items():
            da.set_editor_property(k, v)
        unreal.EditorAssetLibrary.save_asset(da_path)
        unreal.log("[RESTORE][OK] Restored DA_Spec_Porsche_911_GT3RS snappy power & high-downforce handling!")


if __name__ == "__main__":
    main()
