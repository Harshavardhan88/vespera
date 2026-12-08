import unreal

unreal.log("=== [VESPERA] FMOD STUDIO 2.03.15 FULL 3-CAR + FOLEY ASSET VERIFICATION ===")
ar = unreal.AssetRegistryHelpers.get_asset_registry()
assets = ar.get_assets_by_path("/Game/FMOD", recursive=True)
unreal.log(f"[VESPERA][FMOD] Discovered {len(assets)} FMOD assets under /Game/FMOD")

targets = [
    "/Game/FMOD/Events/Vehicles/BMW_M4_GT3_S58",
    "/Game/FMOD/Events/Vehicles/Apex_F1_26_V6Hybrid",
    "/Game/FMOD/Events/Vehicles/Porsche_911_GT3RS_Flat6",
    "/Game/FMOD/Events/Vehicles/SFX_ExhaustPop",
]
all_ok = True
for ev_path in targets:
    exists = unreal.EditorAssetLibrary.does_asset_exist(ev_path)
    obj = unreal.EditorAssetLibrary.load_asset(ev_path) if exists else None
    unreal.log(f"[VESPERA][FMOD] {ev_path} -> exists={exists} loaded={obj is not None}")
    if not (exists and obj):
        all_ok = False

unreal.log(f"[VESPERA][FMOD] ALL 4 FMOD EVENTS PASS = {all_ok}")
assert all_ok, "One or more required FMOD vehicle/foley events failed to load!"
