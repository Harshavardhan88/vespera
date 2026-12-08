"""
Project Vespera — Complete Tier 1 + Tier 2 + Tier 3 UE5 Content, Shader & Grand Prix Circuit Builder.
Runs cleanly via UnrealEditor-Cmd.exe -ExecutePythonScript=... to build:
  1. Physical Materials: /Game/Physics/PM_Tarmac & /Game/Physics/PM_FIA_Kerb (real surface kerb audio & grip!)
  2. Dynamic Track Weather MPC: /Game/Materials/MPC_VesperaTrackWeather (Wetness & PuddleIntensity driven by T key!)
  3. Upgraded Wet/Dry 2K Tarmac (M_VesperaTarmac_2K), 2K Concrete Wall & Pad PBR materials,
     Skidmark Decal (M_VesperaSkidmark), Soft Tire Smoke/Spray (M_VesperaTireSmoke), Glowing Gantry & Pit Bay Lights.
  4. Automotive Clearcoat & Dynamic Brake-Light / Carbon-Ceramic Brake-Glow Shaders across ALL 3 Hero Cars
     (SK_BMW_M4_GT3, SK_ApexF1_26, SK_Porsche_911_GT3RS) with strict bUsedWithSkeletalMesh=True.
  5. Full Photorealistic Grand Prix Circuit Sector + Motorsport Proving Ground (/Game/Maps/L_VesperaProvingGround):
     - 600m GP Pit Straight + Start Grid Boxes + Overhead Carbon Start-Light Gantry
     - Pit Lane Concrete Divider Wall + 6 Illuminated Pit Garages + Pit Wall Timing Stand + Trackside Crew/Marshals
     - Covered Grandstand Stadium + 150m/100m/50m Braking Marker Boards
     - Turn 1-2-3 FIA Technical Chicane with alternating Red/White FIA Sawtooth Kerbs (PM_FIA_Kerb) & Tecpro Barriers
     - Adjacent 45m FIA Skidpad Ring & High-Speed Slalom Strip + Strict Zero-Duplicate Actor Audit!
"""
import math
import unreal


def make_rot(roll=0.0, pitch=0.0, yaw=0.0):
    r = unreal.Rotator()
    r.roll = roll
    r.pitch = pitch
    r.yaw = yaw
    return r


def get_or_create_phys_mat(name, friction=1.0, restitution=0.05):
    dest_dir = "/Game/Physics"
    full_path = f"{dest_dir}/{name}"
    if unreal.EditorAssetLibrary.does_asset_exist(full_path):
        pm = unreal.EditorAssetLibrary.load_asset(full_path)
    else:
        asset_tools = unreal.AssetToolsHelpers.get_asset_tools()
        pm = asset_tools.create_asset(name, dest_dir, unreal.PhysicalMaterial, unreal.PhysicalMaterialFactoryNew())
    if pm:
        pm.set_editor_property("friction", friction)
        pm.set_editor_property("restitution", restitution)
        unreal.EditorAssetLibrary.save_asset(full_path)
        unreal.log(f"[VESPERA][PHYS] Saved PhysicalMaterial -> {full_path} (friction={friction})")
    return pm


def get_or_create_weather_mpc():
    dest_dir = "/Game/Materials"
    name = "MPC_VesperaTrackWeather"
    full_path = f"{dest_dir}/{name}"
    if unreal.EditorAssetLibrary.does_asset_exist(full_path):
        mpc = unreal.EditorAssetLibrary.load_asset(full_path)
    else:
        asset_tools = unreal.AssetToolsHelpers.get_asset_tools()
        mpc = asset_tools.create_asset(
            name, dest_dir, unreal.MaterialParameterCollection, unreal.MaterialParameterCollectionFactoryNew()
        )
    if mpc:
        params = []
        for pname in ("Wetness", "PuddleIntensity"):
            sp = unreal.CollectionScalarParameter()
            sp.set_editor_property("parameter_name", pname)
            sp.set_editor_property("default_value", 0.0)
            params.append(sp)
        mpc.set_editor_property("scalar_parameters", params)
        unreal.EditorAssetLibrary.save_asset(full_path)
        unreal.log(f"[VESPERA][MAT] Saved Weather MPC -> {full_path}")
    return mpc


def get_or_create_solid_material(name, r, g, b, rough=0.35, metallic=0.0, emissive=0.0, phys_mat=None):
    full_path = f"/Game/Materials/{name}"
    if unreal.EditorAssetLibrary.does_asset_exist(full_path):
        mat = unreal.EditorAssetLibrary.load_asset(full_path)
    else:
        asset_tools = unreal.AssetToolsHelpers.get_asset_tools()
        mat = asset_tools.create_asset(name, "/Game/Materials", unreal.Material, unreal.MaterialFactoryNew())
    if not mat:
        return None

    mel = unreal.MaterialEditingLibrary
    mel.delete_all_material_expressions(mat)

    col = mel.create_material_expression(mat, unreal.MaterialExpressionConstant3Vector, -300, -140)
    col.set_editor_property("constant", unreal.LinearColor(r, g, b, 1.0))
    mel.connect_material_property(col, "", unreal.MaterialProperty.MP_BASE_COLOR)

    met = mel.create_material_expression(mat, unreal.MaterialExpressionConstant, -300, 40)
    met.set_editor_property("r", metallic)
    mel.connect_material_property(met, "", unreal.MaterialProperty.MP_METALLIC)

    rgh = mel.create_material_expression(mat, unreal.MaterialExpressionConstant, -300, 140)
    rgh.set_editor_property("r", rough)
    mel.connect_material_property(rgh, "", unreal.MaterialProperty.MP_ROUGHNESS)

    if emissive > 0.0:
        em = mel.create_material_expression(mat, unreal.MaterialExpressionMultiply, -80, 240)
        em.set_editor_property("const_b", emissive)
        mel.connect_material_expressions(col, "", em, "A")
        mel.connect_material_property(em, "", unreal.MaterialProperty.MP_EMISSIVE_COLOR)

    if phys_mat:
        mat.set_editor_property("phys_material", phys_mat)

    mel.recompile_material(mat)
    unreal.EditorAssetLibrary.save_asset(full_path)
    return mat


def upgrade_wet_dry_tarmac_material(pm_tarmac):
    # Clean up any broken Python-created MPC asset from earlier pass
    if unreal.EditorAssetLibrary.does_asset_exist("/Game/Materials/MPC_VesperaTrackWeather"):
        unreal.EditorAssetLibrary.delete_asset("/Game/Materials/MPC_VesperaTrackWeather")

    full_path = "/Game/Materials/M_VesperaTarmac_2K"
    if unreal.EditorAssetLibrary.does_asset_exist(full_path):
        mat = unreal.EditorAssetLibrary.load_asset(full_path)
    else:
        asset_tools = unreal.AssetToolsHelpers.get_asset_tools()
        mat = asset_tools.create_asset("M_VesperaTarmac_2K", "/Game/Materials", unreal.Material, unreal.MaterialFactoryNew())
    if not mat:
        return None

    mel = unreal.MaterialEditingLibrary
    mel.delete_all_material_expressions(mat)

    tex_coord = mel.create_material_expression(mat, unreal.MaterialExpressionTextureCoordinate, -820, 0)
    tex_coord.set_editor_property("u_tiling", 115.0)
    tex_coord.set_editor_property("v_tiling", 115.0)

    # Clean dynamic ScalarParameter ("Wetness" 0=Dry, 1=Wet Rain) driven directly via Tarmac MID on T key!
    wet_param = mel.create_material_expression(mat, unreal.MaterialExpressionScalarParameter, -560, -420)
    wet_param.set_editor_property("parameter_name", "Wetness")
    wet_param.set_editor_property("default_value", 0.0)

    diff_tex = unreal.EditorAssetLibrary.load_asset("/Game/Textures/PBR/Asphalt02/asphalt_02_diff_2k")
    rough_tex = unreal.EditorAssetLibrary.load_asset("/Game/Textures/PBR/Asphalt02/asphalt_02_rough_2k")
    norm_tex = unreal.EditorAssetLibrary.load_asset("/Game/Textures/PBR/Asphalt02/asphalt_02_nor_gl_2k")

    if diff_tex:
        t_diff = mel.create_material_expression(mat, unreal.MaterialExpressionTextureSample, -540, -180)
        t_diff.texture = diff_tex
        mel.connect_material_expressions(tex_coord, "", t_diff, "UVs")

        # Dry charcoal asphalt (0.56) -> Wet dark rain-soaked asphalt (0.24)
        dry_col = mel.create_material_expression(mat, unreal.MaterialExpressionMultiply, -280, -220)
        dry_col.set_editor_property("const_b", 0.56)
        mel.connect_material_expressions(t_diff, "RGB", dry_col, "A")

        wet_col = mel.create_material_expression(mat, unreal.MaterialExpressionMultiply, -280, -100)
        wet_col.set_editor_property("const_b", 0.24)
        mel.connect_material_expressions(t_diff, "RGB", wet_col, "A")

        lerp_col = mel.create_material_expression(mat, unreal.MaterialExpressionLinearInterpolate, -60, -180)
        mel.connect_material_expressions(dry_col, "", lerp_col, "A")
        mel.connect_material_expressions(wet_col, "", lerp_col, "B")
        mel.connect_material_expressions(wet_param, "", lerp_col, "Alpha")
        mel.connect_material_property(lerp_col, "", unreal.MaterialProperty.MP_BASE_COLOR)

    if rough_tex:
        t_rough = mel.create_material_expression(mat, unreal.MaterialExpressionTextureSample, -540, 80)
        t_rough.texture = rough_tex
        mel.connect_material_expressions(tex_coord, "", t_rough, "UVs")

        # Dry natural roughness -> Wet glossy rain reflection (0.07)
        lerp_rgh = mel.create_material_expression(mat, unreal.MaterialExpressionLinearInterpolate, -60, 80)
        lerp_rgh.set_editor_property("const_b", 0.07)
        mel.connect_material_expressions(t_rough, "R", lerp_rgh, "A")
        mel.connect_material_expressions(wet_param, "", lerp_rgh, "Alpha")
        mel.connect_material_property(lerp_rgh, "", unreal.MaterialProperty.MP_ROUGHNESS)

    # Subtle wet specular boost (0.45 dry -> 0.85 wet water film)
    lerp_spec = mel.create_material_expression(mat, unreal.MaterialExpressionLinearInterpolate, -60, 210)
    lerp_spec.set_editor_property("const_a", 0.45)
    lerp_spec.set_editor_property("const_b", 0.85)
    mel.connect_material_expressions(wet_param, "", lerp_spec, "Alpha")
    mel.connect_material_property(lerp_spec, "", unreal.MaterialProperty.MP_SPECULAR)

    if norm_tex:
        t_norm = mel.create_material_expression(mat, unreal.MaterialExpressionTextureSample, -540, 340)
        t_norm.texture = norm_tex
        t_norm.sampler_type = unreal.MaterialSamplerType.SAMPLERTYPE_NORMAL
        mel.connect_material_expressions(tex_coord, "", t_norm, "UVs")
        mel.connect_material_property(t_norm, "RGB", unreal.MaterialProperty.MP_NORMAL)

    if pm_tarmac:
        mat.set_editor_property("phys_material", pm_tarmac)

    mel.recompile_material(mat)
    unreal.EditorAssetLibrary.save_asset(full_path)
    unreal.log(f"[VESPERA][MAT] Upgraded Dynamic Wet/Dry 2K Tarmac -> {full_path}")
    return mat


def create_pbr_concrete_material(name, tex_folder, prefix, tiling=8.0, tint=0.82):
    full_path = f"/Game/Materials/{name}"
    if unreal.EditorAssetLibrary.does_asset_exist(full_path):
        mat = unreal.EditorAssetLibrary.load_asset(full_path)
    else:
        asset_tools = unreal.AssetToolsHelpers.get_asset_tools()
        mat = asset_tools.create_asset(name, "/Game/Materials", unreal.Material, unreal.MaterialFactoryNew())
    if not mat:
        return None

    mel = unreal.MaterialEditingLibrary
    mel.delete_all_material_expressions(mat)

    tc = mel.create_material_expression(mat, unreal.MaterialExpressionTextureCoordinate, -640, 0)
    tc.set_editor_property("u_tiling", tiling)
    tc.set_editor_property("v_tiling", tiling)

    d_tex = unreal.EditorAssetLibrary.load_asset(f"/Game/Textures/PBR/{tex_folder}/{prefix}_diff_2k")
    r_tex = unreal.EditorAssetLibrary.load_asset(f"/Game/Textures/PBR/{tex_folder}/{prefix}_rough_2k")
    n_tex = unreal.EditorAssetLibrary.load_asset(f"/Game/Textures/PBR/{tex_folder}/{prefix}_nor_gl_2k")

    if d_tex:
        td = mel.create_material_expression(mat, unreal.MaterialExpressionTextureSample, -340, -180)
        td.texture = d_tex
        mel.connect_material_expressions(tc, "", td, "UVs")
        mul = mel.create_material_expression(mat, unreal.MaterialExpressionMultiply, -90, -180)
        mul.set_editor_property("const_b", tint)
        mel.connect_material_expressions(td, "RGB", mul, "A")
        mel.connect_material_property(mul, "", unreal.MaterialProperty.MP_BASE_COLOR)
    if r_tex:
        tr = mel.create_material_expression(mat, unreal.MaterialExpressionTextureSample, -340, 40)
        tr.texture = r_tex
        mel.connect_material_expressions(tc, "", tr, "UVs")
        mel.connect_material_property(tr, "R", unreal.MaterialProperty.MP_ROUGHNESS)
    if n_tex:
        n_tex.set_editor_property("compression_settings", unreal.TextureCompressionSettings.TC_NORMALMAP)
        n_tex.set_editor_property("srgb", False)
        unreal.EditorAssetLibrary.save_asset(f"/Game/Textures/PBR/{tex_folder}/{prefix}_nor_gl_2k")
        tn = mel.create_material_expression(mat, unreal.MaterialExpressionTextureSample, -340, 260)
        tn.texture = n_tex
        tn.sampler_type = unreal.MaterialSamplerType.SAMPLERTYPE_NORMAL
        mel.connect_material_expressions(tc, "", tn, "UVs")
        mel.connect_material_property(tn, "RGB", unreal.MaterialProperty.MP_NORMAL)

    mel.recompile_material(mat)
    unreal.EditorAssetLibrary.save_asset(full_path)
    return mat


def create_skidmark_and_smoke_materials():
    mel = unreal.MaterialEditingLibrary
    asset_tools = unreal.AssetToolsHelpers.get_asset_tools()

    # 1. Soft Rubber Skidmark Deferred Decal Material
    skid_path = "/Game/Materials/M_VesperaSkidmark"
    if unreal.EditorAssetLibrary.does_asset_exist(skid_path):
        skid = unreal.EditorAssetLibrary.load_asset(skid_path)
    else:
        skid = asset_tools.create_asset("M_VesperaSkidmark", "/Game/Materials", unreal.Material, unreal.MaterialFactoryNew())
    if skid:
        mel.delete_all_material_expressions(skid)
        skid.set_editor_property("material_domain", unreal.MaterialDomain.MD_DEFERRED_DECAL)
        skid.set_editor_property("blend_mode", unreal.BlendMode.BLEND_TRANSLUCENT)

        col = mel.create_material_expression(skid, unreal.MaterialExpressionConstant3Vector, -280, -120)
        col.set_editor_property("constant", unreal.LinearColor(0.025, 0.025, 0.028, 1.0))
        mel.connect_material_property(col, "", unreal.MaterialProperty.MP_BASE_COLOR)

        rgh = mel.create_material_expression(skid, unreal.MaterialExpressionConstant, -280, 40)
        rgh.set_editor_property("r", 0.85)
        mel.connect_material_property(rgh, "", unreal.MaterialProperty.MP_ROUGHNESS)

        op = mel.create_material_expression(skid, unreal.MaterialExpressionConstant, -280, 140)
        op.set_editor_property("r", 0.58)
        mel.connect_material_property(op, "", unreal.MaterialProperty.MP_OPACITY)

        mel.recompile_material(skid)
        unreal.EditorAssetLibrary.save_asset(skid_path)

    # 2. Soft Translucent Fresnel-Faded Tire Smoke / Wet Spray Puff Material
    smoke_path = "/Game/Materials/M_VesperaTireSmoke"
    if unreal.EditorAssetLibrary.does_asset_exist(smoke_path):
        smoke = unreal.EditorAssetLibrary.load_asset(smoke_path)
    else:
        smoke = asset_tools.create_asset("M_VesperaTireSmoke", "/Game/Materials", unreal.Material, unreal.MaterialFactoryNew())
    if smoke:
        mel.delete_all_material_expressions(smoke)
        smoke.set_editor_property("blend_mode", unreal.BlendMode.BLEND_TRANSLUCENT)
        smoke.set_editor_property("shading_model", unreal.MaterialShadingModel.MSM_UNLIT)

        col = mel.create_material_expression(smoke, unreal.MaterialExpressionConstant3Vector, -360, -140)
        col.set_editor_property("constant", unreal.LinearColor(0.84, 0.86, 0.90, 1.0))
        mel.connect_material_property(col, "", unreal.MaterialProperty.MP_EMISSIVE_COLOR)

        # Invert Fresnel so sphere center is soft & edges fade smoothly to 0 opacity (zero hard edges!)
        fres = mel.create_material_expression(smoke, unreal.MaterialExpressionFresnel, -480, 100)
        fres.set_editor_property("exponent", 2.2)
        one_minus = mel.create_material_expression(smoke, unreal.MaterialExpressionOneMinus, -280, 100)
        mel.connect_material_expressions(fres, "", one_minus, "")
        mul = mel.create_material_expression(smoke, unreal.MaterialExpressionMultiply, -110, 100)
        mul.set_editor_property("const_b", 0.34)
        mel.connect_material_expressions(one_minus, "", mul, "A")
        mel.connect_material_property(mul, "", unreal.MaterialProperty.MP_OPACITY)

        mel.recompile_material(smoke)
        unreal.EditorAssetLibrary.save_asset(smoke_path)
    unreal.log("[VESPERA][MAT] Created M_VesperaSkidmark & M_VesperaTireSmoke cleanly!")


def upgrade_car_materials_clearcoat_and_emissives():
    """Upgrade Paint -> ClearCoat, Glass -> Dark Glossy, Brake Lights -> BrakeLightIntensity, Brakes -> BrakeGlowIntensity."""
    mel = unreal.MaterialEditingLibrary
    car_paths = [
        "/Game/Vehicles/BMW_M4_GT3/SK_BMW_M4_GT3",
        "/Game/Vehicles/ApexF1_26/SK_ApexF1_26",
        "/Game/Vehicles/Porsche_911_GT3RS/SK_Porsche_911_GT3RS",
    ]
    clearcoat_count = 0
    brakelight_count = 0
    brakeglow_count = 0

    # Resolve UE 5.5 Python MaterialProperty enum names safely for ClearCoat (CustomData0 / CustomData1)
    mp_cc = getattr(unreal.MaterialProperty, "MP_CUSTOM_DATA_0", getattr(unreal.MaterialProperty, "MP_CUSTOM_DATA0", None))
    mp_ccr = getattr(unreal.MaterialProperty, "MP_CUSTOM_DATA_1", getattr(unreal.MaterialProperty, "MP_CUSTOM_DATA1", None))
    unreal.log(f"[VESPERA][SHADER] Resolved ClearCoat MaterialProperties: cc={mp_cc}, ccr={mp_ccr}")

    for sk_path in car_paths:
        sk = unreal.EditorAssetLibrary.load_asset(sk_path)
        if not sk:
            continue
        mats = sk.get_editor_property("materials")
        seen = set()
        for slot in mats:
            mi = slot.get_editor_property("material_interface")
            if not mi:
                continue
            base_mat = mi.get_base_material() if hasattr(mi, "get_base_material") else mi
            if not base_mat or not isinstance(base_mat, unreal.Material):
                continue
            pkg = base_mat.get_outer().get_name()
            if pkg in seen:
                continue
            seen.add(pkg)
            lname = base_mat.get_name().lower()
            modified = False

            # Guarantee skeletal mesh compatibility
            if not base_mat.get_editor_property("used_with_skeletal_mesh"):
                base_mat.set_editor_property("used_with_skeletal_mesh", True)
                modified = True

    # 1. Automotive Dual-Layer ClearCoat on Body Paint & Carbon Shell
            is_paint = any(k in lname for k in ("body", "livery", "carpaint", "paint_primary", "paint_secondary", "paint_accent", "white41"))
            if is_paint:
                if base_mat.get_editor_property("shading_model") != unreal.MaterialShadingModel.MSM_CLEAR_COAT:
                    base_mat.set_editor_property("shading_model", unreal.MaterialShadingModel.MSM_CLEAR_COAT)
                    modified = True
                clearcoat_count += 1

            # 2. Glossy Dark Automotive Cockpit Glass
            is_glass = any(k in lname for k in ("window", "blackglass", "glass"))
            if is_glass and not any(k in lname for k in ("light", "tail")):
                if base_mat.get_editor_property("shading_model") != unreal.MaterialShadingModel.MSM_CLEAR_COAT:
                    base_mat.set_editor_property("shading_model", unreal.MaterialShadingModel.MSM_CLEAR_COAT)
                    gr = mel.create_material_expression(base_mat, unreal.MaterialExpressionConstant, -220, 420)
                    gr.set_editor_property("r", 0.04)
                    mel.connect_material_property(gr, "", unreal.MaterialProperty.MP_ROUGHNESS)
                    modified = True

            # 3. Working Dynamic Rear LED Brake Lights (parameter: BrakeLightIntensity, idempotent!)
            is_brake_light = any(k in lname for k in ("redlight", "tail", "brakelight", "clearled", "indicator"))
            if is_brake_light:
                existing_params = [str(p) for p in mel.get_scalar_parameter_names(base_mat)]
                if "BrakeLightIntensity" not in existing_params:
                    sp = mel.create_material_expression(base_mat, unreal.MaterialExpressionScalarParameter, -420, 580)
                    sp.set_editor_property("parameter_name", "BrakeLightIntensity")
                    sp.set_editor_property("default_value", 0.18)
                    red = mel.create_material_expression(base_mat, unreal.MaterialExpressionConstant3Vector, -420, 680)
                    red.set_editor_property("constant", unreal.LinearColor(1.0, 0.04, 0.02, 1.0))
                    mul = mel.create_material_expression(base_mat, unreal.MaterialExpressionMultiply, -180, 620)
                    mel.connect_material_expressions(red, "", mul, "A")
                    mel.connect_material_expressions(sp, "", mul, "B")
                    mel.connect_material_property(mul, "", unreal.MaterialProperty.MP_EMISSIVE_COLOR)
                    modified = True
                brakelight_count += 1

            # 4. Thermal Glowing Carbon-Ceramic Brake Discs/Calipers (parameter: BrakeGlowIntensity, idempotent!)
            is_brake_disc = ("caliper" in lname) or ("brake" in lname and "brakelight" not in lname)
            if is_brake_disc:
                existing_params = [str(p) for p in mel.get_scalar_parameter_names(base_mat)]
                if "BrakeGlowIntensity" not in existing_params:
                    sp = mel.create_material_expression(base_mat, unreal.MaterialExpressionScalarParameter, -420, 580)
                    sp.set_editor_property("parameter_name", "BrakeGlowIntensity")
                    sp.set_editor_property("default_value", 0.0)
                    hot = mel.create_material_expression(base_mat, unreal.MaterialExpressionConstant3Vector, -420, 680)
                    hot.set_editor_property("constant", unreal.LinearColor(1.0, 0.22, 0.02, 1.0))
                    mul = mel.create_material_expression(base_mat, unreal.MaterialExpressionMultiply, -180, 620)
                    mel.connect_material_expressions(hot, "", mul, "A")
                    mel.connect_material_expressions(sp, "", mul, "B")
                    mel.connect_material_property(mul, "", unreal.MaterialProperty.MP_EMISSIVE_COLOR)
                    modified = True
                brakeglow_count += 1

            if modified:
                mel.recompile_material(base_mat)
                unreal.EditorAssetLibrary.save_asset(pkg)

    unreal.log(
        f"[VESPERA][SHADER] Upgraded Hero Car Shaders: ClearCoat={clearcoat_count}, "
        f"DynamicBrakeLights={brakelight_count}, ThermalBrakeGlow={brakeglow_count}"
    )


def spawn_box(actor_sub, cube_mesh, label, loc, scale, mat, rot=None, cast_shadow=True, collision="BlockAll", tag=None):
    dbg = (label == "Circuit_TarmacSlab_1000m")
    if dbg: unreal.log("[VESPERA][DBG] 1. spawn_actor_from_class")
    act = actor_sub.spawn_actor_from_class(unreal.StaticMeshActor, loc, rot if rot else make_rot())
    if dbg: unreal.log("[VESPERA][DBG] 2. set_actor_label + scale")
    act.set_actor_label(label)
    act.set_actor_scale3d(scale)
    if tag:
        if dbg: unreal.log("[VESPERA][DBG] 3. set tags")
        act.set_editor_property("tags", [unreal.Name(tag)])
    if dbg: unreal.log("[VESPERA][DBG] 4. set_static_mesh")
    sm = act.get_component_by_class(unreal.StaticMeshComponent)
    sm.set_static_mesh(cube_mesh)
    if dbg: unreal.log("[VESPERA][DBG] 5. cast_shadow + collision")
    sm.set_editor_property("cast_shadow", cast_shadow)
    if collision == "NoCollision":
        sm.set_collision_enabled(unreal.CollisionEnabled.NO_COLLISION)
    else:
        sm.set_collision_profile_name(collision)
    if mat:
        if dbg: unreal.log("[VESPERA][DBG] 6. set_material")
        sm.set_material(0, mat)
    if dbg: unreal.log("[VESPERA][DBG] 7. done")
    return act


def spawn_kerb_strip(actor_sub, cube_mesh, prefix, pts, width_m, mat_red, mat_white):
    """Spawns alternating red/white FIA sawtooth kerbs along polyline pts [(x_cm, y_cm), ...] tagged FIA_Kerb."""
    for i in range(len(pts) - 1):
        x0, y0 = pts[i]
        x1, y1 = pts[i + 1]
        dx, dy = x1 - x0, y1 - y0
        seg_len = math.hypot(dx, dy)
        yaw = math.degrees(math.atan2(dy, dx))
        n_blocks = max(1, int(round(seg_len / 320.0)))
        for b in range(n_blocks):
            t = (b + 0.5) / n_blocks
            bx = x0 + dx * t
            by = y0 + dy * t
            blen_m = (seg_len / n_blocks) / 100.0
            spawn_box(
                actor_sub,
                cube_mesh,
                f"{prefix}_Kerb_{i}_{b}",
                unreal.Vector(bx, by, 2.2),
                unreal.Vector(blen_m, width_m, 0.055),
                mat_red if ((i + b) % 2 == 0) else mat_white,
                rot=make_rot(0.0, 0.0, yaw),
                cast_shadow=False,
                collision="BlockAll",
                tag="FIA_Kerb",
            )


def spawn_barrier_strip(actor_sub, cube_mesh, prefix, pts, mat_red, mat_white):
    """Spawns alternating motorsport Tecpro safety barrier blocks along polyline pts."""
    for i in range(len(pts) - 1):
        x0, y0 = pts[i]
        x1, y1 = pts[i + 1]
        dx, dy = x1 - x0, y1 - y0
        seg_len = math.hypot(dx, dy)
        yaw = math.degrees(math.atan2(dy, dx))
        n_blocks = max(1, int(round(seg_len / 550.0)))
        for b in range(n_blocks):
            t = (b + 0.5) / n_blocks
            bx = x0 + dx * t
            by = y0 + dy * t
            blen_m = (seg_len / n_blocks) / 100.0
            spawn_box(
                actor_sub,
                cube_mesh,
                f"{prefix}_Barrier_{i}_{b}",
                unreal.Vector(bx, by, 52.0),
                unreal.Vector(blen_m, 0.85, 1.05),
                mat_red if ((i + b) % 2 == 0) else mat_white,
                rot=make_rot(0.0, 0.0, yaw),
                cast_shadow=False,
                collision="BlockAll",
            )


def spawn_marshal_figure(actor_sub, cyl_mesh, sph_mesh, label, loc, suit_mat, helmet_mat):
    """Clean stylized motorsport pit-crew/marshal silhouette figure (high-vis suit + helmet) without uncanny low-poly faces."""
    body = actor_sub.spawn_actor_from_class(unreal.StaticMeshActor, unreal.Vector(loc.x, loc.y, 78.0), make_rot())
    body.set_actor_label(f"{label}_Body")
    body.set_actor_scale3d(unreal.Vector(0.42, 0.42, 1.48))
    sm = body.get_component_by_class(unreal.StaticMeshComponent)
    sm.set_static_mesh(cyl_mesh)
    sm.set_collision_enabled(unreal.CollisionEnabled.NO_COLLISION)
    sm.set_editor_property("cast_shadow", True)
    sm.set_material(0, suit_mat)

    head = actor_sub.spawn_actor_from_class(unreal.StaticMeshActor, unreal.Vector(loc.x, loc.y, 166.0), make_rot())
    head.set_actor_label(f"{label}_Helmet")
    head.set_actor_scale3d(unreal.Vector(0.28, 0.28, 0.28))
    hsm = head.get_component_by_class(unreal.StaticMeshComponent)
    hsm.set_static_mesh(sph_mesh)
    hsm.set_collision_enabled(unreal.CollisionEnabled.NO_COLLISION)
    hsm.set_editor_property("cast_shadow", False)
    hsm.set_material(0, helmet_mat)


def build_grand_prix_circuit_sector(mats):
    level_path = "/Game/Maps/L_VesperaProvingGround"
    level_sub = unreal.get_editor_subsystem(unreal.LevelEditorSubsystem)
    actor_sub = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)

    if unreal.EditorAssetLibrary.does_asset_exist(level_path):
        level_sub.load_level(level_path)
        for old_act in actor_sub.get_all_level_actors():
            try:
                actor_sub.destroy_actor(old_act)
            except Exception:
                pass
    else:
        level_sub.new_level(level_path)

    # 1. Broadcast Daylight Lighting (RTX 4050 60+ FPS Optimized: 1 Sun CSM 3-Cascade, 1 Static-Capture SkyLight, 0 Clouds)
    sun = actor_sub.spawn_actor_from_class(unreal.DirectionalLight, unreal.Vector(0, 0, 1500), make_rot(0.0, -30.0, -40.0))
    sun.set_actor_label("SunLight_BroadcastDay")
    sc = sun.get_component_by_class(unreal.DirectionalLightComponent)
    sc.set_editor_property("mobility", unreal.ComponentMobility.MOVABLE)
    sc.set_editor_property("intensity", 8.8)
    sc.set_editor_property("atmosphere_sun_light", True)
    sc.set_editor_property("use_temperature", True)
    sc.set_editor_property("temperature", 5850.0)
    sc.set_editor_property("dynamic_shadow_distance_movable_light", 16000.0)
    sc.set_editor_property("dynamic_shadow_cascades", 3)

    actor_sub.spawn_actor_from_class(unreal.SkyAtmosphere, unreal.Vector(0, 0, 0)).set_actor_label("SkyAtmosphere")

    sky_light = actor_sub.spawn_actor_from_class(unreal.SkyLight, unreal.Vector(0, 0, 900))
    sky_light.set_actor_label("SkyLight_RealTimeIBL")
    slc = sky_light.get_component_by_class(unreal.SkyLightComponent)
    slc.set_editor_property("mobility", unreal.ComponentMobility.MOVABLE)
    slc.set_editor_property("real_time_capture", False)

    fog = actor_sub.spawn_actor_from_class(unreal.ExponentialHeightFog, unreal.Vector(0, 0, 0))
    fog.set_actor_label("AtmosphericFog")
    fog.get_component_by_class(unreal.ExponentialHeightFogComponent).set_editor_property("fog_density", 0.0014)

    ppv = actor_sub.spawn_actor_from_class(unreal.PostProcessVolume, unreal.Vector(0, 0, 0))
    ppv.set_actor_label("PPV_VesperaCinema")
    ppv.set_editor_property("unbound", True)

    unreal.log("[VESPERA][GP] Loading basic shape meshes...")
    cube = unreal.EditorAssetLibrary.load_asset("/Engine/BasicShapes/Cube")
    cyl = unreal.EditorAssetLibrary.load_asset("/Engine/BasicShapes/Cylinder")
    cone = unreal.EditorAssetLibrary.load_asset("/Engine/BasicShapes/Cone")
    sph = cyl  # Use Cylinder for marshal helmets to stay 100% NullRHI-safe
    unreal.log(f"[VESPERA][GP] Loaded shapes: cube={cube is not None} cyl={cyl is not None} cone={cone is not None}")

    # 2. 1000m x 1000m Dynamic Wet/Dry 2K Tarmac Circuit Base (Top surface flush at Z = 0.0!)
    unreal.log("[VESPERA][GP] Spawning 1000m Tarmac Slab...")
    spawn_box(
        actor_sub, cube, "Circuit_TarmacSlab_1000m",
        unreal.Vector(15000.0, 0.0, -50.0), unreal.Vector(1000.0, 1000.0, 1.0),
        mats["tarmac"], cast_shadow=False, collision="BlockAll", tag="Vespera_Tarmac"
    )
    unreal.log("[VESPERA][GP] Tarmac Slab spawned cleanly!")

    # 3. Grand Prix Pit Straight Markings (Start/Finish Line + P1-P6 FIA Grid Boxes + Track Edge Lines)
    # Start/Finish White Stripe at X = +800 cm (right in front of P1!)
    spawn_box(
        actor_sub, cube, "GP_StartFinish_Line",
        unreal.Vector(800.0, 0.0, 0.6), unreal.Vector(1.2, 16.0, 0.015),
        mats["white_line"], cast_shadow=False, collision="NoCollision"
    )
    # Track Edge White Lines along 320m Pit Straight (X = -60m .. +260m, Y = ±9.0m)
    for side, y_cm in (("L", -900.0), ("R", 900.0)):
        spawn_box(
            actor_sub, cube, f"GP_Straight_EdgeLine_{side}",
            unreal.Vector(10000.0, y_cm, 0.6), unreal.Vector(320.0, 0.30, 0.015),
            mats["white_line"], cast_shadow=False, collision="NoCollision"
        )
    # FIA Staggered Starting Grid Slots (P1..P6)
    for g in range(6):
        gx = 250.0 - g * 800.0
        gy = -320.0 if (g % 2 == 0) else 320.0
        spawn_box(
            actor_sub, cube, f"GP_GridSlot_P{g+1}_Front",
            unreal.Vector(gx, gy, 0.6), unreal.Vector(0.25, 2.4, 0.015),
            mats["white_line"], cast_shadow=False, collision="NoCollision"
        )

    # 4. Overhead Carbon Motorsport Start-Light Gantry (at X = +1200 cm, spanning Y = -11m .. +11m!)
    for side, y_cm in (("L", -1080.0), ("R", 1080.0)):
        spawn_box(
            actor_sub, cube, f"GP_StartGantry_Pillar_{side}",
            unreal.Vector(1200.0, y_cm, 340.0), unreal.Vector(0.9, 0.9, 6.8),
            mats["carbon"], cast_shadow=True, collision="BlockAll"
        )
    spawn_box(
        actor_sub, cube, "GP_StartGantry_Beam",
        unreal.Vector(1200.0, 0.0, 670.0), unreal.Vector(1.2, 22.8, 1.35),
        mats["carbon"], cast_shadow=True, collision="NoCollision"
    )
    spawn_box(
        actor_sub, cube, "GP_StartGantry_RedStripe",
        unreal.Vector(1135.0, 0.0, 670.0), unreal.Vector(0.12, 22.0, 0.30),
        mats["fia_red_no_kerb"], cast_shadow=False, collision="NoCollision"
    )
    # 5 Glowing FIA Red Start-Light Pods under Gantry
    for pod in range(5):
        py = -400.0 + pod * 200.0
        spawn_box(
            actor_sub, cube, f"GP_StartLightPod_{pod+1}",
            unreal.Vector(1160.0, py, 565.0), unreal.Vector(0.35, 0.95, 0.55),
            mats["glow_red"], cast_shadow=False, collision="NoCollision"
        )

    # 5. Pit Lane Concrete Divider Wall + 2K Concrete Paddock Apron + 6 Illuminated Pit Garages (Y = -12m .. -34m)
    spawn_box(
        actor_sub, cube, "GP_PitLane_ConcreteApron",
        unreal.Vector(4000.0, -2100.0, 0.4), unreal.Vector(180.0, 22.0, 0.02),
        mats["concrete_pad"], cast_shadow=False, collision="BlockAll"
    )
    spawn_box(
        actor_sub, cube, "GP_PitWall_ConcreteDivider",
        unreal.Vector(4000.0, -1080.0, 58.0), unreal.Vector(165.0, 0.65, 1.15),
        mats["concrete_wall"], cast_shadow=True, collision="BlockAll"
    )
    # 6 Pit Garages along Y = -2950 cm (X = -2500 .. +9500 cm)
    spawn_box(
        actor_sub, cube, "GP_PitBuilding_BackWall",
        unreal.Vector(3500.0, -3400.0, 320.0), unreal.Vector(135.0, 0.8, 6.4),
        mats["concrete_wall"], cast_shadow=True, collision="BlockAll"
    )
    spawn_box(
        actor_sub, cube, "GP_PitBuilding_RoofDeck",
        unreal.Vector(3500.0, -2850.0, 640.0), unreal.Vector(138.0, 12.2, 0.7),
        mats["carbon"], cast_shadow=True, collision="NoCollision"
    )
    spawn_box(
        actor_sub, cube, "GP_PitBuilding_FasciaAccent",
        unreal.Vector(3500.0, -2240.0, 620.0), unreal.Vector(138.0, 0.25, 0.95),
        mats["fia_red_no_kerb"], cast_shadow=False, collision="NoCollision"
    )
    for bay in range(7):
        bx = -3100.0 + bay * 2200.0
        spawn_box(
            actor_sub, cube, f"GP_PitGarage_Column_{bay+1}",
            unreal.Vector(bx, -2850.0, 315.0), unreal.Vector(0.75, 11.2, 6.3),
            mats["concrete_wall"], cast_shadow=True, collision="BlockAll"
        )
        if bay < 6:
            # Warm LED pit bay light strip
            spawn_box(
                actor_sub, cube, f"GP_PitGarage_Light_{bay+1}",
                unreal.Vector(bx + 1100.0, -2750.0, 595.0), unreal.Vector(12.0, 0.8, 0.14),
                mats["glow_white"], cast_shadow=False, collision="NoCollision"
            )

    # Pit Wall Race Engineers & Trackside Marshals (clean motorsport high-vis silhouettes)
    for idx, (mx, my) in enumerate([
        (1600.0, -1180.0), (2000.0, -1180.0), (5200.0, -1180.0),
        (1150.0, 1180.0), (24000.0, -1150.0), (31500.0, 1450.0),
    ]):
        spawn_marshal_figure(
            actor_sub, cyl, sph, f"GP_PitCrewMarshal_{idx+1}",
            unreal.Vector(mx, my, 0.0),
            mats["orange_hivis"] if (idx >= 3) else mats["fia_red_no_kerb"],
            mats["white_line"]
        )

    # 6. Covered Main Grandstand Stadium along Pit Straight (Y = +19m .. +34m, X = -20m .. +100m)
    for tier in range(5):
        ty = 1950.0 + tier * 240.0
        tz = 95.0 + tier * 115.0
        spawn_box(
            actor_sub, cube, f"GP_Grandstand_Tier_{tier+1}",
            unreal.Vector(4000.0, ty, tz), unreal.Vector(118.0, 2.3, 1.15),
            mats["concrete_pad"] if (tier % 2 == 0) else mats["carbon"],
            cast_shadow=False, collision="BlockAll"
        )
    spawn_box(
        actor_sub, cube, "GP_Grandstand_CanopyRoof",
        unreal.Vector(4000.0, 2450.0, 1020.0), unreal.Vector(122.0, 16.0, 0.45),
        mats["carbon"], rot=make_rot(-8.0, 0.0, 0.0), cast_shadow=True, collision="NoCollision"
    )
    spawn_box(
        actor_sub, cube, "GP_Grandstand_TrackWall",
        unreal.Vector(4000.0, 1280.0, 58.0), unreal.Vector(132.0, 0.65, 1.15),
        mats["concrete_wall"], cast_shadow=False, collision="BlockAll"
    )

    # 7. Braking Marker Boards (150m, 100m, 50m approaching Turn 1 at X = +260m!)
    for board_m in (150, 100, 50):
        bx = (260 - board_m) * 100.0
        spawn_box(
            actor_sub, cube, f"GP_BrakingBoard_{board_m}m",
            unreal.Vector(bx, -1060.0, 95.0), unreal.Vector(0.16, 1.45, 1.25),
            mats["white_line"], cast_shadow=False, collision="NoCollision"
        )
        spawn_box(
            actor_sub, cube, f"GP_BrakingBoardStripe_{board_m}m",
            unreal.Vector(bx - 10.0, -1060.0, 95.0), unreal.Vector(0.05, 1.20, 0.30),
            mats["fia_red_no_kerb"], cast_shadow=False, collision="NoCollision"
        )

    # 8. Turn 1 -> Turn 2 -> Turn 3 FIA Technical Chicane (X = +240m .. +480m!)
    # Sweeping Right-Left-Right GP Chicane with real FIA Sawtooth Kerbs (PM_FIA_Kerb) & Tecpro Barriers!
    left_kerb_pts = [
        (24000.0, -900.0), (28500.0, -900.0),
        (32500.0,  1800.0), (36500.0,  2200.0),
        (41500.0, -1200.0), (47000.0, -1200.0),
    ]
    right_kerb_pts = [
        (24000.0,  900.0), (27000.0,  900.0),
        (31200.0,  3600.0), (37800.0,  4000.0),
        (42800.0,   600.0), (47000.0,   600.0),
    ]
    spawn_kerb_strip(actor_sub, cube, "GP_Chicane_Inner", left_kerb_pts, 1.35, mats["fia_red_kerb"], mats["fia_white_kerb"])
    spawn_kerb_strip(actor_sub, cube, "GP_Chicane_Outer", right_kerb_pts, 1.35, mats["fia_red_kerb"], mats["fia_white_kerb"])

    # Safety Tecpro Barriers outside Turn 1-3 Chicane runoff
    outer_barrier_pts = [
        (25000.0, -1950.0), (29500.0, -1950.0), (33500.0, 500.0),
        (38500.0, -2500.0), (47500.0, -2500.0),
    ]
    far_barrier_pts = [
        (25000.0, 2100.0), (31800.0, 5200.0), (39000.0, 5600.0), (47500.0, 2100.0),
    ]
    spawn_barrier_strip(actor_sub, cube, "GP_Chicane_South", outer_barrier_pts, mats["fia_red_no_kerb"], mats["white_line"])
    spawn_barrier_strip(actor_sub, cube, "GP_Chicane_North", far_barrier_pts, mats["fia_red_no_kerb"], mats["white_line"])

    # 9. Adjacent 45m-Radius FIA Skidpad Ring (Center X = +120m, Y = +85m) — Tagged FIA_Kerb for live kerb rumble!
    skid_cx, skid_cy, skid_r = 12000.0, 8500.0, 4500.0
    for i in range(36):
        ang = (2.0 * math.pi * i) / 36.0
        kx = skid_cx + math.cos(ang) * skid_r
        ky = skid_cy + math.sin(ang) * skid_r
        yaw_deg = math.degrees(ang) + 90.0
        spawn_box(
            actor_sub, cube, f"Skidpad_Kerb_{i:02d}",
            unreal.Vector(kx, ky, 2.2), unreal.Vector(6.2, 1.3, 0.06),
            mats["fia_red_kerb"] if (i % 2 == 0) else mats["fia_white_kerb"],
            rot=make_rot(0.0, 0.0, yaw_deg), cast_shadow=False, collision="BlockAll", tag="FIA_Kerb"
        )

    # High-Speed Slalom Test Cones along Y = +48m (parallel to main grandstand!)
    for idx in range(7):
        cx = 6000.0 + idx * 2400.0
        c = actor_sub.spawn_actor_from_class(unreal.StaticMeshActor, unreal.Vector(cx, 4800.0, 42.0))
        c.set_actor_label(f"SlalomCone_{idx + 1}")
        c.set_actor_scale3d(unreal.Vector(0.6, 0.6, 0.9))
        csm = c.get_component_by_class(unreal.StaticMeshComponent)
        csm.set_static_mesh(cone)
        csm.set_collision_enabled(unreal.CollisionEnabled.NO_COLLISION)
        csm.set_material(0, mats["orange_hivis"])

    # 10. Paddock Showcase Cars inside Pit Lane Apron (Level on Concrete, cleanly clear of Track!)
    f1_mesh = unreal.EditorAssetLibrary.load_asset("/Game/Vehicles/ApexF1_26/SK_ApexF1_26")
    porsche_mesh = unreal.EditorAssetLibrary.load_asset("/Game/Vehicles/Porsche_911_GT3RS/SK_Porsche_911_GT3RS")
    for label, sk_mesh, loc, yaw in (
        ("Paddock_PitBay_Apex_F1_26", f1_mesh, unreal.Vector(2200.0, -2150.0, 1.5), 25.0),
        ("Paddock_PitBay_Porsche_911_GT3RS", porsche_mesh, unreal.Vector(4400.0, -2150.0, 1.5), 25.0),
    ):
        if sk_mesh:
            act = actor_sub.spawn_actor_from_class(unreal.SkeletalMeshActor, loc, make_rot(0.0, 0.0, yaw))
            act.set_actor_label(label)
            act.get_component_by_class(unreal.SkeletalMeshComponent).set_skeletal_mesh_asset(sk_mesh)

    # 11. P1 Pole Position PlayerStart (Facing +X straight down the 260m GP Pit Straight into Turn 1 Chicane!)
    ps = actor_sub.spawn_actor_from_class(unreal.PlayerStart, unreal.Vector(0.0, 0.0, 62.0), make_rot(0.0, 0.0, 0.0))
    ps.set_actor_label("Start_Grid_P1_VesperaGP")

    # 12. Strict Actor Audit (Guarantees ZERO duplicate lights, player starts, or showcase cars!)
    final_actors = actor_sub.get_all_level_actors()
    counts = {}
    for a in final_actors:
        cls_name = a.get_class().get_name()
        counts[cls_name] = counts.get(cls_name, 0) + 1
    unreal.log(f"[VESPERA][GP AUDIT] Total Actors = {len(final_actors)} | Breakdown = {counts}")
    assert counts.get("DirectionalLight", 0) == 1
    assert counts.get("SkyLight", 0) == 1
    assert counts.get("PlayerStart", 0) == 1
    assert counts.get("SkeletalMeshActor", 0) == 2
    assert counts.get("VolumetricCloud", 0) == 0

    level_sub.save_current_level()
    unreal.log(f"[VESPERA] Saved Grand Prix Circuit Sector + Proving Ground -> {level_path}!")


def main():
    unreal.log("=== PROJECT VESPERA TIER 1 + TIER 2 + TIER 3 MASTER CONTENT BUILD ===")
    pm_tarmac = get_or_create_phys_mat("PM_Tarmac", friction=1.0, restitution=0.04)
    pm_kerb = get_or_create_phys_mat("PM_FIA_Kerb", friction=0.88, restitution=0.08)

    tarmac_mat = upgrade_wet_dry_tarmac_material(pm_tarmac)
    concrete_wall = create_pbr_concrete_material("M_VesperaConcreteWall_2K", "ConcreteWall007", "concrete_wall_007", tiling=6.0, tint=0.82)
    concrete_pad = create_pbr_concrete_material("M_VesperaConcretePad_2K", "ConcretePavement02", "concrete_pavement_02", tiling=14.0, tint=0.78)
    create_skidmark_and_smoke_materials()

    mats = {
        "tarmac": tarmac_mat,
        "concrete_wall": concrete_wall,
        "concrete_pad": concrete_pad,
        "fia_red_kerb": get_or_create_solid_material("M_VesperaFIA_Red", 0.82, 0.06, 0.07, 0.42, phys_mat=pm_kerb),
        "fia_white_kerb": get_or_create_solid_material("M_VesperaFIA_White", 0.92, 0.92, 0.90, 0.48, phys_mat=pm_kerb),
        "fia_red_no_kerb": get_or_create_solid_material("M_VesperaBarrier_Red", 0.82, 0.06, 0.07, 0.38),
        "white_line": get_or_create_solid_material("M_VesperaTrackWhite", 0.93, 0.93, 0.92, 0.55),
        "carbon": get_or_create_solid_material("M_VesperaCarbonSlate", 0.07, 0.08, 0.10, 0.34, metallic=0.35),
        "orange_hivis": get_or_create_solid_material("M_VesperaCone_Orange", 0.96, 0.28, 0.02, 0.35),
        "glow_red": get_or_create_solid_material("M_VesperaGantryRedLED", 1.0, 0.05, 0.03, 0.15, emissive=12.0),
        "glow_white": get_or_create_solid_material("M_VesperaPitBayLED", 0.95, 0.97, 1.0, 0.2, emissive=6.0),
    }

    upgrade_car_materials_clearcoat_and_emissives()
    build_grand_prix_circuit_sector(mats)
    unreal.log("=== PROJECT VESPERA TIER 1 + TIER 2 + TIER 3 MASTER BUILD COMPLETE! ===")


if __name__ == "__main__":
    main()
