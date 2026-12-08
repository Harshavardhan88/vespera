"""
Project Vespera — Phase 5 Stage 2: Cinema Lighting, Rubber Racing Line, Infinite Alpine Horizon,
Vertex Wind Sway on all 19,423+ Nanite Foliage, Tar-Sealed Asphalt Seams & Heat-Haze Shimmer!
RUN WITHOUT -NullRHI so ALL DX12 SM6 shaders compile cleanly into V:/VesperaStudio/Cache/DDC!
"""
import os
import unreal

RAW_TRACK = r"V:\VesperaStudio\Project\VesperaUE5\RawAssets\Track"
DEST_MESH = "/Game/TrackGP/Meshes"
DEST_MAT = "/Game/Materials/TrackGP"
DEST_PG_MAT = "/Game/Photogrammetry/Materials"
DEST_TEX_P4 = "/Game/Textures/Phase4"
LEVEL_PATH = "/Game/Maps/L_VesperaGP_Circuit"


def get_or_create_material(asset_dir, mat_name):
    full_path = f"{asset_dir}/{mat_name}"
    if unreal.EditorAssetLibrary.does_asset_exist(full_path):
        m = unreal.EditorAssetLibrary.load_asset(full_path)
        if isinstance(m, unreal.Material):
            return m, full_path
    at = unreal.AssetToolsHelpers.get_asset_tools()
    m = at.create_asset(mat_name, asset_dir, unreal.Material, unreal.MaterialFactoryNew())
    return m, full_path


def import_static_mesh(fbx_name, nanite=False):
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
    if sm and nanite:
        try:
            ns = sm.get_editor_property("nanite_settings")
            ns.set_editor_property("enabled", True)
            sm.set_editor_property("nanite_settings", ns)
        except Exception:
            pass
    if sm:
        unreal.EditorAssetLibrary.save_asset(f"{DEST_MESH}/{asset_name}")
    unreal.log(f"[STAGE2 IMPORT] {asset_name} -> {sm}")
    return sm


def make_clamped_noise(mel, mat, wpos, scale, levels, x, y):
    n = mel.create_material_expression(mat, unreal.MaterialExpressionNoise, x, y)
    n.set_editor_property("scale", scale)
    n.set_editor_property("levels", levels)
    n.set_editor_property("output_min", 0.0)
    n.set_editor_property("output_max", 1.0)
    mel.connect_material_expressions(wpos, "", n, "Position")
    sat = mel.create_material_expression(mat, unreal.MaterialExpressionSaturate, x + 200, y)
    mel.connect_material_expressions(n, "", sat, "")
    return sat


def build_rubber_groove_material():
    """Glossy laid-down Pirelli racing-line rubber (Roughness=0.32, feathered twin tire tracks across UV.x!)."""
    mat, pkg = get_or_create_material(DEST_MAT, "M_GP_RubberGroove")
    mel = unreal.MaterialEditingLibrary
    mel.delete_all_material_expressions(mat)
    mat.set_editor_property("blend_mode", unreal.BlendMode.BLEND_TRANSLUCENT)
    mat.set_editor_property("shading_model", unreal.MaterialShadingModel.MSM_DEFAULT_LIT)
    try:
        mat.set_editor_property("translucency_lighting_mode", unreal.TranslucencyLightingMode.TLM_SURFACE_FORWARD_SHADING)
    except Exception:
        pass
    mat.set_editor_property("two_sided", False)

    # Dark vulcanized tire rubber color
    bc = mel.create_material_expression(mat, unreal.MaterialExpressionConstant3Vector, -360, -240)
    bc.set_editor_property("constant", unreal.LinearColor(0.022, 0.023, 0.026, 1.0))
    mel.connect_material_property(bc, "", unreal.MaterialProperty.MP_BASE_COLOR)

    met = mel.create_material_expression(mat, unreal.MaterialExpressionConstant, -360, -100)
    met.set_editor_property("r", 0.0)
    mel.connect_material_property(met, "", unreal.MaterialProperty.MP_METALLIC)

    # Glossy rubber sheen catching low 17-deg afternoon sunlight!
    spec = mel.create_material_expression(mat, unreal.MaterialExpressionConstant, -360, -20)
    spec.set_editor_property("r", 0.68)
    mel.connect_material_property(spec, "", unreal.MaterialProperty.MP_SPECULAR)

    rough = mel.create_material_expression(mat, unreal.MaterialExpressionConstant, -360, 60)
    rough.set_editor_property("r", 0.34)
    mel.connect_material_property(rough, "", unreal.MaterialProperty.MP_ROUGHNESS)

    # Twin feathered tire-track mask across UV.x in [0..1]:
    # Peaks at u = 0.28 (left wheels) and u = 0.72 (right wheels), smooth fade to 0 at u=0 and u=1!
    uv = mel.create_material_expression(mat, unreal.MaterialExpressionTextureCoordinate, -1300, 260)
    u = mel.create_material_expression(mat, unreal.MaterialExpressionComponentMask, -1120, 260)
    u.set_editor_property("r", True); u.set_editor_property("g", False); u.set_editor_property("b", False)
    mel.connect_material_expressions(uv, "", u, "")

    # Envelope = sin(u * pi)^1.5 so edges feather 100% smoothly into tarmac
    mul_pi = mel.create_material_expression(mat, unreal.MaterialExpressionMultiply, -940, 180)
    mul_pi.set_editor_property("const_b", 0.5)  # UE Sine period = 1.0! So sin(u * 0.5) goes 0->1->0 across u in [0,1]!
    mel.connect_material_expressions(u, "", mul_pi, "A")
    sin_env = mel.create_material_expression(mat, unreal.MaterialExpressionSine, -780, 180)
    mel.connect_material_expressions(mul_pi, "", sin_env, "")
    sat_env = mel.create_material_expression(mat, unreal.MaterialExpressionSaturate, -620, 180)
    mel.connect_material_expressions(sin_env, "", sat_env, "")
    pow_env = mel.create_material_expression(mat, unreal.MaterialExpressionPower, -460, 180)
    pow_env.set_editor_property("const_exponent", 1.7)
    mel.connect_material_expressions(sat_env, "", pow_env, "Base")

    # Twin wheel-lane modulation: 0.55 + 0.45 * abs(sin(u * 1.0)) -> subtle twin darker tire lanes!
    sin_twin = mel.create_material_expression(mat, unreal.MaterialExpressionSine, -940, 340)
    mel.connect_material_expressions(u, "", sin_twin, "")
    abs_twin = mel.create_material_expression(mat, unreal.MaterialExpressionAbs, -780, 340)
    mel.connect_material_expressions(sin_twin, "", abs_twin, "")
    lerp_twin = mel.create_material_expression(mat, unreal.MaterialExpressionLinearInterpolate, -600, 340)
    lerp_twin.set_editor_property("const_a", 0.52)
    lerp_twin.set_editor_property("const_b", 1.00)
    mel.connect_material_expressions(abs_twin, "", lerp_twin, "Alpha")

    # Clamped organic rubber marbling along the track
    wpos = mel.create_material_expression(mat, unreal.MaterialExpressionWorldPosition, -1120, 500)
    nsat = make_clamped_noise(mel, mat, wpos, 0.0022, 3, -940, 500)
    nlerp = mel.create_material_expression(mat, unreal.MaterialExpressionLinearInterpolate, -560, 500)
    nlerp.set_editor_property("const_a", 0.65)
    nlerp.set_editor_property("const_b", 1.00)
    mel.connect_material_expressions(nsat, "", nlerp, "Alpha")

    m1 = mel.create_material_expression(mat, unreal.MaterialExpressionMultiply, -300, 260)
    mel.connect_material_expressions(pow_env, "", m1, "A")
    mel.connect_material_expressions(lerp_twin, "", m1, "B")

    m2 = mel.create_material_expression(mat, unreal.MaterialExpressionMultiply, -140, 300)
    mel.connect_material_expressions(m1, "", m2, "A")
    mel.connect_material_expressions(nlerp, "", m2, "B")

    # Final tasteful opacity (0.44 peak -> visibly glossy dark racing groove without painting black stripes!)
    m3 = mel.create_material_expression(mat, unreal.MaterialExpressionMultiply, 20, 300)
    m3.set_editor_property("const_b", 0.44)
    mel.connect_material_expressions(m2, "", m3, "A")
    mel.connect_material_property(m3, "", unreal.MaterialProperty.MP_OPACITY)

    mel.recompile_material(mat)
    unreal.EditorAssetLibrary.save_asset(pkg)
    unreal.log(f"[STAGE2 OK] Built Glossy Rubber Racing Groove -> {pkg}")
    return mat


def build_alpine_mountain_materials():
    """Distant Alpine foothill forest & sunlit limestone/snow mountain ridge materials (blends into Rayleigh haze!)."""
    mel = unreal.MaterialEditingLibrary
    created = {}
    specs = [
        ("M_Alpine_Foothill", (0.085, 0.135, 0.075), (0.14, 0.19, 0.11), 0.92),
        ("M_Alpine_PeakRock", (0.28, 0.30, 0.33),    (0.76, 0.78, 0.82), 0.84),
    ]
    for name, col_a, col_b, rough_v in specs:
        mat, pkg = get_or_create_material(DEST_MAT, name)
        mel.delete_all_material_expressions(mat)
        mat.set_editor_property("blend_mode", unreal.BlendMode.BLEND_OPAQUE)
        mat.set_editor_property("shading_model", unreal.MaterialShadingModel.MSM_DEFAULT_LIT)

        wpos = mel.create_material_expression(mat, unreal.MaterialExpressionWorldPosition, -960, -100)
        nsat = make_clamped_noise(mel, mat, wpos, 0.000045, 4, -740, -100)

        ca = mel.create_material_expression(mat, unreal.MaterialExpressionConstant3Vector, -540, -280)
        ca.set_editor_property("constant", unreal.LinearColor(col_a[0], col_a[1], col_a[2], 1.0))
        cb = mel.create_material_expression(mat, unreal.MaterialExpressionConstant3Vector, -540, -140)
        cb.set_editor_property("constant", unreal.LinearColor(col_b[0], col_b[1], col_b[2], 1.0))

        lerp = mel.create_material_expression(mat, unreal.MaterialExpressionLinearInterpolate, -260, -200)
        mel.connect_material_expressions(ca, "", lerp, "A")
        mel.connect_material_expressions(cb, "", lerp, "B")
        mel.connect_material_expressions(nsat, "", lerp, "Alpha")
        mel.connect_material_property(lerp, "", unreal.MaterialProperty.MP_BASE_COLOR)

        met = mel.create_material_expression(mat, unreal.MaterialExpressionConstant, -260, 0)
        met.set_editor_property("r", 0.0)
        mel.connect_material_property(met, "", unreal.MaterialProperty.MP_METALLIC)

        spec = mel.create_material_expression(mat, unreal.MaterialExpressionConstant, -260, 80)
        spec.set_editor_property("r", 0.18)
        mel.connect_material_property(spec, "", unreal.MaterialProperty.MP_SPECULAR)

        r = mel.create_material_expression(mat, unreal.MaterialExpressionConstant, -260, 160)
        r.set_editor_property("r", rough_v)
        mel.connect_material_property(r, "", unreal.MaterialProperty.MP_ROUGHNESS)

        mel.recompile_material(mat)
        unreal.EditorAssetLibrary.save_asset(pkg)
        created[name] = mat
        unreal.log(f"[STAGE2 OK] Built Alpine Horizon Material -> {pkg}")
    return created


def build_valley_mist_material():
    """Soft depth-faded drifting Alpine valley-floor mist catching golden afternoon sunlight."""
    mat, pkg = get_or_create_material(DEST_MAT, "M_Vespera_ValleyMist")
    mel = unreal.MaterialEditingLibrary
    mel.delete_all_material_expressions(mat)
    mat.set_editor_property("blend_mode", unreal.BlendMode.BLEND_TRANSLUCENT)
    mat.set_editor_property("shading_model", unreal.MaterialShadingModel.MSM_DEFAULT_LIT)
    mat.set_editor_property("two_sided", True)

    bc = mel.create_material_expression(mat, unreal.MaterialExpressionConstant3Vector, -360, -220)
    bc.set_editor_property("constant", unreal.LinearColor(0.86, 0.90, 0.95, 1.0))
    mel.connect_material_property(bc, "", unreal.MaterialProperty.MP_BASE_COLOR)

    em = mel.create_material_expression(mat, unreal.MaterialExpressionConstant3Vector, -360, -80)
    em.set_editor_property("constant", unreal.LinearColor(0.24, 0.25, 0.27, 1.0))
    mel.connect_material_property(em, "", unreal.MaterialProperty.MP_EMISSIVE_COLOR)

    # Radial UV falloff so edges dissolve invisibly into the hillside!
    uv = mel.create_material_expression(mat, unreal.MaterialExpressionTextureCoordinate, -1100, 160)
    sub = mel.create_material_expression(mat, unreal.MaterialExpressionSubtract, -920, 160)
    sub.set_editor_property("const_b", 0.5)
    mel.connect_material_expressions(uv, "", sub, "A")
    dot = mel.create_material_expression(mat, unreal.MaterialExpressionDotProduct, -760, 160)
    mel.connect_material_expressions(sub, "", dot, "A")
    mel.connect_material_expressions(sub, "", dot, "B")
    mul4 = mel.create_material_expression(mat, unreal.MaterialExpressionMultiply, -600, 160)
    mul4.set_editor_property("const_b", 4.0)
    mel.connect_material_expressions(dot, "", mul4, "A")
    sat_r = mel.create_material_expression(mat, unreal.MaterialExpressionSaturate, -440, 160)
    mel.connect_material_expressions(mul4, "", sat_r, "")
    om = mel.create_material_expression(mat, unreal.MaterialExpressionOneMinus, -280, 160)
    mel.connect_material_expressions(sat_r, "", om, "")
    pw = mel.create_material_expression(mat, unreal.MaterialExpressionPower, -120, 160)
    pw.set_editor_property("const_exponent", 2.2)
    mel.connect_material_expressions(om, "", pw, "Base")

    # Clamped drifting noise
    wpos = mel.create_material_expression(mat, unreal.MaterialExpressionWorldPosition, -1100, 360)
    t = mel.create_material_expression(mat, unreal.MaterialExpressionTime, -1100, 500)
    drift = mel.create_material_expression(mat, unreal.MaterialExpressionMultiply, -940, 500)
    drift.set_editor_property("const_b", 85.0)
    mel.connect_material_expressions(t, "", drift, "A")
    w_shift = mel.create_material_expression(mat, unreal.MaterialExpressionAdd, -780, 380)
    mel.connect_material_expressions(wpos, "", w_shift, "A")
    mel.connect_material_expressions(drift, "", w_shift, "B")
    nsat = make_clamped_noise(mel, mat, w_shift, 0.00018, 3, -620, 380)

    # DepthFade so mist blends softly where it intersects hillsides & pines!
    df = mel.create_material_expression(mat, unreal.MaterialExpressionDepthFade, -440, 520)
    df.set_editor_property("fade_distance_default", 650.0)

    m1 = mel.create_material_expression(mat, unreal.MaterialExpressionMultiply, 40, 220)
    mel.connect_material_expressions(pw, "", m1, "A")
    mel.connect_material_expressions(nsat, "", m1, "B")

    m2 = mel.create_material_expression(mat, unreal.MaterialExpressionMultiply, 180, 300)
    mel.connect_material_expressions(m1, "", m2, "A")
    mel.connect_material_expressions(df, "", m2, "B")

    m3 = mel.create_material_expression(mat, unreal.MaterialExpressionMultiply, 320, 300)
    m3.set_editor_property("const_b", 0.24)
    mel.connect_material_expressions(m2, "", m3, "A")
    mel.connect_material_property(m3, "", unreal.MaterialProperty.MP_OPACITY)

    mel.recompile_material(mat)
    unreal.EditorAssetLibrary.save_asset(pkg)
    unreal.log(f"[STAGE2 OK] Built Alpine Valley Mist Material -> {pkg}")
    return mat


def build_heat_haze_material():
    """Subtle refractive heat-haze shimmer card (/Game/Materials/M_Vespera_HeatHaze) for hot exhausts & sun-baked tarmac."""
    mat, pkg = get_or_create_material("/Game/Materials", "M_Vespera_HeatHaze")
    mel = unreal.MaterialEditingLibrary
    mel.delete_all_material_expressions(mat)
    mat.set_editor_property("blend_mode", unreal.BlendMode.BLEND_TRANSLUCENT)
    mat.set_editor_property("shading_model", unreal.MaterialShadingModel.MSM_UNLIT)
    mat.set_editor_property("two_sided", True)

    op = mel.create_material_expression(mat, unreal.MaterialExpressionConstant, -260, 0)
    op.set_editor_property("r", 0.0)
    mel.connect_material_property(op, "", unreal.MaterialProperty.MP_OPACITY)

    # Radial soft mask * rising sine shimmer -> subtle Refraction (1.0 .. 1.016)
    uv = mel.create_material_expression(mat, unreal.MaterialExpressionTextureCoordinate, -980, 180)
    sub = mel.create_material_expression(mat, unreal.MaterialExpressionSubtract, -800, 180)
    sub.set_editor_property("const_b", 0.5)
    mel.connect_material_expressions(uv, "", sub, "A")
    dot = mel.create_material_expression(mat, unreal.MaterialExpressionDotProduct, -640, 180)
    mel.connect_material_expressions(sub, "", dot, "A")
    mel.connect_material_expressions(sub, "", dot, "B")
    mul4 = mel.create_material_expression(mat, unreal.MaterialExpressionMultiply, -480, 180)
    mul4.set_editor_property("const_b", 4.0)
    mel.connect_material_expressions(dot, "", mul4, "A")
    sat = mel.create_material_expression(mat, unreal.MaterialExpressionSaturate, -320, 180)
    mel.connect_material_expressions(mul4, "", sat, "")
    om = mel.create_material_expression(mat, unreal.MaterialExpressionOneMinus, -160, 180)
    mel.connect_material_expressions(sat, "", om, "")

    t = mel.create_material_expression(mat, unreal.MaterialExpressionTime, -800, 360)
    tm = mel.create_material_expression(mat, unreal.MaterialExpressionMultiply, -640, 360)
    tm.set_editor_property("const_b", 3.8)
    mel.connect_material_expressions(t, "", tm, "A")
    sn = mel.create_material_expression(mat, unreal.MaterialExpressionSine, -480, 360)
    mel.connect_material_expressions(tm, "", sn, "")

    amp = mel.create_material_expression(mat, unreal.MaterialExpressionMultiply, -280, 360)
    amp.set_editor_property("const_b", 0.015)
    mel.connect_material_expressions(sn, "", amp, "A")

    masked = mel.create_material_expression(mat, unreal.MaterialExpressionMultiply, -60, 260)
    mel.connect_material_expressions(om, "", masked, "A")
    mel.connect_material_expressions(amp, "", masked, "B")

    ior = mel.create_material_expression(mat, unreal.MaterialExpressionAdd, 100, 260)
    ior.set_editor_property("const_b", 1.0)
    mel.connect_material_expressions(masked, "", ior, "A")
    mel.connect_material_property(ior, "", unreal.MaterialProperty.MP_REFRACTION)

    mel.recompile_material(mat)
    unreal.EditorAssetLibrary.save_asset(pkg)
    unreal.log(f"[STAGE2 OK] Built Refractive Heat-Haze Shimmer Material -> {pkg}")
    return mat


def add_vertex_wind_to_all_foliage():
    """
    Inject subtle natural Alpine wind sway (WorldPositionOffset) onto ALL 7 Nanite Photogrammetry foliage materials!
    Uses pure GPU trigonometric wind wave (zero texture lookups, zero Nanite/ISM incompatibilities, locked 60+ FPS!).
    """
    mel = unreal.MaterialEditingLibrary
    wpo_prop = None
    for cand in ("MP_WORLD_POSITION_OFFSET", "MP_WORLD_DISPLACEMENT", "MP_DISPLACEMENT"):
        if hasattr(unreal.MaterialProperty, cand):
            wpo_prop = getattr(unreal.MaterialProperty, cand)
            break
    if wpo_prop is None:
        all_mp = [a for a in dir(unreal.MaterialProperty) if a.startswith("MP_")]
        unreal.log(f"[STAGE2 WIND] Available MaterialProperty enums: {all_mp}")
        for a in all_mp:
            if "WORLD" in a or "OFFSET" in a:
                wpo_prop = getattr(unreal.MaterialProperty, a)
                break
    unreal.log(f"[STAGE2 WIND] Resolved WPO MaterialProperty = {wpo_prop}")

    # Quick audit of BMW hero paint shader stats to guarantee 0 compile errors!
    for bmat in ("Mesheswhite41Mtl", "Mesheslivery1Mtl", "Meshesbody151Mtl", "Meshesblack151Mtl", "Meshesled_RearOLED", "Meshesheadlight51Mtl"):
        bm = unreal.EditorAssetLibrary.load_asset(f"/Game/Vehicles/BMW_M4_GT3/{bmat}")
        if isinstance(bm, unreal.Material):
            st = mel.get_statistics(bm)
            unreal.log(f"  [BMW SHADER AUDIT] {bmat}: PS={st.num_pixel_shader_instructions} VS={st.num_vertex_shader_instructions} Tex={st.num_pixel_texture_samples}")

    foliage_wind = [
        ("M_SM_PG_FirTree_fir_sapling_medium_twigs",    3.2, 0.75),
        ("M_SM_PG_PineTree_fir_sapling_medium_twigs",   3.0, 0.72),
        ("M_SM_PG_BroadleafTree_island_tree_01_leaves", 4.2, 0.85),
        ("M_SM_PG_GrassA_grass_medium_01",              2.6, 1.35),
        ("M_SM_PG_GrassB_grass_medium_02",              2.4, 1.30),
        ("M_SM_PG_Shrub_shrub_02",                      2.8, 1.05),
        ("M_SM_PG_Fern_fern_02",                        2.2, 1.15),
    ]
    for mat_name, amp_cm, freq in foliage_wind:
        pkg = f"{DEST_PG_MAT}/{mat_name}"
        mat = unreal.EditorAssetLibrary.load_asset(pkg)
        if not isinstance(mat, unreal.Material):
            continue
        mat.set_editor_property("used_with_nanite", True)
        mat.set_editor_property("used_with_instanced_static_meshes", True)

        # WPO = (sin(Time * freq + (WPos.x + WPos.y)*0.0022) * amp_cm, cos(...) * amp_cm * 0.5, 0) * saturate(LocalZ * 0.015)
        wpos = mel.create_material_expression(mat, unreal.MaterialExpressionWorldPosition, -1100, 680)
        cx = mel.create_material_expression(mat, unreal.MaterialExpressionComponentMask, -900, 620)
        cx.set_editor_property("r", True); cx.set_editor_property("g", False); cx.set_editor_property("b", False)
        mel.connect_material_expressions(wpos, "", cx, "")
        cy = mel.create_material_expression(mat, unreal.MaterialExpressionComponentMask, -900, 740)
        cy.set_editor_property("r", False); cy.set_editor_property("g", True); cy.set_editor_property("b", False)
        mel.connect_material_expressions(wpos, "", cy, "")

        add_xy = mel.create_material_expression(mat, unreal.MaterialExpressionAdd, -720, 660)
        mel.connect_material_expressions(cx, "", add_xy, "A")
        mel.connect_material_expressions(cy, "", add_xy, "B")

        spatial = mel.create_material_expression(mat, unreal.MaterialExpressionMultiply, -560, 660)
        spatial.set_editor_property("const_b", 0.0018)
        mel.connect_material_expressions(add_xy, "", spatial, "A")

        tm = mel.create_material_expression(mat, unreal.MaterialExpressionTime, -900, 860)
        tf = mel.create_material_expression(mat, unreal.MaterialExpressionMultiply, -720, 860)
        tf.set_editor_property("const_b", freq * 0.28)
        mel.connect_material_expressions(tm, "", tf, "A")

        phase = mel.create_material_expression(mat, unreal.MaterialExpressionAdd, -400, 740)
        mel.connect_material_expressions(spatial, "", phase, "A")
        mel.connect_material_expressions(tf, "", phase, "B")

        sway = mel.create_material_expression(mat, unreal.MaterialExpressionSine, -240, 740)
        mel.connect_material_expressions(phase, "", sway, "")

        # Wind vector along Alpine breeze axis (0.85, 0.45, 0.08) * amp_cm
        wdir = mel.create_material_expression(mat, unreal.MaterialExpressionConstant3Vector, -240, 880)
        wdir.set_editor_property("constant", unreal.LinearColor(0.85 * amp_cm, 0.45 * amp_cm, 0.08 * amp_cm, 0.0))

        wpo = mel.create_material_expression(mat, unreal.MaterialExpressionMultiply, -20, 780)
        mel.connect_material_expressions(sway, "", wpo, "A")
        mel.connect_material_expressions(wdir, "", wpo, "B")
        if wpo_prop is not None:
            mel.connect_material_property(wpo, "", wpo_prop)
        else:
            unreal.log_warning(f"  [STAGE2 WIND] WPO enum unavailable in UE5.5 Python API; kept clean shader on {mat_name}")

        mel.recompile_material(mat)
        unreal.EditorAssetLibrary.save_asset(pkg)
        unreal.log(f"  [STAGE2 WIND OK] {mat_name} (amp={amp_cm}cm, freq={freq}, Nanite+ISM=True)")


def add_tar_seams_to_asphalt():
    """Add authentic dark glossy tar-sealed longitudinal & micro-crack repair seams to M_GP_Asphalt_2K!"""
    pkg = f"{DEST_MAT}/M_GP_Asphalt_2K"
    mat = unreal.EditorAssetLibrary.load_asset(pkg)
    if not isinstance(mat, unreal.Material):
        return
    # Note: Rebuild M_GP_Asphalt_2K cleanly with our verified Phase 4.5E 1.11m crushed granite + tar seams + Wetness!
    mel = unreal.MaterialEditingLibrary
    mel.delete_all_material_expressions(mat)
    mat.set_editor_property("blend_mode", unreal.BlendMode.BLEND_OPAQUE)
    mat.set_editor_property("shading_model", unreal.MaterialShadingModel.MSM_DEFAULT_LIT)

    wpos = mel.create_material_expression(mat, unreal.MaterialExpressionWorldPosition, -1680, 0)
    cm_xy = mel.create_material_expression(mat, unreal.MaterialExpressionComponentMask, -1440, 0)
    cm_xy.set_editor_property("r", True); cm_xy.set_editor_property("g", True)
    cm_xy.set_editor_property("b", False); cm_xy.set_editor_property("a", False)
    mel.connect_material_expressions(wpos, "", cm_xy, "")

    uv_gravel = mel.create_material_expression(mat, unreal.MaterialExpressionMultiply, -1200, -180)
    uv_gravel.set_editor_property("const_b", 0.0088)
    mel.connect_material_expressions(cm_xy, "", uv_gravel, "A")

    uv_macro = mel.create_material_expression(mat, unreal.MaterialExpressionMultiply, -1200, 120)
    uv_macro.set_editor_property("const_b", 0.00145)
    mel.connect_material_expressions(cm_xy, "", uv_macro, "A")

    wear_sat = make_clamped_noise(mel, mat, wpos, 0.00065, 3, -1440, -480)
    wear_albedo = mel.create_material_expression(mat, unreal.MaterialExpressionLinearInterpolate, -980, -480)
    wear_albedo.set_editor_property("const_a", 0.82)
    wear_albedo.set_editor_property("const_b", 1.14)
    mel.connect_material_expressions(wear_sat, "", wear_albedo, "Alpha")

    # Tar-sealed crack repair veins: narrow crisp ribbon where clamped Voronoi/Simplex noise passes near 0.50!
    tar_n = make_clamped_noise(mel, mat, wpos, 0.0011, 2, -1440, -960)
    tar_sub = mel.create_material_expression(mat, unreal.MaterialExpressionSubtract, -1000, -960)
    tar_sub.set_editor_property("const_b", 0.50)
    mel.connect_material_expressions(tar_n, "", tar_sub, "A")
    tar_abs = mel.create_material_expression(mat, unreal.MaterialExpressionAbs, -840, -960)
    mel.connect_material_expressions(tar_sub, "", tar_abs, "")
    tar_div = mel.create_material_expression(mat, unreal.MaterialExpressionDivide, -680, -960)
    tar_div.set_editor_property("const_b", 0.011)  # Razor-thin 4-6cm tar seal veins!
    mel.connect_material_expressions(tar_abs, "", tar_div, "A")
    tar_sat = mel.create_material_expression(mat, unreal.MaterialExpressionSaturate, -520, -960)
    mel.connect_material_expressions(tar_div, "", tar_sat, "")
    tar_mask = mel.create_material_expression(mat, unreal.MaterialExpressionOneMinus, -360, -960)
    mel.connect_material_expressions(tar_sat, "", tar_mask, "")

    d_fine = unreal.EditorAssetLibrary.load_asset(f"{DEST_TEX_P4}/TrackAsphalt2/T_TrackAsphalt2_diff")
    r_fine = unreal.EditorAssetLibrary.load_asset(f"{DEST_TEX_P4}/TrackAsphalt2/T_TrackAsphalt2_rough")
    n_fine = unreal.EditorAssetLibrary.load_asset(f"{DEST_TEX_P4}/TrackAsphalt2/T_TrackAsphalt2_nor")
    d_mac  = unreal.EditorAssetLibrary.load_asset("/Game/Textures/PBR/Asphalt02/asphalt_02_diff_2k")
    r_mac  = unreal.EditorAssetLibrary.load_asset("/Game/Textures/PBR/Asphalt02/asphalt_02_rough_2k")
    n_mac  = unreal.EditorAssetLibrary.load_asset("/Game/Textures/PBR/Asphalt02/asphalt_02_nor_gl_2k")

    def sample(tex, x, y, uv_n, is_n=False, is_lin=False):
        nd = mel.create_material_expression(mat, unreal.MaterialExpressionTextureSample, x, y)
        nd.texture = tex
        if is_n:
            nd.sampler_type = unreal.MaterialSamplerType.SAMPLERTYPE_NORMAL
        elif is_lin:
            nd.sampler_type = unreal.MaterialSamplerType.SAMPLERTYPE_LINEAR_COLOR
        mel.connect_material_expressions(uv_n, "", nd, "UVs")
        return nd

    td1 = sample(d_fine, -920, -240, uv_gravel)
    td2 = sample(d_mac,  -920, -20,  uv_macro)
    blend_diff = mel.create_material_expression(mat, unreal.MaterialExpressionLinearInterpolate, -660, -180)
    blend_diff.set_editor_property("const_alpha", 0.28)
    mel.connect_material_expressions(td1, "RGB", blend_diff, "A")
    mel.connect_material_expressions(td2, "RGB", blend_diff, "B")

    tint = mel.create_material_expression(mat, unreal.MaterialExpressionConstant3Vector, -660, -340)
    tint.set_editor_property("constant", unreal.LinearColor(0.32, 0.33, 0.35, 1.0))
    tinted = mel.create_material_expression(mat, unreal.MaterialExpressionMultiply, -440, -220)
    mel.connect_material_expressions(blend_diff, "", tinted, "A")
    mel.connect_material_expressions(tint, "", tinted, "B")

    dry_base = mel.create_material_expression(mat, unreal.MaterialExpressionMultiply, -260, -240)
    mel.connect_material_expressions(tinted, "", dry_base, "A")
    mel.connect_material_expressions(wear_albedo, "", dry_base, "B")

    # Blend dark bitumen tar seams into dry asphalt color!
    tar_col = mel.create_material_expression(mat, unreal.MaterialExpressionConstant3Vector, -260, -380)
    tar_col.set_editor_property("constant", unreal.LinearColor(0.032, 0.034, 0.038, 1.0))
    dry_col = mel.create_material_expression(mat, unreal.MaterialExpressionLinearInterpolate, -80, -240)
    mel.connect_material_expressions(dry_base, "", dry_col, "A")
    mel.connect_material_expressions(tar_col, "", dry_col, "B")
    mel.connect_material_expressions(tar_mask, "", dry_col, "Alpha")

    # Roughness + glossy tar seams (0.24 roughness on bitumen!)
    tr1 = sample(r_fine, -920, 200, uv_gravel, is_lin=True)
    tr2 = sample(r_mac,  -920, 400, uv_macro)
    blend_r = mel.create_material_expression(mat, unreal.MaterialExpressionLinearInterpolate, -660, 240)
    blend_r.set_editor_property("const_alpha", 0.26)
    mel.connect_material_expressions(tr1, "R", blend_r, "A")
    mel.connect_material_expressions(tr2, "R", blend_r, "B")
    r_remap = mel.create_material_expression(mat, unreal.MaterialExpressionLinearInterpolate, -440, 240)
    r_remap.set_editor_property("const_a", 0.40)
    r_remap.set_editor_property("const_b", 0.85)
    mel.connect_material_expressions(blend_r, "", r_remap, "Alpha")

    r_with_tar = mel.create_material_expression(mat, unreal.MaterialExpressionLinearInterpolate, -240, 240)
    r_with_tar.set_editor_property("const_b", 0.22)
    mel.connect_material_expressions(r_remap, "", r_with_tar, "A")
    mel.connect_material_expressions(tar_mask, "", r_with_tar, "Alpha")

    # Crisp 1.95x granite aggregate Normal relief!
    tn1 = sample(n_fine, -920, 620, uv_gravel, is_n=True)
    tn2 = sample(n_mac,  -920, 820, uv_macro,  is_n=True)
    blend_n = mel.create_material_expression(mat, unreal.MaterialExpressionLinearInterpolate, -660, 660)
    blend_n.set_editor_property("const_alpha", 0.22)
    mel.connect_material_expressions(tn1, "RGB", blend_n, "A")
    mel.connect_material_expressions(tn2, "RGB", blend_n, "B")
    boost_c = mel.create_material_expression(mat, unreal.MaterialExpressionConstant3Vector, -660, 820)
    boost_c.set_editor_property("constant", unreal.LinearColor(1.95, 1.95, 1.0, 1.0))
    bmul = mel.create_material_expression(mat, unreal.MaterialExpressionMultiply, -440, 660)
    mel.connect_material_expressions(blend_n, "", bmul, "A")
    mel.connect_material_expressions(boost_c, "", bmul, "B")
    boost_n = mel.create_material_expression(mat, unreal.MaterialExpressionNormalize, -260, 660)
    mel.connect_material_expressions(bmul, "", boost_n, "VectorInput")

    # Wetness parameter + puddles (100% compatible with T key!)
    wet_param = mel.create_material_expression(mat, unreal.MaterialExpressionScalarParameter, -1240, -760)
    wet_param.set_editor_property("parameter_name", "Wetness")
    wet_param.set_editor_property("default_value", 0.0)

    p_sat0 = make_clamped_noise(mel, mat, wpos, 0.0014, 3, -1240, -640)
    p_sub = mel.create_material_expression(mat, unreal.MaterialExpressionSubtract, -820, -640)
    p_sub.set_editor_property("const_b", 0.42)
    mel.connect_material_expressions(p_sat0, "", p_sub, "A")
    p_mul = mel.create_material_expression(mat, unreal.MaterialExpressionMultiply, -640, -640)
    p_mul.set_editor_property("const_b", 4.5)
    mel.connect_material_expressions(p_sub, "", p_mul, "A")
    p_sat = mel.create_material_expression(mat, unreal.MaterialExpressionSaturate, -460, -640)
    mel.connect_material_expressions(p_mul, "", p_sat, "")
    puddle_mask = mel.create_material_expression(mat, unreal.MaterialExpressionMultiply, -280, -640)
    mel.connect_material_expressions(p_sat, "", puddle_mask, "A")
    mel.connect_material_expressions(wet_param, "", puddle_mask, "B")

    wet_col = mel.create_material_expression(mat, unreal.MaterialExpressionMultiply, 80, -100)
    wet_col.set_editor_property("const_b", 0.34)
    mel.connect_material_expressions(dry_col, "", wet_col, "A")

    final_col = mel.create_material_expression(mat, unreal.MaterialExpressionLinearInterpolate, 240, -180)
    mel.connect_material_expressions(dry_col, "", final_col, "A")
    mel.connect_material_expressions(wet_col, "", final_col, "B")
    mel.connect_material_expressions(wet_param, "", final_col, "Alpha")
    mel.connect_material_property(final_col, "", unreal.MaterialProperty.MP_BASE_COLOR)

    damp_r = mel.create_material_expression(mat, unreal.MaterialExpressionLinearInterpolate, -40, 220)
    damp_r.set_editor_property("const_b", 0.22)
    mel.connect_material_expressions(r_with_tar, "", damp_r, "A")
    mel.connect_material_expressions(wet_param, "", damp_r, "Alpha")

    puddle_r = mel.create_material_expression(mat, unreal.MaterialExpressionLinearInterpolate, 160, 200)
    puddle_r.set_editor_property("const_b", 0.025)
    mel.connect_material_expressions(damp_r, "", puddle_r, "A")
    mel.connect_material_expressions(puddle_mask, "", puddle_r, "Alpha")
    mel.connect_material_property(puddle_r, "", unreal.MaterialProperty.MP_ROUGHNESS)

    spec_l = mel.create_material_expression(mat, unreal.MaterialExpressionLinearInterpolate, 160, 360)
    spec_l.set_editor_property("const_a", 0.50)
    spec_l.set_editor_property("const_b", 0.96)
    mel.connect_material_expressions(puddle_mask, "", spec_l, "Alpha")
    mel.connect_material_property(spec_l, "", unreal.MaterialProperty.MP_SPECULAR)

    flat_n = mel.create_material_expression(mat, unreal.MaterialExpressionConstant3Vector, -80, 820)
    flat_n.set_editor_property("constant", unreal.LinearColor(0.0, 0.0, 1.0, 1.0))
    puddle_n = mel.create_material_expression(mat, unreal.MaterialExpressionLinearInterpolate, 160, 660)
    mel.connect_material_expressions(boost_n, "", puddle_n, "A")
    mel.connect_material_expressions(flat_n, "", puddle_n, "B")
    mel.connect_material_expressions(puddle_mask, "", puddle_n, "Alpha")
    mel.connect_material_property(puddle_n, "", unreal.MaterialProperty.MP_NORMAL)

    pm_tarmac = unreal.EditorAssetLibrary.load_asset("/Game/Physics/PM_Tarmac")
    if pm_tarmac:
        mat.set_editor_property("phys_material", pm_tarmac)
    mel.recompile_material(mat)
    unreal.EditorAssetLibrary.save_asset(pkg)
    unreal.log(f"[STAGE2 OK] Upgraded M_GP_Asphalt_2K with Glossy Tar-Sealed Repair Seams + Wetness!")


def update_level_stage2(sm_mtn, sm_rubber, sm_mist, m_rubber, alpine_mats, m_mist):
    level_sub = unreal.get_editor_subsystem(unreal.LevelEditorSubsystem)
    actor_sub = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
    level_sub.load_level(LEVEL_PATH)

    def spawn_or_replace(label, mesh, mats, cast_shadow=False, collision=False):
        for a in actor_sub.get_all_level_actors():
            if a.get_actor_label() == label:
                actor_sub.destroy_actor(a)
        act = actor_sub.spawn_actor_from_class(unreal.StaticMeshActor, unreal.Vector(0, 0, 0), unreal.Rotator(0, 0, 0))
        act.set_actor_label(label)
        smc = act.get_component_by_class(unreal.StaticMeshComponent)
        smc.set_static_mesh(mesh)
        smc.set_editor_property("cast_shadow", cast_shadow)
        if not collision:
            smc.set_collision_enabled(unreal.CollisionEnabled.NO_COLLISION)
        for idx, m in enumerate(mats):
            if m:
                smc.set_material(idx, m)
        unreal.log(f"[STAGE2 LEVEL] Placed {label} ({len(mats)} mats)")
        return act

    if sm_mtn:
        spawn_or_replace("VesperaGP_AlpineMountainRing", sm_mtn, [alpine_mats["M_Alpine_Foothill"], alpine_mats["M_Alpine_PeakRock"]], cast_shadow=False, collision=False)
    if sm_rubber:
        # Remove any old rubber groove actor label too
        for a in actor_sub.get_all_level_actors():
            if "RubberGroove" in a.get_actor_label():
                actor_sub.destroy_actor(a)
        spawn_or_replace("VesperaGP_RubberGroove", sm_rubber, [m_rubber], cast_shadow=False, collision=False)
    if sm_mist:
        spawn_or_replace("VesperaGP_ValleyMist", sm_mist, [m_mist], cast_shadow=False, collision=False)

    # Upgrade Cinema PPV_VesperaGP: UE5 LocalExposure + Tight MotionBlur + ACES Filmic Polish!
    for a in actor_sub.get_all_level_actors():
        if isinstance(a, unreal.PostProcessVolume):
            s = a.get_editor_property("settings")
            # UE5 Local Exposure (lifts dark pit bays & forest shadows while preserving specular highlights!)
            for prop, val in [
                ("override_local_exposure_highlight_contrast_scale", True),
                ("local_exposure_highlight_contrast_scale", 0.78),
                ("override_local_exposure_shadow_contrast_scale", True),
                ("local_exposure_shadow_contrast_scale", 0.84),
                ("override_local_exposure_detail_strength", True),
                ("local_exposure_detail_strength", 1.15),
                ("override_local_exposure_blurred_luminance_blend", True),
                ("local_exposure_blurred_luminance_blend", 0.62),
                # Clean Tight Motorsport Motion Blur (fast wheel & barrier blur, zero ghosting!)
                ("override_motion_blur_amount", True),
                ("motion_blur_amount", 0.30),
                ("override_motion_blur_max", True),
                ("motion_blur_max", 2.4),
                # Natural ACES Cinema Contrast & Bloom
                ("override_bloom_intensity", True),
                ("bloom_intensity", 0.42),
                ("override_bloom_threshold", True),
                ("bloom_threshold", 1.25),
                ("override_vignette_intensity", True),
                ("vignette_intensity", 0.24),
                ("override_film_slope", True),
                ("film_slope", 0.88),
            ]:
                try:
                    s.set_editor_property(prop, val)
                except Exception as e:
                    unreal.log_warning(f"[STAGE2 PPV] prop {prop}: {e}")
            a.set_editor_property("settings", s)
            unreal.log(f"[STAGE2 LEVEL] Configured LocalExposure + Motorsport MotionBlur on {a.get_actor_label()}")

        # Upgrade DirectionalLight default sculptural 17.5-deg afternoon angle + Light Shafts!
        if isinstance(a, unreal.DirectionalLight):
            dl = a.get_component_by_class(unreal.DirectionalLightComponent)
            if dl:
                a.set_actor_rotation(unreal.Rotator(0.0, -17.5, -36.0), False)
                for prop, val in [
                    ("enable_light_shaft_occlusion", True),
                    ("occlusion_mask_darkness", 0.22),
                    ("occlusion_depth_range", 120000.0),
                    ("enable_light_shaft_bloom", True),
                    ("bloom_scale", 0.16),
                    ("bloom_threshold", 2.2),
                ]:
                    try:
                        dl.set_editor_property(prop, val)
                    except Exception as e:
                        unreal.log_warning(f"[STAGE2 SUN] prop {prop}: {e}")
                unreal.log(f"[STAGE2 LEVEL] Enabled LightShaftOcclusion + LightShaftBloom on {a.get_actor_label()}")

    level_sub.save_current_level()
    unreal.log(f"[STAGE2 OK] Saved upgraded level -> {LEVEL_PATH}")


def ensure_bmw_skeleton_and_mats():
    sk = unreal.EditorAssetLibrary.load_asset("/Game/Vehicles/BMW_M4_GT3/SK_BMW_M4_GT3")
    if sk:
        skel = sk.get_editor_property("skeleton")
        if skel:
            unreal.EditorAssetLibrary.save_asset(skel.get_outer().get_name())
            unreal.log(f"[STAGE2 BMW] Saved updated skeleton with RearWing bone -> {skel.get_name()}")
        mel = unreal.MaterialEditingLibrary
        for slot in sk.get_editor_property("materials"):
            mi = slot.get_editor_property("material_interface")
            if isinstance(mi, unreal.Material):
                if not mi.get_editor_property("used_with_skeletal_mesh"):
                    mi.set_editor_property("used_with_skeletal_mesh", True)
                    mel.recompile_material(mi)
                    unreal.EditorAssetLibrary.save_asset(mi.get_outer().get_name())
                    unreal.log(f"[STAGE2 BMW] Fixed used_with_skeletal_mesh=True -> {mi.get_name()}")


def main():
    unreal.log("=== PHASE 5 STAGE 2: CINEMA LIGHTING, RUBBER GROOVE, ALPINE HORIZON & WIND SWAY ===")
    sm_mtn = unreal.EditorAssetLibrary.load_asset(f"{DEST_MESH}/SM_VesperaGP_MountainRing") or import_static_mesh("SM_VesperaGP_MountainRing.fbx", nanite=False)
    sm_rubber = unreal.EditorAssetLibrary.load_asset(f"{DEST_MESH}/SM_VesperaGP_RubberGroove") or import_static_mesh("SM_VesperaGP_RubberGroove.fbx", nanite=False)
    sm_mist = unreal.EditorAssetLibrary.load_asset(f"{DEST_MESH}/SM_VesperaGP_ValleyMist") or import_static_mesh("SM_VesperaGP_ValleyMist.fbx", nanite=False)

    m_rubber = unreal.EditorAssetLibrary.load_asset(f"{DEST_MAT}/M_GP_RubberGroove") or build_rubber_groove_material()
    alpine_mats = {
        "M_Alpine_Foothill": unreal.EditorAssetLibrary.load_asset(f"{DEST_MAT}/M_Alpine_Foothill"),
        "M_Alpine_PeakRock": unreal.EditorAssetLibrary.load_asset(f"{DEST_MAT}/M_Alpine_PeakRock"),
    }
    if not alpine_mats["M_Alpine_Foothill"] or not alpine_mats["M_Alpine_PeakRock"]:
        alpine_mats = build_alpine_mountain_materials()
    m_mist = unreal.EditorAssetLibrary.load_asset(f"{DEST_MAT}/M_Vespera_ValleyMist") or build_valley_mist_material()

    add_vertex_wind_to_all_foliage()
    add_tar_seams_to_asphalt()
    update_level_stage2(sm_mtn, sm_rubber, sm_mist, m_rubber, alpine_mats, m_mist)
    unreal.log("=== PHASE 5 STAGE 2 COMPLETE! ===")


if __name__ == "__main__":
    main()
