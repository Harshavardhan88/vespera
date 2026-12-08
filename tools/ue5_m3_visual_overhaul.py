"""
Project Vespera — M3.1 Environment, Trackside, Alpine, Dyno PBR & Level Cleanup Overhaul (DX12 SM6).
RUN WITHOUT -NullRHI so DX12 SM6 shaders compile synchronously into V:/VesperaStudio/Cache/DDC!
Deliverables:
  1. Re-imports T_TrackHoarding_Strip ("VESPERA CERAMIC") & SM_VesperaGP_PaddockDetails (upright UVs on both sides)
  2. Re-imports high-density smooth SM_VesperaGP_MountainRing (FBXNIM_IMPORT_NORMALS)
  3. Upgrades M_Alpine_HorizonRange (removes faceted VertexNormalWS step -> smooth world-height + organic noise + cliff normal)
  4. Upgrades Pit Bay 0 Dyno materials (M_Dyno_SafetyRed, M_Dyno_BilletAlum, M_Dyno_DarkCarbon, M_Dyno_EpoxyFloor)
  5. Audits L_VesperaGP_Circuit: replaces any WorldGridMaterial on Start Gantry / structures, hides leftover debug cubes near Turn 1, saves level.
"""
import os
import sys
import unreal

TOOLS_DIR = os.path.dirname(os.path.abspath(__file__))
if TOOLS_DIR not in sys.path:
    sys.path.insert(0, TOOLS_DIR)

import vespera_paths  # noqa: E402

RAW_TRACK = os.path.join(vespera_paths.get_raw_assets_dir(), "Track")
RAW_TEX = os.path.join(vespera_paths.get_raw_assets_dir(), "PBR_Phase4", "Generated")
DEST_MESH = "/Game/TrackGP/Meshes"
DEST_MAT = "/Game/Materials/TrackGP"
DEST_TEX_P5 = "/Game/Textures/Phase5"
LEVEL_PATH = "/Game/Maps/L_VesperaGP_Circuit"


def reimport_hoarding_texture():
    src = os.path.join(RAW_TEX, "T_TrackHoarding_Strip.png")
    assert os.path.isfile(src), f"Missing {src}"
    pkg = f"{DEST_TEX_P5}/T_TrackHoarding_Strip"
    task = unreal.AssetImportTask()
    task.filename = src
    task.destination_path = DEST_TEX_P5
    task.destination_name = "T_TrackHoarding_Strip"
    task.automated = True
    task.replace_existing = True
    task.save = True
    unreal.AssetToolsHelpers.get_asset_tools().import_asset_tasks([task])
    tex = unreal.EditorAssetLibrary.load_asset(pkg)
    if tex:
        tex.set_editor_property("never_stream", False)
        unreal.EditorAssetLibrary.save_asset(pkg)
    unreal.log(f"[M3.1] Re-imported crisp hoarding texture -> {pkg}")


def reimport_static_mesh(fbx_name, import_normals=False):
    fbx_path = os.path.join(RAW_TRACK, fbx_name)
    assert os.path.isfile(fbx_path), f"Missing {fbx_path}"
    asset_name = os.path.splitext(fbx_name)[0]
    pkg = f"{DEST_MESH}/{asset_name}"

    # Snapshot existing material assignments so reimport never drops custom UE5 materials
    old_mats = []
    if unreal.EditorAssetLibrary.does_asset_exist(pkg):
        old_sm = unreal.EditorAssetLibrary.load_asset(pkg)
        if isinstance(old_sm, unreal.StaticMesh):
            for idx in range(len(old_sm.get_editor_property("static_materials"))):
                old_mats.append(old_sm.get_material(idx))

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
        if import_normals:
            try:
                sm_data.set_editor_property("normal_import_method", unreal.FBXNormalImportMethod.FBXNIM_IMPORT_NORMALS)
            except Exception as e:
                unreal.log_warning(f"[M3.1] normal_import_method note: {e}")
    task.options = opts

    unreal.AssetToolsHelpers.get_asset_tools().import_asset_tasks([task])
    sm = unreal.EditorAssetLibrary.load_asset(pkg)
    if isinstance(sm, unreal.StaticMesh):
        for idx, m in enumerate(old_mats):
            if m and idx < len(sm.get_editor_property("static_materials")):
                sm.set_material(idx, m)
        unreal.EditorAssetLibrary.save_asset(pkg)
    unreal.log(f"[M3.1] Re-imported StaticMesh {asset_name} (preserved {len(old_mats)} material slots)")
    return sm


def upgrade_smooth_alpine_horizon_material():
    """Smooth altitude + organic noise blended European Dolomite/Alpine shader (ZERO faceted VertexNormalWS bands!)."""
    pkg = f"{DEST_MAT}/M_Alpine_HorizonRange"
    mat = unreal.EditorAssetLibrary.load_asset(pkg)
    if not isinstance(mat, unreal.Material):
        return
    mel = unreal.MaterialEditingLibrary
    mel.delete_all_material_expressions(mat)
    mat.set_editor_property("blend_mode", unreal.BlendMode.BLEND_OPAQUE)
    mat.set_editor_property("shading_model", unreal.MaterialShadingModel.MSM_DEFAULT_LIT)

    wpos = mel.create_material_expression(mat, unreal.MaterialExpressionWorldPosition, -1480, -100)
    wz = mel.create_material_expression(mat, unreal.MaterialExpressionComponentMask, -1240, -180)
    wz.set_editor_property("r", False); wz.set_editor_property("g", False); wz.set_editor_property("b", True)
    mel.connect_material_expressions(wpos, "", wz, "")

    an = mel.create_material_expression(mat, unreal.MaterialExpressionNoise, -1240, 20)
    an.set_editor_property("scale", 0.000032)
    an.set_editor_property("levels", 4)
    an.set_editor_property("output_min", -8000.0)
    an.set_editor_property("output_max", 8000.0)
    mel.connect_material_expressions(wpos, "", an, "Position")

    z_noisy = mel.create_material_expression(mat, unreal.MaterialExpressionAdd, -980, -120)
    mel.connect_material_expressions(wz, "", z_noisy, "A")
    mel.connect_material_expressions(an, "", z_noisy, "B")

    # Smooth wide transition: Conifer Foothills (0..180m) -> Dolomite Slate Granite (180..420m) -> Alpine Snowcaps (420..680m)
    r_sub = mel.create_material_expression(mat, unreal.MaterialExpressionSubtract, -760, -220)
    r_sub.set_editor_property("const_b", 8500.0)
    mel.connect_material_expressions(z_noisy, "", r_sub, "A")
    r_div = mel.create_material_expression(mat, unreal.MaterialExpressionMultiply, -580, -220)
    r_div.set_editor_property("const_b", 1.0 / 22000.0)
    mel.connect_material_expressions(r_sub, "", r_div, "A")
    rock_mask = mel.create_material_expression(mat, unreal.MaterialExpressionSaturate, -400, -220)
    mel.connect_material_expressions(r_div, "", rock_mask, "")

    s_sub = mel.create_material_expression(mat, unreal.MaterialExpressionSubtract, -760, 20)
    s_sub.set_editor_property("const_b", 34000.0)
    mel.connect_material_expressions(z_noisy, "", s_sub, "A")
    s_div = mel.create_material_expression(mat, unreal.MaterialExpressionMultiply, -580, 20)
    s_div.set_editor_property("const_b", 1.0 / 28000.0)
    mel.connect_material_expressions(s_sub, "", s_div, "A")
    snow_mask = mel.create_material_expression(mat, unreal.MaterialExpressionSaturate, -400, 20)
    mel.connect_material_expressions(s_div, "", snow_mask, "")

    c_pine = mel.create_material_expression(mat, unreal.MaterialExpressionConstant3Vector, -420, -460)
    c_pine.set_editor_property("constant", unreal.LinearColor(0.042, 0.068, 0.056, 1.0))
    c_rock = mel.create_material_expression(mat, unreal.MaterialExpressionConstant3Vector, -420, -340)
    c_rock.set_editor_property("constant", unreal.LinearColor(0.17, 0.20, 0.245, 1.0))
    c_snow = mel.create_material_expression(mat, unreal.MaterialExpressionConstant3Vector, -180, -340)
    c_snow.set_editor_property("constant", unreal.LinearColor(0.76, 0.81, 0.88, 1.0))

    l_pr = mel.create_material_expression(mat, unreal.MaterialExpressionLinearInterpolate, -140, -240)
    mel.connect_material_expressions(c_pine, "", l_pr, "A")
    mel.connect_material_expressions(c_rock, "", l_pr, "B")
    mel.connect_material_expressions(rock_mask, "", l_pr, "Alpha")

    l_prs = mel.create_material_expression(mat, unreal.MaterialExpressionLinearInterpolate, 120, -140)
    mel.connect_material_expressions(l_pr, "", l_prs, "A")
    mel.connect_material_expressions(c_snow, "", l_prs, "B")
    mel.connect_material_expressions(snow_mask, "", l_prs, "Alpha")

    # Macro tonal breakup so distant ridges have natural cloud-dappled depth
    mn = mel.create_material_expression(mat, unreal.MaterialExpressionNoise, -420, 220)
    mn.set_editor_property("scale", 0.00014)
    mn.set_editor_property("levels", 3)
    mn.set_editor_property("output_min", 0.0)
    mn.set_editor_property("output_max", 1.0)
    mel.connect_material_expressions(wpos, "", mn, "Position")
    msat = mel.create_material_expression(mat, unreal.MaterialExpressionSaturate, -220, 220)
    mel.connect_material_expressions(mn, "", msat, "")
    m_lerp = mel.create_material_expression(mat, unreal.MaterialExpressionLinearInterpolate, -20, 220)
    m_lerp.set_editor_property("const_a", 0.78)
    m_lerp.set_editor_property("const_b", 1.14)
    mel.connect_material_expressions(msat, "", m_lerp, "Alpha")

    bc_out = mel.create_material_expression(mat, unreal.MaterialExpressionMultiply, 320, -80)
    mel.connect_material_expressions(l_prs, "", bc_out, "A")
    mel.connect_material_expressions(m_lerp, "", bc_out, "B")
    mel.connect_material_property(bc_out, "", unreal.MaterialProperty.MP_BASE_COLOR)

    r_c = mel.create_material_expression(mat, unreal.MaterialExpressionConstant, 320, 60)
    r_c.set_editor_property("r", 0.90)
    mel.connect_material_property(r_c, "", unreal.MaterialProperty.MP_ROUGHNESS)

    spec_c = mel.create_material_expression(mat, unreal.MaterialExpressionConstant, 320, 140)
    spec_c.set_editor_property("r", 0.16)
    mel.connect_material_property(spec_c, "", unreal.MaterialProperty.MP_SPECULAR)

    c_nor = unreal.EditorAssetLibrary.load_asset("/Game/Textures/Phase4/AlpineCliff/T_AlpineCliff_nor")
    if c_nor:
        tc = mel.create_material_expression(mat, unreal.MaterialExpressionTextureCoordinate, -220, 420)
        tc.set_editor_property("u_tiling", 8.0)
        tc.set_editor_property("v_tiling", 8.0)
        tn = mel.create_material_expression(mat, unreal.MaterialExpressionTextureSample, 40, 420)
        tn.texture = c_nor
        tn.sampler_type = unreal.MaterialSamplerType.SAMPLERTYPE_NORMAL
        mel.connect_material_expressions(tc, "", tn, "UVs")
        mel.connect_material_property(tn, "RGB", unreal.MaterialProperty.MP_NORMAL)

    mel.recompile_material(mat)
    unreal.EditorAssetLibrary.save_asset(pkg)
    unreal.log("[M3.1] Upgraded M_Alpine_HorizonRange -> smooth photographic Alpine mountain blend!")


def upgrade_dyno_pbr_materials():
    """Replace flat solid-color Dyno Bay materials with micro-grained industrial PBR metal/powdercoat/carbon!"""
    specs = [
        ("M_Dyno_SafetyRed",  (0.46, 0.022, 0.028), (0.62, 0.036, 0.042), 0.34, 0.18, 0.30, 0.65),
        ("M_Dyno_BilletAlum", (0.56, 0.59, 0.64),   (0.72, 0.75, 0.80),   0.92, 0.18, 0.32, 0.82),
        ("M_Dyno_DarkCarbon", (0.024, 0.028, 0.034),(0.058, 0.062, 0.072),0.24, 0.22, 0.38, 0.62),
        ("M_Dyno_EpoxyFloor", (0.042, 0.046, 0.054),(0.064, 0.070, 0.080),0.06, 0.18, 0.34, 0.56),
    ]
    mel = unreal.MaterialEditingLibrary
    for name, c_lo, c_hi, metal, r_lo, r_hi, spec_v in specs:
        pkg = f"{DEST_MAT}/{name}"
        mat = unreal.EditorAssetLibrary.load_asset(pkg)
        if not isinstance(mat, unreal.Material):
            continue
        mel.delete_all_material_expressions(mat)
        mat.set_editor_property("blend_mode", unreal.BlendMode.BLEND_OPAQUE)
        mat.set_editor_property("shading_model", unreal.MaterialShadingModel.MSM_DEFAULT_LIT)
        mat.set_editor_property("used_with_skeletal_mesh", True)

        wpos = mel.create_material_expression(mat, unreal.MaterialExpressionWorldPosition, -960, 0)
        ns = mel.create_material_expression(mat, unreal.MaterialExpressionNoise, -740, 0)
        ns.set_editor_property("scale", 0.32 if "Epoxy" in name else 1.85)
        ns.set_editor_property("levels", 3)
        ns.set_editor_property("output_min", 0.0)
        ns.set_editor_property("output_max", 1.0)
        mel.connect_material_expressions(wpos, "", ns, "Position")
        sat = mel.create_material_expression(mat, unreal.MaterialExpressionSaturate, -520, 0)
        mel.connect_material_expressions(ns, "", sat, "")

        ca = mel.create_material_expression(mat, unreal.MaterialExpressionConstant3Vector, -520, -240)
        ca.set_editor_property("constant", unreal.LinearColor(c_lo[0], c_lo[1], c_lo[2], 1.0))
        cb = mel.create_material_expression(mat, unreal.MaterialExpressionConstant3Vector, -520, -120)
        cb.set_editor_property("constant", unreal.LinearColor(c_hi[0], c_hi[1], c_hi[2], 1.0))
        bc = mel.create_material_expression(mat, unreal.MaterialExpressionLinearInterpolate, -220, -160)
        mel.connect_material_expressions(ca, "", bc, "A")
        mel.connect_material_expressions(cb, "", bc, "B")
        mel.connect_material_expressions(sat, "", bc, "Alpha")
        mel.connect_material_property(bc, "", unreal.MaterialProperty.MP_BASE_COLOR)

        m_c = mel.create_material_expression(mat, unreal.MaterialExpressionConstant, -220, 20)
        m_c.set_editor_property("r", metal)
        mel.connect_material_property(m_c, "", unreal.MaterialProperty.MP_METALLIC)

        sp_c = mel.create_material_expression(mat, unreal.MaterialExpressionConstant, -220, 100)
        sp_c.set_editor_property("r", spec_v)
        mel.connect_material_property(sp_c, "", unreal.MaterialProperty.MP_SPECULAR)

        r_l = mel.create_material_expression(mat, unreal.MaterialExpressionLinearInterpolate, -220, 200)
        r_l.set_editor_property("const_a", r_lo)
        r_l.set_editor_property("const_b", r_hi)
        mel.connect_material_expressions(sat, "", r_l, "Alpha")
        mel.connect_material_property(r_l, "", unreal.MaterialProperty.MP_ROUGHNESS)

        mel.recompile_material(mat)
        unreal.EditorAssetLibrary.save_asset(pkg)
    unreal.log("[M3.1] Upgraded Pit Bay 0 Dyno PBR materials (brushed billet, powdercoat crimson, carbon, epoxy)!")


def audit_and_clean_gp_level():
    level_sub = unreal.get_editor_subsystem(unreal.LevelEditorSubsystem)
    actor_sub = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
    level_sub.load_level(LEVEL_PATH)

    m_carbon = unreal.EditorAssetLibrary.load_asset(f"{DEST_MAT}/M_Dyno_DarkCarbon")
    m_alpine = unreal.EditorAssetLibrary.load_asset(f"{DEST_MAT}/M_Alpine_HorizonRange")
    sm_mtn = unreal.EditorAssetLibrary.load_asset(f"{DEST_MESH}/SM_VesperaGP_MountainRing")

    fixed_grid_mats = 0
    hidden_debug = 0
    for a in actor_sub.get_all_level_actors():
        lbl = a.get_actor_label()
        smc = a.get_component_by_class(unreal.StaticMeshComponent)
        if not smc:
            continue
        sm_here = smc.get_editor_property("static_mesh")
        if ("Mountain" in lbl or "Alpine" in lbl or (sm_mtn and sm_here == sm_mtn)) and m_alpine:
            smc.set_material(0, m_alpine)

        # Replace any leftover WorldGridMaterial on structures (e.g. Start Gantry / bridges / booths!)
        if m_carbon:
            num_m = smc.get_num_materials()
            for mi in range(num_m):
                m_slot = smc.get_material(mi)
                m_path = m_slot.get_path_name() if m_slot else ""
                if (not m_slot) or ("WorldGridMaterial" in m_path) or ("DefaultMaterial" in m_path):
                    smc.set_material(mi, m_carbon)
                    fixed_grid_mats += 1
                    unreal.log(f"[M3.1][FIX MAT] Replaced {m_path or 'NULL'} on {lbl}[{mi}] -> M_Dyno_DarkCarbon")

        # Hide stray untextured BasicShapes/Cube debug placeholders near Turn 1 (X in 10000..90000 cm)
        if sm_here and "BasicShapes/Cube" in sm_here.get_path_name():
            loc = a.get_actor_location()
            if 10000.0 <= loc.x <= 95000.0 and -25000.0 <= loc.y <= 25000.0 and ("Cube" in lbl or "Debug" in lbl or "Marker" in lbl):
                a.set_actor_hidden_in_game(True)
                smc.set_collision_enabled(unreal.CollisionEnabled.NO_COLLISION)
                hidden_debug += 1
                unreal.log(f"[M3.1][CLEAN] Hid leftover Turn 1 debug cube: {lbl} at ({loc.x:.0f}, {loc.y:.0f}, {loc.z:.0f})")

    level_sub.save_current_level()
    unreal.log(f"[M3.1][LEVEL SAVED] Fixed {fixed_grid_mats} WorldGridMaterial slots, hid {hidden_debug} debug cubes.")


def tune_rain_streaks_v2():
    """Create crisp, subtle M_Vespera_RainStreaks_V3 optical rain streaks (unrooted asset, zero white curtain glare!)."""
    pkg = "/Game/Materials/M_Vespera_RainStreaks_V3"
    tex_rain = unreal.EditorAssetLibrary.load_asset("/Game/Textures/Phase5/T_OpticalRain_Streaks_2K")
    if not tex_rain:
        unreal.log_warning("[M3.1] Missing rain texture; skipping rain tune.")
        return
    if unreal.EditorAssetLibrary.does_asset_exist(pkg):
        unreal.EditorAssetLibrary.delete_asset(pkg)
    at = unreal.AssetToolsHelpers.get_asset_tools()
    mat = at.create_asset("M_Vespera_RainStreaks_V3", "/Game/Materials", unreal.Material, unreal.MaterialFactoryNew())
    mel = unreal.MaterialEditingLibrary
    mat.set_editor_property("blend_mode", unreal.BlendMode.BLEND_ADDITIVE)
    mat.set_editor_property("shading_model", unreal.MaterialShadingModel.MSM_UNLIT)
    mat.set_editor_property("two_sided", False)

    em_col = mel.create_material_expression(mat, unreal.MaterialExpressionConstant3Vector, -280, -220)
    em_col.set_editor_property("constant", unreal.LinearColor(0.28, 0.34, 0.44, 1.0))

    def sample_streak_layer(u_tile, v_tile, sp_x, sp_y, ch_name, weight, y_off):
        tc = mel.create_material_expression(mat, unreal.MaterialExpressionTextureCoordinate, -1500, y_off)
        tc.set_editor_property("u_tiling", u_tile)
        tc.set_editor_property("v_tiling", v_tile)
        pan = mel.create_material_expression(mat, unreal.MaterialExpressionPanner, -1280, y_off)
        pan.set_editor_property("speed_x", sp_x)
        pan.set_editor_property("speed_y", sp_y)
        mel.connect_material_expressions(tc, "", pan, "Coordinate")
        ts = mel.create_material_expression(mat, unreal.MaterialExpressionTextureSample, -1040, y_off)
        ts.set_editor_property("texture", tex_rain)
        ts.set_editor_property("sampler_type", unreal.MaterialSamplerType.SAMPLERTYPE_LINEAR_COLOR)
        mel.connect_material_expressions(pan, "", ts, "UVs")
        # Power(3.6) removes foggy white sheet so only crisp thin optical raindrops glint!
        pw = mel.create_material_expression(mat, unreal.MaterialExpressionPower, -760, y_off)
        pw.set_editor_property("const_exponent", 3.6)
        mel.connect_material_expressions(ts, ch_name, pw, "Base")
        mul = mel.create_material_expression(mat, unreal.MaterialExpressionMultiply, -520, y_off)
        mul.set_editor_property("const_b", weight)
        mel.connect_material_expressions(pw, "", mul, "A")
        return mul

    l1 = sample_streak_layer(6.0, 2.4, 0.16, -3.20, "R", 0.34, -40)
    l2 = sample_streak_layer(9.0, 3.2, 0.10, -2.35, "G", 0.22, 180)
    l3 = sample_streak_layer(13.0, 4.4, 0.06, -1.60, "B", 0.12, 400)

    a12 = mel.create_material_expression(mat, unreal.MaterialExpressionAdd, -320, 80)
    mel.connect_material_expressions(l1, "", a12, "A")
    mel.connect_material_expressions(l2, "", a12, "B")
    a123 = mel.create_material_expression(mat, unreal.MaterialExpressionAdd, -140, 180)
    mel.connect_material_expressions(a12, "", a123, "A")
    mel.connect_material_expressions(l3, "", a123, "B")

    em_final = mel.create_material_expression(mat, unreal.MaterialExpressionMultiply, 140, 80)
    mel.connect_material_expressions(em_col, "", em_final, "A")
    mel.connect_material_expressions(a123, "", em_final, "B")
    mel.connect_material_property(em_final, "", unreal.MaterialProperty.MP_EMISSIVE_COLOR)

    mel.recompile_material(mat)
    unreal.EditorAssetLibrary.save_asset(pkg)
    unreal.log("[M3.1] Built M_Vespera_RainStreaks_V3 -> razor-sharp subtle optical rain streaks!")


def main():
    reimport_hoarding_texture()
    reimport_static_mesh("SM_VesperaGP_PaddockDetails.fbx", import_normals=False)
    upgrade_smooth_alpine_horizon_material()
    reimport_static_mesh("SM_VesperaGP_MountainRing.fbx", import_normals=True)
    upgrade_dyno_pbr_materials()
    tune_rain_streaks_v2()
    audit_and_clean_gp_level()
    unreal.log("[M3.1] VISUAL OVERHAUL COMPLETE!")


if __name__ == "__main__":
    main()
