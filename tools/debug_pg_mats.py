import unreal

for path in unreal.EditorAssetLibrary.list_assets("/Game/Photogrammetry/Materials", recursive=True, include_folder=False):
    mat = unreal.EditorAssetLibrary.load_asset(path)
    if not mat or not isinstance(mat, unreal.Material):
        continue
    # Print material usage flags, blend mode, and every TextureSample node + its texture's actual srgb & compression!
    n_nanite = mat.get_editor_property("used_with_nanite")
    n_ism = mat.get_editor_property("used_with_instanced_static_meshes")
    bm = mat.get_editor_property("blend_mode")
    sm = mat.get_editor_property("shading_model")
    texs = unreal.MaterialEditingLibrary.get_used_textures(mat)
    t_info = []
    for t in texs:
        t_info.append(f"{t.get_name()}(srgb={t.get_editor_property('srgb')},comp={t.get_editor_property('compression_settings').name})")
    unreal.log(f"[DBG_PG] {mat.get_name()} | nanite={n_nanite} ism={n_ism} bm={bm.name} sm={sm.name} | texs={t_info}")

for mpath in ("/Game/Photogrammetry/SM_PG_FirTree", "/Game/Photogrammetry/SM_PG_BroadleafTree", "/Game/Photogrammetry/SM_PG_GrassA", "/Game/Photogrammetry/SM_PG_Boulder"):
    sm = unreal.EditorAssetLibrary.load_asset(mpath)
    if sm:
        ns = sm.get_editor_property("nanite_settings")
        mats = [(str(s.get_editor_property("material_slot_name")), s.get_editor_property("material_interface").get_path_name() if s.get_editor_property("material_interface") else None) for s in sm.get_editor_property("static_materials")]
        unreal.log(f"[DBG_PG MESH] {sm.get_name()} | nanite={ns.get_editor_property('enabled')} | slots={mats}")
