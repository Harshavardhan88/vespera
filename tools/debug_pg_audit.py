import unreal

sm_sub = unreal.get_editor_subsystem(unreal.StaticMeshEditorSubsystem)
for name in ("SM_PG_FirTree", "SM_PG_BroadleafTree", "SM_PG_GrassA", "SM_PG_Boulder"):
    sm = unreal.EditorAssetLibrary.load_asset(f"/Game/Photogrammetry/{name}")
    if sm:
        uvs = sm_sub.get_num_uv_channels(sm, 0)
        lods = sm_sub.get_lod_count(sm)
        ns = sm.get_editor_property("nanite_settings")
        unreal.log(f"[PG_AUDIT] {name} | UV_Channels={uvs} | LODs={lods} | Nanite={ns.get_editor_property('enabled')}")

mel = unreal.MaterialEditingLibrary
for mname in ("M_SM_PG_Boulder_boulder_01", "M_SM_PG_FirTree_fir_sapling_medium_twigs", "M_SM_PG_GrassA_grass_medium_01"):
    mat = unreal.EditorAssetLibrary.load_asset(f"/Game/Photogrammetry/Materials/{mname}")
    stats = mel.get_statistics(mat)
    unreal.log(f"[PG_MAT_STATS] {mname} | stats={stats}")
