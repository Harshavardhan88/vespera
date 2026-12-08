"""
Project Vespera — Phase 4.4 Rebuild /Game/Maps/L_VesperaGP_Circuit with 4K HDRI SkyDome,
Specified HDRI Cubemap SkyLight (instant crisp cloud reflections on car ClearCoat!),
Contact Shadows, Cinema ACES Filmic Post-Process, Rubber Braking Groove & High-Detail Structures.
"""
import json
import os
import sys
import unreal

TOOLS_DIR = os.path.dirname(os.path.abspath(__file__))
if TOOLS_DIR not in sys.path:
    sys.path.insert(0, TOOLS_DIR)
import vespera_paths  # noqa: E402

JSON_PATH = os.path.join(vespera_paths.get_ue_content_dir(), "Data", "Track", "VesperaGP_CircuitData.json")
LEVEL_PATH = "/Game/Maps/L_VesperaGP_Circuit"
STAGE_TAG = unreal.Name("Vespera_Phase4_Base")


def make_rot(roll=0.0, pitch=0.0, yaw=0.0):
    r = unreal.Rotator()
    r.roll = roll
    r.pitch = pitch
    r.yaw = yaw
    return r


def main():
    unreal.log("=== [VESPERA][PHASE 4.4] REBUILDING CINEMA-GRADE /Game/Maps/L_VesperaGP_Circuit ===")
    level_sub = unreal.get_editor_subsystem(unreal.LevelEditorSubsystem)
    actor_sub = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)

    if unreal.EditorAssetLibrary.does_asset_exist(LEVEL_PATH):
        level_sub.load_level(LEVEL_PATH)
        # Non-destructive stage cleanup: only remove actors tagged by this base stage, preserving Paddock/Dyno/Backdrop actors!
        for old_act in actor_sub.get_all_level_actors():
            try:
                if old_act and old_act.actor_has_tag(STAGE_TAG):
                    actor_sub.destroy_actor(old_act)
            except Exception:
                pass
    else:
        level_sub.new_level(LEVEL_PATH)

    # 1. Warm Crisp Broadcast Sun + Contact Shadows (grounds tires & splitters tightly to asphalt!)
    sun = actor_sub.spawn_actor_from_class(unreal.DirectionalLight, unreal.Vector(0, 0, 2500), make_rot(0.0, -32.0, -48.0))
    sun.set_actor_label("SunLight_VesperaGP")
    sc = sun.get_component_by_class(unreal.DirectionalLightComponent)
    sc.set_editor_property("mobility", unreal.ComponentMobility.MOVABLE)
    sc.set_editor_property("intensity", 9.4)
    sc.set_editor_property("atmosphere_sun_light", True)
    sc.set_editor_property("use_temperature", True)
    sc.set_editor_property("temperature", 5900.0)
    sc.set_editor_property("dynamic_shadow_distance_movable_light", 18000.0)
    sc.set_editor_property("dynamic_shadow_cascades", 3)
    sc.set_editor_property("contact_shadow_length", 0.08)

    actor_sub.spawn_actor_from_class(unreal.SkyAtmosphere, unreal.Vector(0, 0, 0)).set_actor_label("SkyAtmosphere_VesperaGP")

    # 2. SkyLight driven by Real 4K European Sky HDRI Cubemap (crisp cloud reflections on car ClearCoat @ 0ms!)
    hdri_day_cube = unreal.EditorAssetLibrary.load_asset("/Game/Textures/Phase4/HDRI/HDRI_Vespera_Day")
    sky = actor_sub.spawn_actor_from_class(unreal.SkyLight, unreal.Vector(0, 0, 1200))
    sky.set_actor_label("SkyLight_VesperaGP")
    slc = sky.get_component_by_class(unreal.SkyLightComponent)
    slc.set_editor_property("mobility", unreal.ComponentMobility.MOVABLE)
    slc.set_editor_property("real_time_capture", False)
    slc.set_editor_property("intensity", 1.25)
    if hdri_day_cube:
        slc.set_editor_property("source_type", unreal.SkyLightSourceType.SLS_SPECIFIED_CUBEMAP)
        slc.set_editor_property("cubemap", hdri_day_cube)
        unreal.log("[VESPERA][P4] Bound 4K HDRI Cubemap directly to SkyLight for crisp car ClearCoat IBL!")

    fog = actor_sub.spawn_actor_from_class(unreal.ExponentialHeightFog, unreal.Vector(0, 0, 0))
    fog.set_actor_label("AtmosphericFog_VesperaGP")
    fc = fog.get_component_by_class(unreal.ExponentialHeightFogComponent)
    fc.set_editor_property("fog_density", 0.0010)
    fc.set_editor_property("fog_inscattering_luminance", unreal.LinearColor(0.56, 0.71, 0.90, 1.0))

    # 3. Cinema ACES Filmic Post-Process Volume (GT7 / AC EVO broadcast grading, bloom, SSAO & clamped exposure!)
    ppv = actor_sub.spawn_actor_from_class(unreal.PostProcessVolume, unreal.Vector(0, 0, 0))
    ppv.set_actor_label("PPV_VesperaGP_Cinema")
    ppv.set_editor_property("unbound", True)
    pps = ppv.get_editor_property("settings")

    def set_pp(prop, val, override_prop=None):
        try:
            if override_prop:
                pps.set_editor_property(override_prop, True)
            else:
                pps.set_editor_property(f"override_{prop}", True)
            pps.set_editor_property(prop, val)
        except Exception as ex:
            unreal.log_warning(f"  [P4 PPV WARN] Could not set {prop}: {ex}")

    set_pp("film_slope", 0.92)
    set_pp("film_toe", 0.56)
    set_pp("film_shoulder", 0.28)
    set_pp("color_saturation", unreal.Vector4(1.07, 1.07, 1.07, 1.0))
    set_pp("color_contrast", unreal.Vector4(1.06, 1.06, 1.06, 1.0))
    set_pp("bloom_intensity", 0.42)
    set_pp("bloom_threshold", 1.15)
    set_pp("vignette_intensity", 0.22)
    set_pp("ambient_occlusion_intensity", 0.72)
    set_pp("ambient_occlusion_radius", 95.0)
    set_pp("auto_exposure_min_brightness", 0.45)
    set_pp("auto_exposure_max_brightness", 1.85)
    set_pp("auto_exposure_bias", 0.12)
    ppv.set_editor_property("settings", pps)
    unreal.log("[VESPERA][P4] Configured Cinema ACES Filmic Grading + Bloom + SSAO on PPV_VesperaGP_Cinema!")

    # 4. Spawn 4K HDRI SkyDome (Dynamic Day / Sunset / Night via AVesperaRaceGameState!)
    sky_mesh = unreal.EditorAssetLibrary.load_asset("/Game/Track/VesperaGP/SM_Vespera_SkyDome")
    assert sky_mesh is not None, "Missing SM_Vespera_SkyDome!"
    sky_act = actor_sub.spawn_actor_from_object(sky_mesh, unreal.Vector(0.0, 0.0, 0.0), make_rot(0.0, 0.0, 0.0))
    sky_act.set_actor_label("SkyDome_VesperaHDRI")
    sky_act.set_editor_property("tags", [unreal.Name("Vespera_SkyDome")])
    sky_sm = sky_act.get_component_by_class(unreal.StaticMeshComponent)
    sky_sm.set_editor_property("cast_shadow", False)
    sky_sm.set_collision_enabled(unreal.CollisionEnabled.NO_COLLISION)

    # 5. Spawn All 7 Circuit Meshes (6 Core + Rubber Braking-Zone Groove!)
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

    # 6. Spawn FIA P1 Pole Position PlayerStart directly from VesperaGP_CircuitData.json
    with open(JSON_PATH, "r", encoding="utf-8") as f:
        cdata = json.load(f)
    g1 = cdata["grid_slots"][0]
    p1_loc = unreal.Vector(g1["location_cm"][0], g1["location_cm"][1], g1["location_cm"][2])
    p1_rot = make_rot(0.0, 0.0, g1["yaw_deg"])
    ps = actor_sub.spawn_actor_from_class(unreal.PlayerStart, p1_loc, p1_rot)
    ps.set_actor_label("Start_Grid_P1_VesperaGP")

    # 7. Strict Audit
    all_actors = actor_sub.get_all_level_actors()
    counts = {}
    for a in all_actors:
        cn = a.get_class().get_name()
        counts[cn] = counts.get(cn, 0) + 1
    unreal.log(f"[VESPERA][PHASE 4 AUDIT] Total Actors={len(all_actors)} | Breakdown={counts}")
    assert counts.get("StaticMeshActor", 0) == 8  # 7 track + 1 SkyDome
    assert counts.get("DirectionalLight", 0) == 1
    assert counts.get("SkyLight", 0) == 1
    assert counts.get("PlayerStart", 0) == 1

    level_sub.save_current_level()
    unreal.log(f"[VESPERA][PHASE 4.4] SAVED CINEMA-GRADE LEVEL -> {LEVEL_PATH}!")


if __name__ == "__main__":
    main()
