"""
Project Vespera — Phase 4.5 Reality Engine Level Builder (/Game/Maps/L_VesperaGP_Circuit).
Replaces fake static SkyDome with UE5's REAL physical SkyAtmosphere + VolumetricCloud (moving cloud shadows!)
+ Real-Time Captured SkyLight + Contact Shadows + Photographic ACES Optics + Subtle Wheel Motion Blur!
"""
import json
import unreal

JSON_PATH = r"V:\VesperaStudio\Project\VesperaUE5\Content\Data\Track\VesperaGP_CircuitData.json"
LEVEL_PATH = "/Game/Maps/L_VesperaGP_Circuit"


def make_rot(roll=0.0, pitch=0.0, yaw=0.0):
    r = unreal.Rotator()
    r.roll = roll
    r.pitch = pitch
    r.yaw = yaw
    return r


def main():
    unreal.log("=== [VESPERA][PHASE 4.5] BUILDING REALITY-ENGINE /Game/Maps/L_VesperaGP_Circuit ===")
    level_sub = unreal.get_editor_subsystem(unreal.LevelEditorSubsystem)
    actor_sub = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)

    if unreal.EditorAssetLibrary.does_asset_exist(LEVEL_PATH):
        level_sub.load_level(LEVEL_PATH)
        for old_act in actor_sub.get_all_level_actors():
            try:
                actor_sub.destroy_actor(old_act)
            except Exception:
                pass
    else:
        level_sub.new_level(LEVEL_PATH)

    # 1. Physical Broadcast Sun with Real Moving Cloud Shadows + 4-Cascade Crisp CSM + Contact Shadows!
    sun = actor_sub.spawn_actor_from_class(unreal.DirectionalLight, unreal.Vector(0, 0, 2500), make_rot(0.0, -31.0, -44.0))
    sun.set_actor_label("SunLight_VesperaGP")
    sc = sun.get_component_by_class(unreal.DirectionalLightComponent)
    sc.set_editor_property("mobility", unreal.ComponentMobility.MOVABLE)
    sc.set_editor_property("intensity", 11.0)
    sc.set_editor_property("atmosphere_sun_light", True)
    sc.set_editor_property("use_temperature", True)
    sc.set_editor_property("temperature", 5850.0)
    sc.set_editor_property("dynamic_shadow_distance_movable_light", 22000.0)
    sc.set_editor_property("dynamic_shadow_cascades", 4)
    sc.set_editor_property("contact_shadow_length", 0.08)
    try:
        sc.set_editor_property("cast_cloud_shadows", True)
        sc.set_editor_property("cloud_shadow_strength", 0.72)
    except Exception:
        pass

    # 2. Real Physical Rayleigh/Mie SkyAtmosphere (true blue alpine aerial perspective over distant hills!)
    sky_atmo = actor_sub.spawn_actor_from_class(unreal.SkyAtmosphere, unreal.Vector(0, 0, 0))
    sky_atmo.set_actor_label("SkyAtmosphere_VesperaGP")

    # 3. REAL UE5 Volumetric Clouds (dramatic sunlit European cumulus clouds casting real moving ground shadows!)
    vc = actor_sub.spawn_actor_from_class(unreal.VolumetricCloud, unreal.Vector(0, 0, 0))
    vc.set_actor_label("VolumetricCloud_VesperaGP")
    vcc = vc.get_component_by_class(unreal.VolumetricCloudComponent)
    if vcc:
        vcc.set_editor_property("layer_bottom_altitude", 3.5)
        vcc.set_editor_property("layer_height", 5.5)
        vcc.set_editor_property("tracing_start_max_distance", 350.0)
        vcc.set_editor_property("tracing_max_distance", 60.0)
        cloud_mat = unreal.EditorAssetLibrary.load_asset("/Engine/EngineSky/VolumetricClouds/m_SimpleVolumetricCloud_Inst")
        if cloud_mat:
            vcc.set_editor_property("material", cloud_mat)
            unreal.log("[VESPERA][P4.5] Bound UE5 Physical VolumetricCloud material (with moving cloud shadows)!")

    # 4. SkyLight (kept real_time_capture=False during -NullRHI save; C++ enables live RealTimeCapture on GPU!)
    sky = actor_sub.spawn_actor_from_class(unreal.SkyLight, unreal.Vector(0, 0, 1200))
    sky.set_actor_label("SkyLight_VesperaGP")
    slc = sky.get_component_by_class(unreal.SkyLightComponent)
    slc.set_editor_property("mobility", unreal.ComponentMobility.MOVABLE)
    slc.set_editor_property("real_time_capture", False)
    slc.set_editor_property("intensity", 1.15)

    # 5. Subtle Exponential Atmospheric Depth Fog
    fog = actor_sub.spawn_actor_from_class(unreal.ExponentialHeightFog, unreal.Vector(0, 0, 0))
    fog.set_actor_label("AtmosphericFog_VesperaGP")
    fc = fog.get_component_by_class(unreal.ExponentialHeightFogComponent)
    fc.set_editor_property("fog_density", 0.00085)
    fc.set_editor_property("fog_inscattering_luminance", unreal.LinearColor(0.54, 0.68, 0.88, 1.0))

    # 6. Photographic ACES Camera Optics Post-Process Volume (Natural European filmic color, wheel blur, grain & Lumen GI!)
    ppv = actor_sub.spawn_actor_from_class(unreal.PostProcessVolume, unreal.Vector(0, 0, 0))
    ppv.set_actor_label("PPV_VesperaGP_Cinema")
    ppv.set_editor_property("unbound", True)
    pps = ppv.get_editor_property("settings")

    def set_pp(prop, val):
        try:
            pps.set_editor_property(f"override_{prop}", True)
            pps.set_editor_property(prop, val)
        except Exception as ex:
            unreal.log_warning(f"  [P4.5 PPV WARN] {prop}: {ex}")

    # Authentic cinema filmic curve (muted realistic European tones, rich blacks, clean highlight roll-off!)
    set_pp("film_slope", 0.90)
    set_pp("film_toe", 0.55)
    set_pp("film_shoulder", 0.26)
    set_pp("color_saturation", unreal.Vector4(0.95, 0.96, 0.96, 1.0))
    set_pp("color_contrast", unreal.Vector4(1.07, 1.07, 1.07, 1.0))
    set_pp("bloom_intensity", 0.36)
    set_pp("bloom_threshold", 1.25)
    set_pp("lens_flare_intensity", 0.08)
    set_pp("vignette_intensity", 0.18)
    set_pp("film_grain_intensity", 0.045)
    set_pp("ambient_occlusion_intensity", 0.78)
    set_pp("ambient_occlusion_radius", 105.0)
    # Subtle real wheel-spin & speed motion blur (removes frozen CG wheels without smearing the car!)
    set_pp("motion_blur_amount", 0.26)
    set_pp("motion_blur_max", 3.5)
    set_pp("auto_exposure_min_brightness", 0.50)
    set_pp("auto_exposure_max_brightness", 1.85)
    set_pp("auto_exposure_bias", 0.05)
    # High-craft Lumen GI & Reflections quality
    set_pp("lumen_scene_lighting_quality", 1.25)
    set_pp("lumen_final_gather_quality", 1.25)
    set_pp("lumen_reflection_quality", 1.50)
    ppv.set_editor_property("settings", pps)
    unreal.log("[VESPERA][P4.5] Configured Photographic ACES Optics + Wheel Motion Blur + Lumen Quality!")

    # 7. Spawn All 7 Circuit Meshes (Zero fake SkyDome -> pure physical SkyAtmosphere + VolumetricCloud!)
    pm_tarmac = unreal.EditorAssetLibrary.load_asset("/Game/Physics/PM_Tarmac")
    pm_kerb   = unreal.EditorAssetLibrary.load_asset("/Game/Physics/PM_FIA_Kerb")
    pm_gravel = unreal.EditorAssetLibrary.load_asset("/Game/Physics/PM_Gravel")

    mesh_specs = [
        ("SM_VesperaGP_Road",          "VesperaGP_Road",          "Vespera_Tarmac", True,  False, pm_tarmac),
        ("SM_VesperaGP_Kerbs",         "VesperaGP_Kerbs",         "FIA_Kerb",       True,  False, pm_kerb),
        ("SM_VesperaGP_Gravel",        "VesperaGP_Gravel",        "FIA_Gravel",     True,  False, pm_gravel),
        ("SM_VesperaGP_TerrainRunoff", "VesperaGP_TerrainRunoff", None,             True,  False, None),
        ("SM_VesperaGP_Barriers",      "VesperaGP_Barriers",      None,             True,  True,  None),
        ("SM_VesperaGP_Structures",    "VesperaGP_Structures",    None,             True,  True,  None),
        ("SM_VesperaGP_RubberGroove",  "VesperaGP_RubberGroove",  None,             False, False, None),
    ]

    for asset_name, label, tag, block_all, cast_shadow, phys_override in mesh_specs:
        mesh_path = f"/Game/Track/VesperaGP/{asset_name}"
        mesh = unreal.EditorAssetLibrary.load_asset(mesh_path)
        assert mesh is not None, f"Missing track mesh: {mesh_path}"
        act = actor_sub.spawn_actor_from_object(mesh, unreal.Vector(0.0, 0.0, 0.0), make_rot(0.0, 0.0, 0.0))
        act.set_actor_label(label)
        if tag:
            act.set_editor_property("tags", [unreal.Name(tag)])
        sm = act.get_component_by_class(unreal.StaticMeshComponent)
        sm.set_editor_property("cast_shadow", cast_shadow)
        if block_all:
            sm.set_collision_profile_name("BlockAll")
        else:
            sm.set_collision_enabled(unreal.CollisionEnabled.NO_COLLISION)
        if phys_override:
            sm.set_phys_material_override(phys_override)

    # 8. FIA P1 Pole Position PlayerStart
    with open(JSON_PATH, "r", encoding="utf-8") as f:
        cdata = json.load(f)
    g1 = cdata["grid_slots"][0]
    ps = actor_sub.spawn_actor_from_class(
        unreal.PlayerStart,
        unreal.Vector(g1["location_cm"][0], g1["location_cm"][1], g1["location_cm"][2]),
        make_rot(0.0, 0.0, g1["yaw_deg"]),
    )
    ps.set_actor_label("Start_Grid_P1_VesperaGP")

    # 9. Audit
    all_actors = actor_sub.get_all_level_actors()
    counts = {}
    for a in all_actors:
        cn = a.get_class().get_name()
        counts[cn] = counts.get(cn, 0) + 1
    unreal.log(f"[VESPERA][PHASE 4.5 AUDIT] Total Actors={len(all_actors)} | Breakdown={counts}")
    assert counts.get("VolumetricCloud", 0) == 1
    assert counts.get("StaticMeshActor", 0) == 7
    assert counts.get("DirectionalLight", 0) == 1

    level_sub.save_current_level()
    unreal.log(f"[VESPERA][PHASE 4.5] SAVED REALITY-ENGINE LEVEL -> {LEVEL_PATH}!")


if __name__ == "__main__":
    main()
