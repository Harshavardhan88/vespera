import unreal

# 1. Compare ALL boolean/enum properties of M_GP_Asphalt_2K (WORKS!) vs M_SM_PG_FirTree_fir_sapling_medium_twigs (GREY!)
m_ok = unreal.EditorAssetLibrary.load_asset("/Game/Materials/TrackGP/M_GP_Asphalt_2K")
m_pg = unreal.EditorAssetLibrary.load_asset("/Game/Photogrammetry/Materials/M_SM_PG_FirTree_fir_sapling_medium_twigs")
m_bd = unreal.EditorAssetLibrary.load_asset("/Game/Photogrammetry/Materials/M_SM_PG_Boulder_boulder_01")

props = [
    "blend_mode", "shading_model", "material_domain", "two_sided",
    "used_with_skeletal_mesh", "used_with_static_lighting", "used_with_instanced_static_meshes",
    "used_with_nanite", "used_with_mesh_particles", "used_with_spline_meshes",
    "fully_rough", "use_material_attributes",
]
for p in props:
    try:
        v1 = m_ok.get_editor_property(p)
        v2 = m_pg.get_editor_property(p)
        v3 = m_bd.get_editor_property(p)
        unreal.log(f"[PROP] {p:36s} | Asphalt={v1} | FirTwigs={v2} | Boulder={v3}")
    except Exception as ex:
        unreal.log(f"[PROP] {p:36s} | ERR={ex}")

# 2. Check SectionInfoMap on SM_PG_FirTree & SM_PG_Boulder via StaticMeshEditorSubsystem!
sm_sub = unreal.get_editor_subsystem(unreal.StaticMeshEditorSubsystem)
for name in ("SM_PG_FirTree", "SM_PG_BroadleafTree", "SM_PG_GrassA", "SM_PG_Boulder"):
    sm = unreal.EditorAssetLibrary.load_asset(f"/Game/Photogrammetry/{name}")
    n_sec = sm.get_num_sections(0)
    smats = sm.get_editor_property("static_materials")
    unreal.log(f"[SECTIONS] {name} | num_sections(LOD0)={n_sec} | num_static_mats={len(smats)}")
    for si in range(n_sec):
        try:
            mi = sm_sub.get_lod_material_slot(sm, 0, si)
            unreal.log(f"    LOD0 section[{si}] -> material_slot_idx={mi}")
        except Exception as ex:
            unreal.log(f"    LOD0 section[{si}] err={ex}")
    for i, s in enumerate(smats):
        unreal.log(f"    static_mat[{i}] slot='{s.get_editor_property('material_slot_name')}' imported='{s.get_editor_property('imported_material_slot_name')}' mat='{s.get_editor_property('material_interface')}'")
