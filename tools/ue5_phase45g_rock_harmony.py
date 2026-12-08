"""
Project Vespera — Phase 4.5G Final Visual Micro-Polish (Weathered Alpine Granite Boulders/Cliffs + Meadow Harmony)
Runs on real DX12 SM6 (no -NullRHI!) so all updated shaders compile directly into DDC!
"""
import unreal

mel = unreal.MaterialEditingLibrary

def make_tex_sample(mat, tex, x, y, tc_node=None, is_normal=False, is_linear=False):
    node = mel.create_material_expression(mat, unreal.MaterialExpressionTextureSample, x, y)
    node.texture = tex
    if is_normal:
        node.sampler_type = unreal.MaterialSamplerType.SAMPLERTYPE_NORMAL
    elif is_linear:
        node.sampler_type = unreal.MaterialSamplerType.SAMPLERTYPE_LINEAR_COLOR
    if tc_node is not None:
        mel.connect_material_expressions(tc_node, "", node, "UVs")
    return node

# 1. Weathered Alpine Granite tint on SM_PG_Boulder & SM_PG_Cliff (eliminates chalk-white sunlit rock!)
rock_specs = [
    ("M_SM_PG_Boulder_boulder_01",     "T_M_SM_PG_Boulder_boulder_01_Diff",     "T_M_SM_PG_Boulder_boulder_01_Nor",     "T_M_SM_PG_Boulder_boulder_01_ARM",     (0.46, 0.48, 0.44)),
    ("M_SM_PG_Cliff_coastal_cliff_01", "T_M_SM_PG_Cliff_coastal_cliff_01_Diff", "T_M_SM_PG_Cliff_coastal_cliff_01_Nor", "T_M_SM_PG_Cliff_coastal_cliff_01_ARM", (0.50, 0.51, 0.47)),
]

for mname, dn, nn, an, tint_rgb in rock_specs:
    mpath = f"/Game/Photogrammetry/Materials/{mname}"
    mat = unreal.EditorAssetLibrary.load_asset(mpath)
    if not mat:
        continue
    mel.delete_all_material_expressions(mat)
    mat.set_editor_property("blend_mode", unreal.BlendMode.BLEND_OPAQUE)
    mat.set_editor_property("shading_model", unreal.MaterialShadingModel.MSM_DEFAULT_LIT)
    mat.set_editor_property("used_with_nanite", True)
    mat.set_editor_property("used_with_instanced_static_meshes", True)

    td = make_tex_sample(mat, unreal.EditorAssetLibrary.load_asset(f"/Game/Photogrammetry/Textures/{dn}"), -460, -180)
    tc = mel.create_material_expression(mat, unreal.MaterialExpressionConstant3Vector, -460, -340)
    tc.set_editor_property("constant", unreal.LinearColor(tint_rgb[0], tint_rgb[1], tint_rgb[2], 1.0))
    dm = mel.create_material_expression(mat, unreal.MaterialExpressionMultiply, -180, -200)
    mel.connect_material_expressions(td, "RGB", dm, "A")
    mel.connect_material_expressions(tc, "", dm, "B")
    mel.connect_material_property(dm, "", unreal.MaterialProperty.MP_BASE_COLOR)

    met = mel.create_material_expression(mat, unreal.MaterialExpressionConstant, -180, 20)
    met.set_editor_property("r", 0.0)
    mel.connect_material_property(met, "", unreal.MaterialProperty.MP_METALLIC)
    spec = mel.create_material_expression(mat, unreal.MaterialExpressionConstant, -180, 100)
    spec.set_editor_property("r", 0.25)
    mel.connect_material_property(spec, "", unreal.MaterialProperty.MP_SPECULAR)

    tarm = make_tex_sample(mat, unreal.EditorAssetLibrary.load_asset(f"/Game/Photogrammetry/Textures/{an}"), -460, 180, is_linear=True)
    mel.connect_material_property(tarm, "R", unreal.MaterialProperty.MP_AMBIENT_OCCLUSION)
    rc = mel.create_material_expression(mat, unreal.MaterialExpressionLinearInterpolate, -180, 200)
    rc.set_editor_property("const_a", 0.76); rc.set_editor_property("const_b", 0.95)
    mel.connect_material_expressions(tarm, "G", rc, "Alpha")
    mel.connect_material_property(rc, "", unreal.MaterialProperty.MP_ROUGHNESS)

    tn = make_tex_sample(mat, unreal.EditorAssetLibrary.load_asset(f"/Game/Photogrammetry/Textures/{nn}"), -460, 360, is_normal=True)
    mel.connect_material_property(tn, "RGB", unreal.MaterialProperty.MP_NORMAL)

    mel.recompile_material(mat)
    stats = mel.get_statistics(mat)
    unreal.EditorAssetLibrary.save_asset(mpath)
    unreal.log(f"[VESPERA][P4.5G ROCK OK] {mname} -> Weathered Alpine Granite (PS_Inst={stats.num_pixel_shader_instructions})")

unreal.log("[VESPERA][P4.5G] COMPLETE!")
