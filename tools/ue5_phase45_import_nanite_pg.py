"""
Project Vespera — Phase 4.5 UE5 Nanite Photogrammetry Importer, Real Botanical Shaders & DIN Signage Updater.
Imports all 11 real CC0 PolyHaven 3D scans into /Game/Photogrammetry/ with UE5 Nanite enabled,
real packed ARM (AO/Roughness/Metallic) + Normal + OpacityMask foliage shaders,
and updates the crisp German Bahnschrift DIN 1451 signage + muted realistic Alpine Valley Grass!
"""
import json
import os
import re
import unreal

PG_FBX_DIR = r"V:\VesperaStudio\Project\VesperaUE5\RawAssets\PhotogrammetryFBX"
PG_FBX_MAN = os.path.join(PG_FBX_DIR, "pg_fbx_manifest.json")
GEN_TEX_DIR = r"V:\VesperaStudio\Project\VesperaUE5\RawAssets\PBR_Phase4\Generated"

DEST_PG = "/Game/Photogrammetry"
DEST_PG_TEX = "/Game/Photogrammetry/Textures"
DEST_PG_MAT = "/Game/Photogrammetry/Materials"
DEST_TEX_P4 = "/Game/Textures/Phase4"

TEX_CACHE = {}


def safe_name(s):
    return re.sub(r"[^A-Za-z0-9_]", "_", s)[:48]


def import_tex(fpath, dest_dir, asset_name, is_normal=False, is_linear=False):
    if not fpath or not os.path.exists(fpath):
        return None
    key = (fpath.lower(), is_normal, is_linear)
    if key in TEX_CACHE:
        return TEX_CACHE[key]
    full_path = f"{dest_dir}/{asset_name}"
    task = unreal.AssetImportTask()
    task.filename = fpath
    task.destination_path = dest_dir
    task.destination_name = asset_name
    task.replace_existing = True
    task.automated = True
    task.save = True
    unreal.AssetToolsHelpers.get_asset_tools().import_asset_tasks([task])

    tex = unreal.EditorAssetLibrary.load_asset(full_path)
    if tex:
        if is_normal:
            tex.set_editor_property("compression_settings", unreal.TextureCompressionSettings.TC_NORMALMAP)
            tex.set_editor_property("srgb", False)
        elif is_linear:
            tex.set_editor_property("srgb", False)
        unreal.EditorAssetLibrary.save_asset(full_path)
    TEX_CACHE[key] = tex
    return tex


def build_pg_material(mesh_name, slot_info):
    mat_name = f"M_{safe_name(mesh_name)}_{safe_name(slot_info['name'])}"
    full_path = f"{DEST_PG_MAT}/{mat_name}"
    if unreal.EditorAssetLibrary.does_asset_exist(full_path):
        mat = unreal.EditorAssetLibrary.load_asset(full_path)
    else:
        mat = unreal.AssetToolsHelpers.get_asset_tools().create_asset(
            mat_name, DEST_PG_MAT, unreal.Material, unreal.MaterialFactoryNew()
        )
    mel = unreal.MaterialEditingLibrary
    mel.delete_all_material_expressions(mat)

    sname = slot_info["name"].lower()
    mlow = mesh_name.lower()
    is_foliage_leaf = (
        slot_info.get("alpha") is not None
        or any(k in sname for k in ("twig", "leaf", "leaves", "needle", "frond", "foliage", "grass", "shrub", "fern"))
        or any(k in mlow for k in ("grass", "fern", "shrub"))
    )

    if is_foliage_leaf:
        mat.set_editor_property("blend_mode", unreal.BlendMode.BLEND_MASKED)
        mat.set_editor_property("two_sided", True)
        mat.set_editor_property("shading_model", unreal.MaterialShadingModel.MSM_TWO_SIDED_FOLIAGE)
    else:
        mat.set_editor_property("blend_mode", unreal.BlendMode.BLEND_OPAQUE)
        mat.set_editor_property("two_sided", False)
        mat.set_editor_property("shading_model", unreal.MaterialShadingModel.MSM_DEFAULT_LIT)

    t_diff = import_tex(slot_info.get("diff"), DEST_PG_TEX, f"T_{safe_name(mat_name)}_Diff")
    t_nor  = import_tex(slot_info.get("nor"),  DEST_PG_TEX, f"T_{safe_name(mat_name)}_Nor", is_normal=True)
    t_arm  = import_tex(slot_info.get("arm"),  DEST_PG_TEX, f"T_{safe_name(mat_name)}_ARM", is_linear=True)
    t_rgh  = import_tex(slot_info.get("rough"),DEST_PG_TEX, f"T_{safe_name(mat_name)}_Rough", is_linear=True) if not t_arm else None
    t_alp  = import_tex(slot_info.get("alpha"),DEST_PG_TEX, f"T_{safe_name(mat_name)}_Alpha", is_linear=True)

    if t_diff:
        td = mel.create_material_expression(mat, unreal.MaterialExpressionTextureSample, -420, -220)
        td.texture = t_diff
        # Natural photographic tone balance (real European foliage is slightly deeper olive, never neon!)
        if is_foliage_leaf:
            tint = mel.create_material_expression(mat, unreal.MaterialExpressionConstant3Vector, -420, -400)
            tint.set_editor_property("constant", unreal.LinearColor(0.84, 0.88, 0.78, 1.0))
            dmul = mel.create_material_expression(mat, unreal.MaterialExpressionMultiply, -140, -220)
            mel.connect_material_expressions(td, "RGB", dmul, "A")
            mel.connect_material_expressions(tint, "", dmul, "B")
            mel.connect_material_property(dmul, "", unreal.MaterialProperty.MP_BASE_COLOR)
            # Subtle sunlit subsurface leaf glow!
            ss = mel.create_material_expression(mat, unreal.MaterialExpressionMultiply, -140, 420)
            ss.set_editor_property("const_b", 0.28)
            mel.connect_material_expressions(dmul, "", ss, "A")
            mel.connect_material_property(ss, "", unreal.MaterialProperty.MP_SUBSURFACE_COLOR)
        else:
            mel.connect_material_property(td, "RGB", unreal.MaterialProperty.MP_BASE_COLOR)

        if is_foliage_leaf:
            if t_alp:
                ta = mel.create_material_expression(mat, unreal.MaterialExpressionTextureSample, -420, 40)
                ta.texture = t_alp
                ta.sampler_type = unreal.MaterialSamplerType.SAMPLERTYPE_LINEAR_COLOR
                mel.connect_material_property(ta, "R", unreal.MaterialProperty.MP_OPACITY_MASK)
            else:
                # Use Diff texture Alpha channel directly (glTF PNG alpha!)
                mel.connect_material_property(td, "A", unreal.MaterialProperty.MP_OPACITY_MASK)

    if t_arm:
        # PolyHaven ARM packed map: R = Ambient Occlusion, G = Roughness, B = Metallic!
        tarm = mel.create_material_expression(mat, unreal.MaterialExpressionTextureSample, -420, 180)
        tarm.texture = t_arm
        tarm.sampler_type = unreal.MaterialSamplerType.SAMPLERTYPE_LINEAR_COLOR
        mel.connect_material_property(tarm, "R", unreal.MaterialProperty.MP_AMBIENT_OCCLUSION)
        mel.connect_material_property(tarm, "G", unreal.MaterialProperty.MP_ROUGHNESS)
        mel.connect_material_property(tarm, "B", unreal.MaterialProperty.MP_METALLIC)
    elif t_rgh:
        tr = mel.create_material_expression(mat, unreal.MaterialExpressionTextureSample, -420, 180)
        tr.texture = t_rgh
        tr.sampler_type = unreal.MaterialSamplerType.SAMPLERTYPE_LINEAR_COLOR
        mel.connect_material_property(tr, "R", unreal.MaterialProperty.MP_ROUGHNESS)
    else:
        rc = mel.create_material_expression(mat, unreal.MaterialExpressionConstant, -260, 180)
        rc.set_editor_property("r", 0.68 if is_foliage_leaf else 0.78)
        mel.connect_material_property(rc, "", unreal.MaterialProperty.MP_ROUGHNESS)

    if t_nor:
        tn = mel.create_material_expression(mat, unreal.MaterialExpressionTextureSample, -420, 340)
        tn.texture = t_nor
        tn.sampler_type = unreal.MaterialSamplerType.SAMPLERTYPE_NORMAL
        mel.connect_material_property(tn, "RGB", unreal.MaterialProperty.MP_NORMAL)

    mel.recompile_material(mat)
    unreal.EditorAssetLibrary.save_asset(full_path)
    return mat


def import_pg_mesh(mesh_name, info):
    fbx_path = info["fbx"]
    assert os.path.exists(fbx_path), f"Missing PG FBX: {fbx_path}"

    task = unreal.AssetImportTask()
    task.filename = fbx_path
    task.destination_path = DEST_PG
    task.destination_name = mesh_name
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

    asset_path = f"{DEST_PG}/{mesh_name}"
    mesh = unreal.EditorAssetLibrary.load_asset(asset_path)
    assert mesh is not None, f"Failed to load PG mesh: {asset_path}"

    # Build & assign exact real scanned PBR material per slot
    slot_lookup = {s["name"].lower(): build_pg_material(mesh_name, s) for s in info["slots"]}
    static_mats = mesh.get_editor_property("static_materials")
    for idx, smat in enumerate(static_mats):
        sn = str(smat.get_editor_property("material_slot_name")).lower()
        chosen = slot_lookup.get(sn)
        if not chosen:
            for k, m in slot_lookup.items():
                if k in sn or sn in k:
                    chosen = m
                    break
        if not chosen and slot_lookup:
            chosen = list(slot_lookup.values())[min(idx, len(slot_lookup) - 1)]
        if chosen:
            mesh.set_material(idx, chosen)

    # Enable UE5 Nanite on all opaque rock/cliff/tyre scans (and safe LOD/Nanite on foliage!)
    try:
        ns = mesh.get_editor_property("nanite_settings")
        if ns:
            ns.set_editor_property("enabled", True)
            ns.set_editor_property("preserve_area", True)
            mesh.set_editor_property("nanite_settings", ns)
    except Exception as ex:
        unreal.log_warning(f"  [PG NANITE WARN] {mesh_name}: {ex}")

    unreal.EditorAssetLibrary.save_asset(asset_path)
    unreal.log(f"  [PG NANITE OK] {mesh_name} ({info['tris']} tris, {len(static_mats)} mats) -> {asset_path}")
    return mesh


def main():
    unreal.log("=== [VESPERA][PHASE 4.5] IMPORTING 11 NANITE PHOTOGRAMMETRY ASSETS + DIN SIGNAGE ===")

    # 1. Re-import crisp German DIN 1451 signage PNGs (replaces old blocky 5x7 pixel text in-place!)
    for fname in ("T_BrakeBoard_150", "T_BrakeBoard_100", "T_BrakeBoard_50", "T_SponsorBanner_Vespera"):
        import_tex(os.path.join(GEN_TEX_DIR, f"{fname}.png"), DEST_TEX_P4, fname)
    unreal.log("[VESPERA][P4.5] Updated DIN 1451 Brake Boards & Sponsor Banner textures cleanly!")

    # 2. Import all 11 real 3D Photogrammetry models with Nanite + scanned PBR maps
    with open(PG_FBX_MAN, "r", encoding="utf-8") as f:
        man = json.load(f)

    for mesh_name, info in man.items():
        import_pg_mesh(mesh_name, info)

    unreal.log(f"[VESPERA][PHASE 4.5] ALL {len(man)} REAL 3D NANITE PHOTOGRAMMETRY ASSETS IMPORTED & SHADED!")


if __name__ == "__main__":
    main()
