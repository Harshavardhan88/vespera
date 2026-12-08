"""
Project Vespera — Clean Grand Prix Circuit Sector + Proving Ground Level Builder.
Loads our already-compiled 2K Wet/Dry Tarmac, 2K Concrete Wall/Pad, FIA Kerb (PM_FIA_Kerb),
Carbon, and Emissive LED materials cleanly and constructs /Game/Maps/L_VesperaProvingGround
with strict zero-duplicate actor verification.
"""
import math
import unreal


def make_rot(roll=0.0, pitch=0.0, yaw=0.0):
    r = unreal.Rotator()
    r.roll = roll
    r.pitch = pitch
    r.yaw = yaw
    return r


def spawn_mesh_actor(actor_sub, mesh, label, loc, scale, mat, rot=None, cast_shadow=True, collision="BlockAll", tag=None):
    act = actor_sub.spawn_actor_from_object(mesh, loc, rot if rot else make_rot())
    act.set_actor_label(label)
    act.set_actor_scale3d(scale)
    if tag:
        act.set_editor_property("tags", [unreal.Name(tag)])
    sm = act.get_component_by_class(unreal.StaticMeshComponent)
    sm.set_editor_property("cast_shadow", cast_shadow)
    if collision == "NoCollision":
        sm.set_collision_enabled(unreal.CollisionEnabled.NO_COLLISION)
    else:
        sm.set_collision_profile_name(collision)
    if mat:
        sm.set_material(0, mat)
    return act


def spawn_kerb_strip(actor_sub, cube, prefix, pts, width_m, mat_red, mat_white):
    for i in range(len(pts) - 1):
        x0, y0 = pts[i]
        x1, y1 = pts[i + 1]
        dx, dy = x1 - x0, y1 - y0
        seg_len = math.hypot(dx, dy)
        yaw = math.degrees(math.atan2(dy, dx))
        n_blocks = max(1, int(round(seg_len / 340.0)))
        for b in range(n_blocks):
            t = (b + 0.5) / n_blocks
            bx = x0 + dx * t
            by = y0 + dy * t
            blen_m = (seg_len / n_blocks) / 100.0
            spawn_mesh_actor(
                actor_sub, cube, f"{prefix}_Kerb_{i}_{b}",
                unreal.Vector(bx, by, 2.2), unreal.Vector(blen_m, width_m, 0.055),
                mat_red if ((i + b) % 2 == 0) else mat_white,
                rot=make_rot(0.0, 0.0, yaw), cast_shadow=False, collision="BlockAll", tag="FIA_Kerb"
            )


def spawn_barrier_strip(actor_sub, cube, prefix, pts, mat_red, mat_white):
    for i in range(len(pts) - 1):
        x0, y0 = pts[i]
        x1, y1 = pts[i + 1]
        dx, dy = x1 - x0, y1 - y0
        seg_len = math.hypot(dx, dy)
        yaw = math.degrees(math.atan2(dy, dx))
        n_blocks = max(1, int(round(seg_len / 560.0)))
        for b in range(n_blocks):
            t = (b + 0.5) / n_blocks
            bx = x0 + dx * t
            by = y0 + dy * t
            blen_m = (seg_len / n_blocks) / 100.0
            spawn_mesh_actor(
                actor_sub, cube, f"{prefix}_Barrier_{i}_{b}",
                unreal.Vector(bx, by, 52.0), unreal.Vector(blen_m, 0.85, 1.05),
                mat_red if ((i + b) % 2 == 0) else mat_white,
                rot=make_rot(0.0, 0.0, yaw), cast_shadow=False, collision="BlockAll"
            )


def spawn_marshal(actor_sub, cyl, label, loc, suit_mat, helmet_mat):
    spawn_mesh_actor(
        actor_sub, cyl, f"{label}_Suit",
        unreal.Vector(loc.x, loc.y, 76.0), unreal.Vector(0.42, 0.42, 1.46),
        suit_mat, cast_shadow=True, collision="NoCollision"
    )
    spawn_mesh_actor(
        actor_sub, cyl, f"{label}_Helmet",
        unreal.Vector(loc.x, loc.y, 162.0), unreal.Vector(0.28, 0.28, 0.26),
        helmet_mat, cast_shadow=False, collision="NoCollision"
    )


def main():
    unreal.log("=== [VESPERA][GP] BUILDING GRAND PRIX CIRCUIT SECTOR + PROVING GROUND ===")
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

    mats = {
        "tarmac": unreal.EditorAssetLibrary.load_asset("/Game/Materials/M_VesperaTarmac_2K"),
        "concrete_wall": unreal.EditorAssetLibrary.load_asset("/Game/Materials/M_VesperaConcreteWall_2K"),
        "concrete_pad": unreal.EditorAssetLibrary.load_asset("/Game/Materials/M_VesperaConcretePad_2K"),
        "fia_red_kerb": unreal.EditorAssetLibrary.load_asset("/Game/Materials/M_VesperaFIA_Red"),
        "fia_white_kerb": unreal.EditorAssetLibrary.load_asset("/Game/Materials/M_VesperaFIA_White"),
        "fia_red_no_kerb": unreal.EditorAssetLibrary.load_asset("/Game/Materials/M_VesperaBarrier_Red"),
        "white_line": unreal.EditorAssetLibrary.load_asset("/Game/Materials/M_VesperaTrackWhite"),
        "carbon": unreal.EditorAssetLibrary.load_asset("/Game/Materials/M_VesperaCarbonSlate"),
        "orange_hivis": unreal.EditorAssetLibrary.load_asset("/Game/Materials/M_VesperaCone_Orange"),
        "glow_red": unreal.EditorAssetLibrary.load_asset("/Game/Materials/M_VesperaGantryRedLED"),
        "glow_white": unreal.EditorAssetLibrary.load_asset("/Game/Materials/M_VesperaPitBayLED"),
    }

    cube = unreal.EditorAssetLibrary.load_asset("/Engine/BasicShapes/Cube")
    cyl = unreal.EditorAssetLibrary.load_asset("/Engine/BasicShapes/Cylinder")
    cone = unreal.EditorAssetLibrary.load_asset("/Engine/BasicShapes/Cone")

    # 1. Broadcast Daylight Lighting (RTX 4050 60+ FPS Optimized: 1 Sun CSM, 1 Static-Capture SkyLight, 0 Clouds)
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

    # 2. MASSIVE 6,000m x 4,000m (6 km x 4 km!) Dynamic Wet/Dry 2K Tarmac Base!
    # Stretches from X = -800m behind Start to X = +5,200m (5.2 KILOMETERS!) straight ahead & +/- 2,000m wide!
    # Plenty of room for 360+ km/h 7th/8th gear top-speed runs with zero chance of falling off the map!
    spawn_mesh_actor(
        actor_sub, cube, "Circuit_TarmacSlab_6km",
        unreal.Vector(220000.0, 0.0, -50.0), unreal.Vector(6000.0, 4000.0, 1.0),
        mats["tarmac"], cast_shadow=False, collision="BlockAll", tag="Vespera_Tarmac"
    )

    # Outer Perimeter Safety Catch Walls around entire 6km x 4km Proving Ground (ZERO fall-off-world!)
    for pname, ploc, pscale in (
        ("Perimeter_Wall_North_5200m", unreal.Vector(518000.0, 0.0, 120.0), unreal.Vector(4.0, 3960.0, 2.5)),
        ("Perimeter_Wall_South_Neg800m", unreal.Vector(-78000.0, 0.0, 120.0), unreal.Vector(4.0, 3960.0, 2.5)),
        ("Perimeter_Wall_West_Neg2000m", unreal.Vector(220000.0, -198000.0, 120.0), unreal.Vector(5960.0, 4.0, 2.5)),
        ("Perimeter_Wall_East_Pos2000m", unreal.Vector(220000.0, 198000.0, 120.0), unreal.Vector(5960.0, 4.0, 2.5)),
    ):
        spawn_mesh_actor(
            actor_sub, cube, pname, ploc, pscale,
            mats["concrete_wall"], cast_shadow=False, collision="BlockAll"
        )

    # Dedicated 4.2 km High-Speed Top-Speed Test Runway Lane (along Y = -72m on your left, clear from X=0 to X=4200m!)
    for side, y_cm in (("L", -8600.0), ("R", -5800.0)):
        spawn_mesh_actor(
            actor_sub, cube, f"TopSpeed_Runway_Line_{side}",
            unreal.Vector(210000.0, y_cm, 0.6), unreal.Vector(4200.0, 0.45, 0.015),
            mats["white_line"], cast_shadow=False, collision="NoCollision"
        )
    for km_m in (500, 1000, 1500, 2000, 2500, 3000, 3500, 4000):
        kx = km_m * 100.0
        spawn_mesh_actor(
            actor_sub, cube, f"TopSpeed_Gate_{km_m}m_L",
            unreal.Vector(kx, -8900.0, 140.0), unreal.Vector(0.4, 1.8, 2.8),
            mats["fia_red_no_kerb"], cast_shadow=False, collision="NoCollision"
        )
        spawn_mesh_actor(
            actor_sub, cube, f"TopSpeed_Gate_{km_m}m_R",
            unreal.Vector(kx, -5500.0, 140.0), unreal.Vector(0.4, 1.8, 2.8),
            mats["white_line"], cast_shadow=False, collision="NoCollision"
        )

    # 3. Grand Prix Pit Straight Markings (Start/Finish Line + P1-P6 FIA Grid Boxes + Edge Lines)
    spawn_mesh_actor(
        actor_sub, cube, "GP_StartFinish_Line",
        unreal.Vector(800.0, 0.0, 0.6), unreal.Vector(1.2, 16.0, 0.015),
        mats["white_line"], cast_shadow=False, collision="NoCollision"
    )
    for side, y_cm in (("L", -900.0), ("R", 900.0)):
        spawn_mesh_actor(
            actor_sub, cube, f"GP_Straight_EdgeLine_{side}",
            unreal.Vector(10000.0, y_cm, 0.6), unreal.Vector(320.0, 0.30, 0.015),
            mats["white_line"], cast_shadow=False, collision="NoCollision"
        )
    for g in range(6):
        gx = 250.0 - g * 800.0
        gy = -320.0 if (g % 2 == 0) else 320.0
        spawn_mesh_actor(
            actor_sub, cube, f"GP_GridSlot_P{g+1}_Front",
            unreal.Vector(gx, gy, 0.6), unreal.Vector(0.25, 2.4, 0.015),
            mats["white_line"], cast_shadow=False, collision="NoCollision"
        )

    # 4. Overhead Carbon Start-Light Gantry (at X = +1200 cm, spanning Y = -11m .. +11m!)
    for side, y_cm in (("L", -1080.0), ("R", 1080.0)):
        spawn_mesh_actor(
            actor_sub, cube, f"GP_StartGantry_Pillar_{side}",
            unreal.Vector(1200.0, y_cm, 340.0), unreal.Vector(0.9, 0.9, 6.8),
            mats["carbon"], cast_shadow=True, collision="BlockAll"
        )
    spawn_mesh_actor(
        actor_sub, cube, "GP_StartGantry_Beam",
        unreal.Vector(1200.0, 0.0, 670.0), unreal.Vector(1.2, 22.8, 1.35),
        mats["carbon"], cast_shadow=True, collision="NoCollision"
    )
    spawn_mesh_actor(
        actor_sub, cube, "GP_StartGantry_RedStripe",
        unreal.Vector(1135.0, 0.0, 670.0), unreal.Vector(0.12, 22.0, 0.30),
        mats["fia_red_no_kerb"], cast_shadow=False, collision="NoCollision"
    )
    for pod in range(5):
        py = -400.0 + pod * 200.0
        spawn_mesh_actor(
            actor_sub, cube, f"GP_StartLightPod_{pod+1}",
            unreal.Vector(1160.0, py, 565.0), unreal.Vector(0.35, 0.95, 0.55),
            mats["glow_red"], cast_shadow=False, collision="NoCollision"
        )

    # 5. Pit Lane Concrete Divider Wall + 2K Concrete Apron + 6 Illuminated Pit Garages
    spawn_mesh_actor(
        actor_sub, cube, "GP_PitLane_ConcreteApron",
        unreal.Vector(4000.0, -2100.0, 0.4), unreal.Vector(180.0, 22.0, 0.02),
        mats["concrete_pad"], cast_shadow=False, collision="BlockAll"
    )
    spawn_mesh_actor(
        actor_sub, cube, "GP_PitWall_ConcreteDivider",
        unreal.Vector(4000.0, -1080.0, 58.0), unreal.Vector(165.0, 0.65, 1.15),
        mats["concrete_wall"], cast_shadow=True, collision="BlockAll"
    )
    spawn_mesh_actor(
        actor_sub, cube, "GP_PitBuilding_BackWall",
        unreal.Vector(3500.0, -3400.0, 320.0), unreal.Vector(135.0, 0.8, 6.4),
        mats["concrete_wall"], cast_shadow=True, collision="BlockAll"
    )
    spawn_mesh_actor(
        actor_sub, cube, "GP_PitBuilding_RoofDeck",
        unreal.Vector(3500.0, -2850.0, 640.0), unreal.Vector(138.0, 12.2, 0.7),
        mats["carbon"], cast_shadow=True, collision="NoCollision"
    )
    spawn_mesh_actor(
        actor_sub, cube, "GP_PitBuilding_FasciaAccent",
        unreal.Vector(3500.0, -2240.0, 620.0), unreal.Vector(138.0, 0.25, 0.95),
        mats["fia_red_no_kerb"], cast_shadow=False, collision="NoCollision"
    )
    for bay in range(7):
        bx = -3100.0 + bay * 2200.0
        spawn_mesh_actor(
            actor_sub, cube, f"GP_PitGarage_Column_{bay+1}",
            unreal.Vector(bx, -2850.0, 315.0), unreal.Vector(0.75, 11.2, 6.3),
            mats["concrete_wall"], cast_shadow=True, collision="BlockAll"
        )
        if bay < 6:
            spawn_mesh_actor(
                actor_sub, cube, f"GP_PitGarage_Light_{bay+1}",
                unreal.Vector(bx + 1100.0, -2750.0, 595.0), unreal.Vector(12.0, 0.8, 0.14),
                mats["glow_white"], cast_shadow=False, collision="NoCollision"
            )

    for idx, (mx, my) in enumerate([
        (1600.0, -1180.0), (2000.0, -1180.0), (5200.0, -1180.0),
        (1150.0, 1180.0), (24000.0, -1150.0), (31500.0, 1450.0),
    ]):
        spawn_marshal(
            actor_sub, cyl, f"GP_PitCrewMarshal_{idx+1}",
            unreal.Vector(mx, my, 0.0),
            mats["orange_hivis"] if (idx >= 3) else mats["fia_red_no_kerb"],
            mats["white_line"]
        )

    # 6. Covered Main Grandstand Stadium (Y = +19m .. +34m)
    for tier in range(5):
        ty = 1950.0 + tier * 240.0
        tz = 95.0 + tier * 115.0
        spawn_mesh_actor(
            actor_sub, cube, f"GP_Grandstand_Tier_{tier+1}",
            unreal.Vector(4000.0, ty, tz), unreal.Vector(118.0, 2.3, 1.15),
            mats["concrete_pad"] if (tier % 2 == 0) else mats["carbon"],
            cast_shadow=False, collision="BlockAll"
        )
    spawn_mesh_actor(
        actor_sub, cube, "GP_Grandstand_CanopyRoof",
        unreal.Vector(4000.0, 2450.0, 1020.0), unreal.Vector(122.0, 16.0, 0.45),
        mats["carbon"], rot=make_rot(-8.0, 0.0, 0.0), cast_shadow=True, collision="NoCollision"
    )
    spawn_mesh_actor(
        actor_sub, cube, "GP_Grandstand_TrackWall",
        unreal.Vector(4000.0, 1280.0, 58.0), unreal.Vector(132.0, 0.65, 1.15),
        mats["concrete_wall"], cast_shadow=False, collision="BlockAll"
    )

    # 7. Braking Marker Boards (150m, 100m, 50m approaching Turn 1 at X = +260m!)
    for board_m in (150, 100, 50):
        bx = (260 - board_m) * 100.0
        spawn_mesh_actor(
            actor_sub, cube, f"GP_BrakingBoard_{board_m}m",
            unreal.Vector(bx, -1060.0, 95.0), unreal.Vector(0.16, 1.45, 1.25),
            mats["white_line"], cast_shadow=False, collision="NoCollision"
        )
        spawn_mesh_actor(
            actor_sub, cube, f"GP_BrakingBoardStripe_{board_m}m",
            unreal.Vector(bx - 10.0, -1060.0, 95.0), unreal.Vector(0.05, 1.20, 0.30),
            mats["fia_red_no_kerb"], cast_shadow=False, collision="NoCollision"
        )

    # 8. Turn 1-2-3 FIA Technical Chicane (Sawtooth Kerbs tagged FIA_Kerb + Tecpro Barriers!)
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

    outer_barrier_pts = [
        (25000.0, -1950.0), (29500.0, -1950.0), (33500.0, 500.0),
        (38500.0, -2500.0), (47500.0, -2500.0),
    ]
    far_barrier_pts = [
        (25000.0, 2100.0), (31800.0, 5200.0), (39000.0, 5600.0), (47500.0, 2100.0),
    ]
    spawn_barrier_strip(actor_sub, cube, "GP_Chicane_South", outer_barrier_pts, mats["fia_red_no_kerb"], mats["white_line"])
    spawn_barrier_strip(actor_sub, cube, "GP_Chicane_North", far_barrier_pts, mats["fia_red_no_kerb"], mats["white_line"])

    # 9. Adjacent 45m-Radius FIA Skidpad Ring + Slalom Strip
    skid_cx, skid_cy, skid_r = 12000.0, 8500.0, 4500.0
    for i in range(36):
        ang = (2.0 * math.pi * i) / 36.0
        kx = skid_cx + math.cos(ang) * skid_r
        ky = skid_cy + math.sin(ang) * skid_r
        yaw_deg = math.degrees(ang) + 90.0
        spawn_mesh_actor(
            actor_sub, cube, f"Skidpad_Kerb_{i:02d}",
            unreal.Vector(kx, ky, 2.2), unreal.Vector(6.2, 1.3, 0.06),
            mats["fia_red_kerb"] if (i % 2 == 0) else mats["fia_white_kerb"],
            rot=make_rot(0.0, 0.0, yaw_deg), cast_shadow=False, collision="BlockAll", tag="FIA_Kerb"
        )

    for idx in range(7):
        cx = 6000.0 + idx * 2400.0
        spawn_mesh_actor(
            actor_sub, cone, f"SlalomCone_{idx + 1}",
            unreal.Vector(cx, 4800.0, 42.0), unreal.Vector(0.6, 0.6, 0.9),
            mats["orange_hivis"], cast_shadow=False, collision="NoCollision"
        )

    # 10. Paddock Showcase Cars inside Pit Lane Apron (Level on Concrete, clear of Grid!)
    f1_mesh = unreal.EditorAssetLibrary.load_asset("/Game/Vehicles/ApexF1_26/SK_ApexF1_26")
    porsche_mesh = unreal.EditorAssetLibrary.load_asset("/Game/Vehicles/Porsche_911_GT3RS/SK_Porsche_911_GT3RS")
    for label, sk_mesh, loc, yaw in (
        ("Paddock_PitBay_Apex_F1_26", f1_mesh, unreal.Vector(2200.0, -2150.0, 1.5), 25.0),
        ("Paddock_PitBay_Porsche_911_GT3RS", porsche_mesh, unreal.Vector(4400.0, -2150.0, 1.5), 25.0),
    ):
        if sk_mesh:
            act = actor_sub.spawn_actor_from_object(sk_mesh, loc, make_rot(0.0, 0.0, yaw))
            act.set_actor_label(label)

    # 11. P1 Pole Position PlayerStart (Facing +X straight down the 260m GP Pit Straight!)
    ps = actor_sub.spawn_actor_from_class(unreal.PlayerStart, unreal.Vector(0.0, 0.0, 62.0), make_rot(0.0, 0.0, 0.0))
    ps.set_actor_label("Start_Grid_P1_VesperaGP")

    # 12. Strict Actor Audit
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
    unreal.log(f"[VESPERA][GP] Saved Grand Prix Circuit Sector + Proving Ground -> {level_path}!")


if __name__ == "__main__":
    main()
