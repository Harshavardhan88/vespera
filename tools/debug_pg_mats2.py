import unreal

mel = unreal.MaterialEditingLibrary
for path in (
    "/Game/Materials/TrackGP/M_GP_Asphalt_2K",
    "/Game/Photogrammetry/Materials/M_SM_PG_FirTree_fir_sapling_medium_twigs",
    "/Game/Photogrammetry/Materials/M_SM_PG_GrassA_grass_medium_01",
    "/Game/Photogrammetry/Materials/M_SM_PG_Boulder_boulder_01",
):
    mat = unreal.EditorAssetLibrary.load_asset(path)
    n_expr = mel.get_num_material_expressions(mat)
    texs = mel.get_used_textures(mat)
    bc_in = mel.get_material_property_input_node(mat, unreal.MaterialProperty.MP_BASE_COLOR)
    om_in = mel.get_material_property_input_node(mat, unreal.MaterialProperty.MP_OPACITY_MASK)
    nm_in = mel.get_material_property_input_node(mat, unreal.MaterialProperty.MP_NORMAL)
    rg_in = mel.get_material_property_input_node(mat, unreal.MaterialProperty.MP_ROUGHNESS)
    unreal.log(f"[INSPECT] {mat.get_name()} | num_expr={n_expr} | used_tex={len(texs)} | BC={bc_in} | OM={om_in} | RG={rg_in} | NM={nm_in}")
    for tname in (
        "/Game/Photogrammetry/Textures/T_M_SM_PG_FirTree_fir_sapling_medium_twigs_Diff",
        "/Game/Photogrammetry/Textures/T_M_SM_PG_FirTree_fir_sapling_medium_twigs_ARM",
        "/Game/Photogrammetry/Textures/T_M_SM_PG_FirTree_fir_sapling_medium_twigs_Nor",
        "/Game/Photogrammetry/Textures/T_M_SM_PG_GrassA_grass_medium_01_Diff",
        "/Game/Photogrammetry/Textures/T_M_SM_PG_GrassA_grass_medium_01_Alpha",
        "/Game/Photogrammetry/Textures/T_M_SM_PG_Boulder_boulder_01_Diff",
        "/Game/Photogrammetry/Textures/T_M_SM_PG_Boulder_boulder_01_ARM",
    ):
        if "FirTree" in path:
            t = unreal.EditorAssetLibrary.load_asset(tname)
            if t:
                unreal.log(f"  [TEX] {t.get_name()} | srgb={t.get_editor_property('srgb')} | comp={t.get_editor_property('compression_settings').name} | vt={t.get_editor_property('virtual_texture_streaming')}")
