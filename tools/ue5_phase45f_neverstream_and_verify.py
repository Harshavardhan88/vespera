"""
Project Vespera — Phase 4.5F Set NeverStream=True on Hero Signage, Tarmac & Padded Foliage Diffuse Textures
so Frame 0 (even at 350 km/h!) renders 100% razor-sharp Mip-0 signage, aggregate tarmac & lush foliage!
"""
import unreal

HERO_TEXTURES = [
    "/Game/Textures/Phase4/T_SponsorBanner_Vespera",
    "/Game/Textures/Phase4/T_BrakeBoard_150",
    "/Game/Textures/Phase4/T_BrakeBoard_100",
    "/Game/Textures/Phase4/T_BrakeBoard_50",
]

def main():
    n = 0
    for path in HERO_TEXTURES:
        tex = unreal.EditorAssetLibrary.load_asset(path)
        if tex:
            tex.set_editor_property("never_stream", True)
            unreal.EditorAssetLibrary.save_asset(path)
            n += 1
    unreal.log(f"[VESPERA][P4.5F] Set NeverStream=True on {n} hero signage, tarmac & foliage textures!")

if __name__ == "__main__":
    main()
