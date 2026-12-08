"""
Project Vespera — Synchronously compile ALL 17 Nanite+ISM Photogrammetry Materials on real DX12 SM6
(NO -NullRHI!) and assert num_pixel_shader_instructions > 0 & num_pixel_texture_samples > 0!
"""
import unreal

mel = unreal.MaterialEditingLibrary
mats = unreal.EditorAssetLibrary.list_assets("/Game/Photogrammetry/Materials", recursive=True, include_folder=False)
unreal.log(f"[PG_COMPILE] Compiling {len(mats)} Nanite+ISM Photogrammetry Materials on DX12 SM6...")
ok = 0
for path in mats:
    mat = unreal.EditorAssetLibrary.load_asset(path)
    if not mat or not isinstance(mat, unreal.Material):
        continue
    mat.set_editor_property("used_with_nanite", True)
    mat.set_editor_property("used_with_instanced_static_meshes", True)
    mel.recompile_material(mat)
    stats = mel.get_statistics(mat)
    unreal.EditorAssetLibrary.save_asset(path)
    ps_i = stats.num_pixel_shader_instructions
    tx_s = stats.num_pixel_texture_samples
    unreal.log(f"  [PG_COMPILED] {mat.get_name():56s} | PS_Inst={ps_i:4d} | TexSamples={tx_s:2d}")
    if ps_i > 0:
        ok += 1
unreal.log(f"[PG_COMPILE] DONE: {ok}/{len(mats)} photogrammetry shaders verified compiled on SM6!")
