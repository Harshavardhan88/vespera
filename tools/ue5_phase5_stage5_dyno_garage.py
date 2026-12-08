"""
Project Vespera — Phase 5 Stage 5: Import Factory Setup Pad, Laser Alignment Rig & Axle-Hub Dyno
into /Game/TrackGP/Meshes and place them cleanly inside Pit Bay 0 of L_VesperaGP_Circuit!
RUN WITHOUT -NullRHI so DX12 SM6 shaders compile synchronously into DDC!
"""
import os
import unreal

RAW_TRACK = r"V:\VesperaStudio\Project\VesperaUE5\RawAssets\Track"
DEST_MESH = "/Game/TrackGP/Meshes"
DEST_MAT = "/Game/Materials/TrackGP"
LEVEL_PATH = "/Game/Maps/L_VesperaGP_Circuit"

# Pit Bay 0 Center (X=-78.0m, Y=+31.4m, Z=+0.38m, Yaw=0 deg parallel to wide 22m Pit Bay interior — 100% wall-free!)
GARAGE_LOC = unreal.Vector(-7800.0, 3140.0, 38.0)
GARAGE_ROT = unreal.Rotator(0.0, 0.0, 0.0)  # UE Python Rotator(roll, pitch, yaw)


def get_or_create_mat(mat_name):
    pkg = f"{DEST_MAT}/{mat_name}"
    if unreal.EditorAssetLibrary.does_asset_exist(pkg):
        m = unreal.EditorAssetLibrary.load_asset(pkg)
        if isinstance(m, unreal.Material):
            return m, pkg
    at = unreal.AssetToolsHelpers.get_asset_tools()
    return at.create_asset(mat_name, DEST_MAT, unreal.Material, unreal.MaterialFactoryNew()), pkg


def make_pbr_mat(name, rgb, rough=0.35, metal=0.0, emissive_rgb=None):
    mat, pkg = get_or_create_mat(name)
    mel = unreal.MaterialEditingLibrary
    mel.delete_all_material_expressions(mat)
    mat.set_editor_property("blend_mode", unreal.BlendMode.BLEND_OPAQUE)
    mat.set_editor_property("shading_model", unreal.MaterialShadingModel.MSM_DEFAULT_LIT)

    bc = mel.create_material_expression(mat, unreal.MaterialExpressionConstant3Vector, -360, -160)
    bc.set_editor_property("constant", unreal.LinearColor(rgb[0], rgb[1], rgb[2], 1.0))
    mel.connect_material_property(bc, "", unreal.MaterialProperty.MP_BASE_COLOR)

    m = mel.create_material_expression(mat, unreal.MaterialExpressionConstant, -360, 0)
    m.set_editor_property("r", metal)
    mel.connect_material_property(m, "", unreal.MaterialProperty.MP_METALLIC)

    r = mel.create_material_expression(mat, unreal.MaterialExpressionConstant, -360, 80)
    r.set_editor_property("r", rough)
    mel.connect_material_property(r, "", unreal.MaterialProperty.MP_ROUGHNESS)

    if emissive_rgb:
        em = mel.create_material_expression(mat, unreal.MaterialExpressionConstant3Vector, -360, 200)
        em.set_editor_property("constant", unreal.LinearColor(emissive_rgb[0], emissive_rgb[1], emissive_rgb[2], 1.0))
        mel.connect_material_property(em, "", unreal.MaterialProperty.MP_EMISSIVE_COLOR)

    mel.recompile_material(mat)
    unreal.EditorAssetLibrary.save_asset(pkg)
    return mat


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
    unreal.log(f"[STAGE5 IMPORT] {asset_name} -> {sm}")
    return sm


def main():
    unreal.log("=== PHASE 5 STAGE 5: FACTORY SETUP PAD, OPTICAL LASER RIG & AXLE-HUB DYNAMOMETER ===")

    m_epoxy  = make_pbr_mat("M_Dyno_EpoxyFloor",  (0.045, 0.050, 0.058), rough=0.26, metal=0.06)
    m_billet = make_pbr_mat("M_Dyno_BilletAlum",  (0.62, 0.65, 0.70), rough=0.22, metal=0.92)
    m_red    = make_pbr_mat("M_Dyno_SafetyRed",   (0.58, 0.025, 0.032), rough=0.24, metal=0.30)
    m_carbon = make_pbr_mat("M_Dyno_DarkCarbon",  (0.028, 0.032, 0.038), rough=0.32, metal=0.22)
    m_screen = make_pbr_mat("M_Dyno_ScreenGlow",  (0.04, 0.12, 0.20), rough=0.10, metal=0.05, emissive_rgb=(0.45, 1.8, 3.2))
    m_laser  = make_pbr_mat("M_Dyno_LaserBeam",   (1.0, 0.015, 0.015),  rough=0.05, metal=0.0,  emissive_rgb=(22.0, 0.25, 0.15))

    sm_pad   = import_sm("SM_Vespera_SetupScalePad.fbx")
    sm_laser = import_sm("SM_Vespera_LaserAlignment.fbx")
    sm_dyno  = import_sm("SM_Vespera_AxleDynoPods.fbx")

    level_sub = unreal.get_editor_subsystem(unreal.LevelEditorSubsystem)
    actor_sub = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
    level_sub.load_level(LEVEL_PATH)

    def place_garage_prop(label, mesh, mats, tag, start_hidden=False, with_collision=False):
        for a in actor_sub.get_all_level_actors():
            if a.get_actor_label() == label:
                actor_sub.destroy_actor(a)
        act = actor_sub.spawn_actor_from_class(unreal.StaticMeshActor, GARAGE_LOC, GARAGE_ROT)
        act.set_actor_label(label)
        act.tags = [tag]
        smc = act.get_component_by_class(unreal.StaticMeshComponent)
        smc.set_static_mesh(mesh)
        if with_collision:
            smc.set_collision_enabled(unreal.CollisionEnabled.QUERY_AND_PHYSICS)
            smc.set_collision_profile_name("BlockAll")
        else:
            smc.set_collision_enabled(unreal.CollisionEnabled.NO_COLLISION)
        smc.set_editor_property("cast_shadow", label != "Vespera_FactoryLaserRig")
        for idx, m in enumerate(mats):
            if m:
                smc.set_material(idx, m)
        if start_hidden:
            act.set_actor_hidden_in_game(True)
        unreal.log(f"[STAGE5 LEVEL] Placed {label} at Pit Bay 0 Z=38cm (hidden={start_hidden}, coll={with_collision})")

    if sm_pad:
        # Use complex-as-simple collision on the sealed factory floor slab so the BMW rests cleanly on top of the billet scales!
        body_setup = sm_pad.get_editor_property("body_setup")
        if body_setup:
            body_setup.set_editor_property("collision_trace_flag", unreal.CollisionTraceFlag.CTF_USE_COMPLEX_AS_SIMPLE)
            unreal.EditorAssetLibrary.save_asset(f"{DEST_MESH}/SM_Vespera_SetupScalePad")
        place_garage_prop("Vespera_FactorySetupPad", sm_pad, [m_epoxy, m_billet, m_red, m_carbon, m_screen], "Vespera_FactoryPad", False, with_collision=True)
    if sm_laser:
        place_garage_prop("Vespera_FactoryLaserRig", sm_laser, [m_billet, m_carbon, m_laser], "Vespera_LaserRig", True, with_collision=False)
    if sm_dyno:
        place_garage_prop("Vespera_FactoryAxleDyno", sm_dyno, [m_red, m_billet, m_carbon, m_screen], "Vespera_AxleDyno", True, with_collision=False)

    # Studio balanced overhead Factory Bay Key & Rim Lights inside Pit Bay 0 (rich moody workshop contrast, zero blowout!)
    for lname, offset, intensity, col in [
        ("FactoryBay_StudioKey", unreal.Vector(-7800.0, 3120.0, 420.0), 150.0, unreal.Color(246, 250, 255, 255)),
        ("FactoryBay_StudioRim", unreal.Vector(-7800.0, 3380.0, 360.0), 95.0, unreal.Color(255, 224, 185, 255)),
        ("FactoryBay_FrontFill", unreal.Vector(-7480.0, 2860.0, 260.0), 80.0, unreal.Color(240, 246, 255, 255)),
    ]:
        for a in actor_sub.get_all_level_actors():
            if a.get_actor_label() == lname:
                actor_sub.destroy_actor(a)
        pl = actor_sub.spawn_actor_from_class(unreal.PointLight, offset, unreal.Rotator(0, 0, 0))
        pl.set_actor_label(lname)
        plc = pl.get_component_by_class(unreal.PointLightComponent)
        plc.set_editor_property("mobility", unreal.ComponentMobility.MOVABLE)
        plc.set_editor_property("intensity", intensity)
        plc.set_editor_property("attenuation_radius", 1200.0)
        plc.set_editor_property("light_color", col)
        plc.set_editor_property("cast_shadows", False)

    level_sub.save_current_level()
    unreal.log("=== PHASE 5 STAGE 5 FACTORY DYNO BAY SAVED IN L_VesperaGP_Circuit! ===")


if __name__ == "__main__":
    main()
