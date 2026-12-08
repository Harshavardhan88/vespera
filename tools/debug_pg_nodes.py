import unreal

# Check ACTUAL texture pointers & BaseColor/Opacity connections inside M_SM_PG_FirTree & M_SM_PG_Boulder
# AND check if UStaticMesh::GetMaterial(i) returns M_SM_PG_* or None/DefaultMaterial!
for mpath in ("/Game/Photogrammetry/SM_PG_FirTree", "/Game/Photogrammetry/SM_PG_BroadleafTree", "/Game/Photogrammetry/SM_PG_GrassA", "/Game/Photogrammetry/SM_PG_Boulder"):
    sm = unreal.EditorAssetLibrary.load_asset(mpath)
    mats = [sm.get_material(i) for i in range(len(sm.get_editor_property("static_materials")))]
    unreal.log(f"[CHECK_MESH] {sm.get_name()} get_material -> {[m.get_path_name() if m else None for m in mats]}")

# Test forcing a bright pure-green Constant3Vector on ONE test copy? No, first inspect every node in M_SM_PG_FirTree_fir_sapling_medium_twigs!
mat = unreal.EditorAssetLibrary.load_asset("/Game/Photogrammetry/Materials/M_SM_PG_FirTree_fir_sapling_medium_twigs")
mel = unreal.MaterialEditingLibrary
for prop in (unreal.MaterialProperty.MP_BASE_COLOR, unreal.MaterialProperty.MP_ROUGHNESS, unreal.MaterialProperty.MP_NORMAL, unreal.MaterialProperty.MP_SUBSURFACE_COLOR):
    node = mel.get_material_property_input_node(mat, prop)
    outn = mel.get_material_property_input_node_output_name(mat, prop)
    unreal.log(f"[CHECK_PIN] {prop.name} <- {node.get_name() if node else None} (out='{outn}')")
    if node:
        ins = mel.get_inputs_for_material_expression(mat, node)
        unreal.log(f"    inputs of {node.get_name()}: {[(x.get_name(), type(x).__name__) for x in ins if x]}")
        for x in ins:
            if isinstance(x, unreal.MaterialExpressionTextureSample):
                unreal.log(f"      TEXSAMPLE {x.get_name()}: tex={x.get_editor_property('texture')} sampler={x.get_editor_property('sampler_type')}")
            elif isinstance(x, unreal.MaterialExpressionConstant3Vector):
                unreal.log(f"      CONST3 {x.get_name()}: val={x.get_editor_property('constant')}")
