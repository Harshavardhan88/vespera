"""
Project Vespera — M0.2 Texture Streaming & VRAM Budget Cleanup
Clears NeverStream=True on all >= 1024px 2K/4K environment, tarmac, photogrammetry foliage,
cloud, and rain textures across /Game/, retaining NeverStream=True ONLY on small hero brake
boards and pit banners so 6 GB RTX 4050 Dedicated VRAM stays comfortably <= 4,600 MiB.
"""
import unreal

ALLOWED_NEVERSTREAM_SIGNAGE = {
    "/Game/Textures/Phase4/T_SponsorBanner_Vespera",
    "/Game/Textures/Phase4/T_BrakeBoard_150",
    "/Game/Textures/Phase4/T_BrakeBoard_100",
    "/Game/Textures/Phase4/T_BrakeBoard_50",
}


def main():
    reg = unreal.AssetRegistryHelpers.get_asset_registry()
    assets = reg.get_assets_by_path("/Game", recursive=True)
    cleared = []
    kept = []

    for ad in assets:
        cls_name = str(ad.asset_class_path.asset_name)
        if cls_name not in ("Texture2D", "TextureCube"):
            continue
        pkg_path = str(ad.package_name)
        tex = unreal.EditorAssetLibrary.load_asset(pkg_path)
        if tex is None:
            continue
        never_stream = bool(tex.get_editor_property("never_stream"))
        if not never_stream:
            continue

        sx = tex.blueprint_get_size_x() if hasattr(tex, "blueprint_get_size_x") else 2048
        sy = tex.blueprint_get_size_y() if hasattr(tex, "blueprint_get_size_y") else 2048

        if pkg_path in ALLOWED_NEVERSTREAM_SIGNAGE and max(sx, sy) <= 1024:
            kept.append(f"{pkg_path} ({sx}x{sy})")
            continue

        if max(sx, sy) >= 1024 or pkg_path not in ALLOWED_NEVERSTREAM_SIGNAGE:
            tex.set_editor_property("never_stream", False)
            unreal.EditorAssetLibrary.save_asset(pkg_path, only_if_is_dirty=False)
            cleared.append(f"{pkg_path} ({sx}x{sy})")
        else:
            kept.append(f"{pkg_path} ({sx}x{sy})")

    unreal.log(f"[VESPERA][M0.2] Cleared NeverStream on {len(cleared)} large textures; kept {len(kept)} small signage textures.")
    for item in cleared:
        unreal.log(f"[VESPERA][M0.2]   STREAMING_ENABLED: {item}")
    for item in kept:
        unreal.log(f"[VESPERA][M0.2]   KEPT_SIGNAGE: {item}")


if __name__ == "__main__":
    main()
