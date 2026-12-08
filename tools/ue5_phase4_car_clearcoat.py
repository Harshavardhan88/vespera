"""
Project Vespera — Phase 4.4B: Exact Dual-Lobe ClearCoat Car Paint Shader Upgrade (All 3 Hero Cars).
Logs all MaterialProperty ClearCoat enum names and upgrades every body paint material on
SK_BMW_M4_GT3, SK_ApexF1_26, and SK_Porsche_911_GT3RS to glossy wet-lacquer ClearCoat!
"""
import unreal

def main():
    mel = unreal.MaterialEditingLibrary
    mp_names = [a for a in dir(unreal.MaterialProperty) if a.startswith("MP_")]
    cc_candidates = [a for a in mp_names if "CLEAR" in a or "CUSTOM" in a or "COAT" in a]
    unreal.log(f"[VESPERA][P4 CC] ClearCoat/Custom MaterialProperty candidates: {cc_candidates}")

    mp_cc = None
    mp_ccr = None
    for n in ("MP_CUSTOM_DATA0", "MP_CUSTOM_DATA_0", "MP_CLEAR_COAT"):
        if hasattr(unreal.MaterialProperty, n):
            mp_cc = getattr(unreal.MaterialProperty, n)
            break
    for n in ("MP_CUSTOM_DATA1", "MP_CUSTOM_DATA_1", "MP_CLEAR_COAT_ROUGHNESS"):
        if hasattr(unreal.MaterialProperty, n):
            mp_ccr = getattr(unreal.MaterialProperty, n)
            break
    unreal.log(f"[VESPERA][P4 CC] Resolved mp_cc={mp_cc}, mp_ccr={mp_ccr}")

    cars = [
        "/Game/Vehicles/BMW_M4_GT3/SK_BMW_M4_GT3",
        "/Game/Vehicles/ApexF1_26/SK_ApexF1_26",
        "/Game/Vehicles/Porsche_911_GT3RS/SK_Porsche_911_GT3RS",
    ]
    upgraded = 0
    for sk_path in cars:
        sk = unreal.EditorAssetLibrary.load_asset(sk_path)
        if not sk:
            continue
        seen = set()
        mat_names = []
        for slot in sk.get_editor_property("materials"):
            mi = slot.get_editor_property("material_interface")
            if not mi:
                continue
            base = mi.get_base_material() if hasattr(mi, "get_base_material") else mi
            if not base or not isinstance(base, unreal.Material):
                continue
            pkg = base.get_outer().get_name()
            if pkg in seen:
                continue
            seen.add(pkg)
            name = base.get_name()
            lname = name.lower()
            mat_names.append(name)

            if any(k in lname for k in ("glass", "window", "light", "tail", "indicator", "brake", "caliper", "tire", "tyre", "rubber", "carbon", "interior", "seat", "dash", "grille", "grill", "mesh")):
                continue

            is_paint = any(k in lname for k in ("body", "livery", "carpaint", "paint", "white41", "red", "blue", "yellow", "silver", "chrome", "metallic", "chassis", "aero", "wing", "hood", "roof", "bumper", "door", "fender"))
            if is_paint:
                base.set_editor_property("shading_model", unreal.MaterialShadingModel.MSM_CLEAR_COAT)
                base.set_editor_property("used_with_skeletal_mesh", True)

                # Glossy automotive metallic lacquer base + wet ClearCoat top-layer!
                br = mel.create_material_expression(base, unreal.MaterialExpressionConstant, -180, 300)
                br.set_editor_property("r", 0.14)
                mel.connect_material_property(br, "", unreal.MaterialProperty.MP_ROUGHNESS)

                bm = mel.create_material_expression(base, unreal.MaterialExpressionConstant, -180, 380)
                bm.set_editor_property("r", 0.58)
                mel.connect_material_property(bm, "", unreal.MaterialProperty.MP_METALLIC)

                if mp_cc is not None:
                    cc = mel.create_material_expression(base, unreal.MaterialExpressionConstant, -180, 460)
                    cc.set_editor_property("r", 1.0)
                    mel.connect_material_property(cc, "", mp_cc)
                if mp_ccr is not None:
                    ccr = mel.create_material_expression(base, unreal.MaterialExpressionConstant, -180, 540)
                    ccr.set_editor_property("r", 0.03)
                    mel.connect_material_property(ccr, "", mp_ccr)

                mel.recompile_material(base)
                unreal.EditorAssetLibrary.save_asset(pkg)
                upgraded += 1
                unreal.log(f"  [P4 CC OK] {sk.get_name()} -> {name} (ClearCoat=1.0, CCR=0.03, Rough=0.14, Metal=0.58)")
        unreal.log(f"  [P4 CAR MATS] {sk.get_name()}: {mat_names}")
    unreal.log(f"[VESPERA][P4 CC] Total Hero Car Paint Shaders Upgraded = {upgraded}!")

if __name__ == "__main__":
    main()
