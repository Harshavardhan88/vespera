"""
Project Vespera — M1 Step 2B: Construct & Audit /Game/Maps/L_VesperaGP_Circuit.
Follows proven UE 5.5 -NullRHI safe rules (spawn_actor_from_object for StaticMeshActors,
zero material recompilation during level build, strict zero-duplicate actor verification).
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
    unreal.log("=== [VESPERA][M1] BUILDING PRODUCTION LEVEL /Game/Maps/L_VesperaGP_Circuit ===")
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

    # 1. Broadcast Daylight Lighting (Dynamically controlled at runtime by AVesperaRaceGameState Day/Sunset/Night!)
    sun = actor_sub.spawn_actor_from_class(unreal.DirectionalLight, unreal.Vector(0, 0, 2500), make_rot(0.0, -34.0, -42.0))
    sun.set_actor_label("SunLight_VesperaGP")
    sc = sun.get_component_by_class(unreal.DirectionalLightComponent)
    sc.set_editor_property("mobility", unreal.ComponentMobility.MOVABLE)
    sc.set_editor_property("intensity", 9.0)
    sc.set_editor_property("atmosphere_sun_light", True)
    sc.set_editor_property("use_temperature", True)
    sc.set_editor_property("temperature", 5850.0)
    sc.set_editor_property("dynamic_shadow_distance_movable_light", 18000.0)
    sc.set_editor_property("dynamic_shadow_cascades", 3)

    actor_sub.spawn_actor_from_class(unreal.SkyAtmosphere, unreal.Vector(0, 0, 0)).set_actor_label("SkyAtmosphere_VesperaGP")

    sky = actor_sub.spawn_actor_from_class(unreal.SkyLight, unreal.Vector(0, 0, 1200))
    sky.set_actor_label("SkyLight_VesperaGP")
    slc = sky.get_component_by_class(unreal.SkyLightComponent)
    slc.set_editor_property("mobility", unreal.ComponentMobility.MOVABLE)
    slc.set_editor_property("real_time_capture", False)

    fog = actor_sub.spawn_actor_from_class(unreal.ExponentialHeightFog, unreal.Vector(0, 0, 0))
    fog.set_actor_label("AtmosphericFog_VesperaGP")
    fog.get_component_by_class(unreal.ExponentialHeightFogComponent).set_editor_property("fog_density", 0.0012)

    ppv = actor_sub.spawn_actor_from_class(unreal.PostProcessVolume, unreal.Vector(0, 0, 0))
    ppv.set_actor_label("PPV_VesperaGP_Cinema")
    ppv.set_editor_property("unbound", True)

    # 2. Spawn all 6 4.57 km 3D GP Circuit StaticMeshActors at exact (0,0,0) matching VesperaGP_CircuitData.json!
    pm_tarmac = unreal.EditorAssetLibrary.load_asset("/Game/Physics/PM_Tarmac")
    pm_kerb = unreal.EditorAssetLibrary.load_asset("/Game/Physics/PM_FIA_Kerb")
    pm_gravel = unreal.EditorAssetLibrary.load_asset("/Game/Physics/PM_Gravel")

    mesh_specs = [
        ("SM_VesperaGP_Road",          "VesperaGP_Road",          "Vespera_Tarmac", True,  False, pm_tarmac),
        ("SM_VesperaGP_Kerbs",         "VesperaGP_Kerbs",         "FIA_Kerb",       True,  False, pm_kerb),
        ("SM_VesperaGP_Gravel",        "VesperaGP_Gravel",        "FIA_Gravel",     True,  False, pm_gravel),
        ("SM_VesperaGP_TerrainRunoff", "VesperaGP_TerrainRunoff", None,             True,  False, None),
        ("SM_VesperaGP_Barriers",      "VesperaGP_Barriers",      None,             True,  True,  None),
        ("SM_VesperaGP_Structures",    "VesperaGP_Structures",    None,             True,  True,  None),
    ]

    spawned_track = 0
    for asset_name, label, tag, block_all, cast_shadow, phys_override in mesh_specs:
        mesh_path = f"/Game/Track/VesperaGP/{asset_name}"
        mesh = unreal.EditorAssetLibrary.load_asset(mesh_path)
        assert mesh is not None, f"Missing imported track mesh: {mesh_path}"
        act = actor_sub.spawn_actor_from_object(mesh, unreal.Vector(0.0, 0.0, 0.0), make_rot(0.0, 0.0, 0.0))
        act.set_actor_label(label)
        if tag:
            act.set_editor_property("tags", [unreal.Name(tag)])
        sm = act.get_component_by_class(unreal.StaticMeshComponent)
        sm.set_editor_property("cast_shadow", cast_shadow)
        if block_all:
            sm.set_collision_profile_name("BlockAll")
        if phys_override:
            sm.set_phys_material_override(phys_override)
        spawned_track += 1
        unreal.log(f"  [TRACK] Spawned {label} (tag={tag}, phys={phys_override.get_name() if phys_override else 'Default'})")

    # 3. AVesperaCircuitSpline is auto-spawned at runtime by AVesperaGameMode::SetupCircuitSession()
    #    from Content/Data/Track/VesperaGP_CircuitData.json (avoids UE5.5 -NullRHI custom actor factory crash).

    # 4. Spawn FIA P1 Pole Position PlayerStart directly from VesperaGP_CircuitData.json!
    with open(JSON_PATH, "r", encoding="utf-8") as f:
        cdata = json.load(f)
    g1 = cdata["grid_slots"][0]
    p1_loc = unreal.Vector(g1["location_cm"][0], g1["location_cm"][1], g1["location_cm"][2])
    p1_rot = make_rot(0.0, 0.0, g1["yaw_deg"])
    ps = actor_sub.spawn_actor_from_class(unreal.PlayerStart, p1_loc, p1_rot)
    ps.set_actor_label("Start_Grid_P1_VesperaGP")

    # 5. Strict Level Actor Audit
    all_actors = actor_sub.get_all_level_actors()
    counts = {}
    for a in all_actors:
        cn = a.get_class().get_name()
        counts[cn] = counts.get(cn, 0) + 1
    unreal.log(f"[VESPERA][GP CIRCUIT AUDIT] Total Actors={len(all_actors)} | Breakdown={counts}")
    assert spawned_track == 6
    assert counts.get("DirectionalLight", 0) == 1
    assert counts.get("SkyLight", 0) == 1
    assert counts.get("PlayerStart", 0) == 1

    level_sub.save_current_level()
    unreal.log(f"[VESPERA][M1] SAVED PRODUCTION LEVEL -> {LEVEL_PATH}!")


if __name__ == "__main__":
    main()
